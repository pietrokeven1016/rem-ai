"""Clientes e fallback dos provedores de IA. Sem dependência do Discord."""
import os
import time
import threading
import httpx
import ai_limits
from groq import Groq
from google import genai
from google.genai import types
from openai import OpenAI

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")
CLOUDFLARE_API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN")
CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID")

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")
NVIDIA_MODEL = os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3-nano-30b-a3b")
CLOUDFLARE_MODEL = os.getenv(
    "CLOUDFLARE_MODEL", "@cf/meta/llama-3.1-8b-instruct-fast"
)

configured_provider_names = [
    name for name, available in (
        ("Gemini", bool(GEMINI_API_KEY)),
        ("Groq", bool(GROQ_API_KEY)),
        ("Cloudflare", bool(CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID)),
        ("OpenRouter", bool(OPENROUTER_API_KEY)),
        ("NVIDIA", bool(NVIDIA_API_KEY)),
    ) if available
]
if not configured_provider_names:
    raise RuntimeError(
        "Configure pelo menos uma API: Gemini, Groq, Cloudflare, OpenRouter ou NVIDIA."
    )

gemini_client = (
    genai.Client(
        api_key=GEMINI_API_KEY,
        http_options={"timeout": 35000},
    )
    if GEMINI_API_KEY else None
)
groq_client = (
    Groq(api_key=GROQ_API_KEY, timeout=35.0, max_retries=1)
    if GROQ_API_KEY else None
)
openrouter_client = (
    OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=OPENROUTER_API_KEY,
        timeout=35.0,
        max_retries=1,
    )
    if OPENROUTER_API_KEY else None
)
nvidia_client = (
    OpenAI(
        base_url="https://integrate.api.nvidia.com/v1",
        api_key=NVIDIA_API_KEY,
        timeout=50.0,
        max_retries=0,
    )
    if NVIDIA_API_KEY else None
)

provider_state_lock = threading.Lock()
provider_cooldowns = {name: 0.0 for name in ("Gemini", "Groq", "Cloudflare", "OpenRouter", "NVIDIA")}

def extract_gemini_text(response):
    try:
        text = response.text
    except Exception:
        text = None

    return text.strip() if isinstance(text, str) and text.strip() else ""


def extract_groq_text(response):
    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError, TypeError):
        content = None

    return content.strip() if isinstance(content, str) and content.strip() else ""


def _extract_text_content(content):
    """Normaliza conteúdo textual em string ou em blocos tipados do SDK."""
    if isinstance(content, str):
        return content.strip()

    if isinstance(content, (list, tuple)):
        pieces = []
        for item in content:
            if isinstance(item, dict):
                item_type = item.get("type")
                item_text = item.get("text")
            else:
                item_type = getattr(item, "type", None)
                item_text = getattr(item, "text", None)

            if item_type in ("text", "output_text") and isinstance(item_text, str):
                pieces.append(item_text)
        return "\n".join(piece for piece in pieces if piece).strip()

    return ""


def extract_openai_text(response):
    try:
        message = response.choices[0].message
        content = getattr(message, "content", None)
    except (AttributeError, IndexError, TypeError):
        return ""

    return _extract_text_content(content)


def provider_cooldown_seconds(error):
    message = str(error).lower()

    if any(term in message for term in (
        "429", "rate limit", "rate_limit", "quota",
        "resource_exhausted", "too many requests"
    )):
        return 15 * 60

    if any(term in message for term in (
        "401", "403", "unauthorized", "forbidden",
        "invalid api key", "authentication"
    )):
        return 60 * 60

    return 3 * 60


def _safe_error_text(error):
    """Remove credenciais conhecidas antes de registrar erros externos."""
    message = str(error)
    for secret in (
        GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY,
        NVIDIA_API_KEY, CLOUDFLARE_API_TOKEN,
    ):
        if secret:
            message = message.replace(secret, "[REDACTED]")
    return message[:350]


def mark_provider_failure(name, error):
    now_wall = time.time()
    ai_limits.record_failure(name, error, now=now_wall)
    cooldown = provider_cooldown_seconds(error)
    try:
        limit_info = ai_limits.classify_error(name, error, now_wall)
        if limit_info.get("kind") == "limit" and limit_info.get("until"):
            cooldown = max(1, limit_info["until"] - now_wall)
    except Exception:
        pass
    with provider_state_lock:
        provider_cooldowns[name] = time.monotonic() + cooldown
    print(
        f"[IA] Provedor {name} indisponível temporariamente: "
        f"{type(error).__name__}: {_safe_error_text(error)}"
    )


def provider_is_ready(name):
    with provider_state_lock:
        return time.monotonic() >= provider_cooldowns[name]



def _build_chat_messages(system_prompt, user_prompt, conversation_history=None):
    """Monta mensagens OpenAI-compatible sem achatar o histórico em texto corrido."""
    messages = [{"role": "system", "content": system_prompt}]
    for item in conversation_history or []:
        role = item.get("role")
        content = str(item.get("content") or "").strip()
        if role in {"user", "assistant"} and content:
            messages.append({"role": role, "content": content[:1800]})
    messages.append({"role": "user", "content": user_prompt})
    return messages


def _build_gemini_contents(user_prompt, conversation_history=None):
    """Converte o histórico para turnos user/model aceitos pelo SDK Gemini."""
    contents = []
    for item in conversation_history or []:
        role = item.get("role")
        content = str(item.get("content") or "").strip()
        if role not in {"user", "assistant"} or not content:
            continue
        contents.append(types.Content(
            role="model" if role == "assistant" else "user",
            parts=[types.Part.from_text(text=content[:1800])],
        ))
    contents.append(types.Content(
        role="user",
        parts=[types.Part.from_text(text=user_prompt)],
    ))
    return contents


def call_gemini(system_prompt, user_prompt, temperature, max_output_tokens, conversation_history=None):
    response = gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=_build_gemini_contents(user_prompt, conversation_history),
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        ),
    )
    return extract_gemini_text(response)


def call_groq(system_prompt, user_prompt, temperature, max_output_tokens, conversation_history=None):
    completions = groq_client.chat.completions
    # A resposta "crua" traz os cabeçalhos com o saldo de uso do Groq.
    raw_api = getattr(completions, "with_raw_response", None)
    response = (raw_api or completions).create(
        model=GROQ_MODEL,
        messages=_build_chat_messages(system_prompt, user_prompt, conversation_history),
        temperature=temperature,
        max_completion_tokens=max_output_tokens,
        reasoning_effort="low",
        include_reasoning=False,
    )
    if raw_api:
        ai_limits.record_groq_headers(response.headers)
        response = response.parse()
    return extract_groq_text(response)


def _extract_chat_payload_text(payload):
    """Extrai texto de respostas Chat Completions em dicts ou objetos SDK."""
    if not isinstance(payload, dict):
        return ""

    choices = payload.get("choices") or []
    if isinstance(choices, list) and choices:
        first = choices[0]
        if isinstance(first, dict):
            message = first.get("message")
            if isinstance(message, dict):
                text = _extract_text_content(message.get("content"))
                if text:
                    return text
            text = _extract_text_content(first.get("text"))
            if text:
                return text

    # Workers AI /run historicamente envolvia a resposta em result.response.
    return _extract_text_content(payload.get("response") or payload.get("generated_text"))


def call_cloudflare(system_prompt, user_prompt, temperature, max_output_tokens, conversation_history=None):
    """Chama Workers AI pelo endpoint oficial compatível com Chat Completions."""
    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        f"{CLOUDFLARE_ACCOUNT_ID}/ai/v1/chat/completions"
    )

    response = httpx.post(
        url,
        headers={
            "Authorization": f"Bearer {CLOUDFLARE_API_TOKEN}",
            "Content-Type": "application/json",
        },
        json={
            "model": CLOUDFLARE_MODEL,
            "messages": _build_chat_messages(system_prompt, user_prompt, conversation_history),
            "temperature": temperature,
            "max_tokens": max_output_tokens,
        },
        timeout=35.0,
    )

    if response.is_error:
        failure = RuntimeError(
            f"Cloudflare Chat Completions HTTP {response.status_code}: "
            f"{response.text[:500]}"
        )
        failure.status_code = response.status_code
        failure.response = response
        raise failure

    try:
        data = response.json()
    except ValueError as error:
        raise RuntimeError(
            f"Cloudflare retornou JSON inválido (HTTP {response.status_code})."
        ) from error

    if not isinstance(data, dict):
        raise RuntimeError("Cloudflare retornou JSON em formato inesperado.")

    if data.get("success") is False:
        raise RuntimeError(f"Cloudflare retornou erro: {data.get('errors')}")

    # O endpoint /ai/v1/chat/completions retorna choices na raiz. Mantemos
    # compatibilidade defensiva com respostas antigas envelopadas em result.
    answer = _extract_chat_payload_text(data)
    result = data.get("result")
    if not answer and isinstance(result, dict):
        answer = _extract_chat_payload_text(result)

    if not answer:
        nested = result if isinstance(result, dict) else data
        choices = nested.get("choices") if isinstance(nested, dict) else None
        first_choice = choices[0] if isinstance(choices, list) and choices else None
        first_message = (
            first_choice.get("message")
            if isinstance(first_choice, dict) else None
        )
        raise RuntimeError(
            "Cloudflare Chat Completions retornou sem texto; "
            f"modelo={CLOUDFLARE_MODEL}; "
            f"campos_raiz={sorted(data.keys())[:20]}; "
            f"campos_resultado={sorted(nested.keys())[:20] if isinstance(nested, dict) else []}; "
            f"campos_escolha={sorted(first_choice.keys()) if isinstance(first_choice, dict) else []}; "
            f"campos_mensagem={sorted(first_message.keys()) if isinstance(first_message, dict) else []}"
        )

    return answer


def call_openrouter(system_prompt, user_prompt, temperature, max_output_tokens, conversation_history=None):
    response = openrouter_client.chat.completions.create(
        model=OPENROUTER_MODEL,
        messages=_build_chat_messages(system_prompt, user_prompt, conversation_history),
        temperature=temperature,
        # O roteador gratuito pode selecionar modelos de raciocínio. Sem
        # desativar o raciocínio, eles podem consumir todo max_tokens sem
        # produzir message.content (finish_reason=length).
        extra_body={"reasoning_effort": "none"},
        max_tokens=max(512, int(max_output_tokens or 0)),
    )
    answer = extract_openai_text(response)
    if answer:
        return answer

    # Registra metadados de diagnóstico, nunca o conteúdo do prompt ou chaves.
    choice = None
    message = None
    try:
        choice = response.choices[0]
        message = choice.message
    except (AttributeError, IndexError, TypeError):
        pass

    finish_reason = getattr(choice, "finish_reason", None)
    content = getattr(message, "content", None) if message is not None else None
    refusal = getattr(message, "refusal", None) if message is not None else None
    tool_calls = getattr(message, "tool_calls", None) if message is not None else None
    response_model = getattr(response, "model", None)
    content_type = type(content).__name__ if content is not None else "None"

    raise RuntimeError(
        "OpenRouter retornou resposta sem texto; "
        f"modelo={response_model or OPENROUTER_MODEL}; "
        f"finish_reason={finish_reason}; content_type={content_type}; "
        f"refusal={bool(refusal)}; tool_calls={len(tool_calls or [])}"
    )


def call_nvidia(system_prompt, user_prompt, temperature, max_output_tokens, conversation_history=None):
    """Chama o catálogo hospedado da NVIDIA por endpoint OpenAI-compatible."""
    response = nvidia_client.chat.completions.create(
        model=NVIDIA_MODEL,
        messages=_build_chat_messages(system_prompt, user_prompt, conversation_history),
        temperature=temperature,
        max_tokens=max(64, int(max_output_tokens or 0)),
    )
    answer = extract_openai_text(response)
    if answer:
        return answer
    choice = None
    try:
        choice = response.choices[0]
    except (AttributeError, IndexError, TypeError):
        pass
    raise RuntimeError(
        "NVIDIA retornou resposta sem texto; "
        f"modelo={getattr(response, 'model', None) or NVIDIA_MODEL}; "
        f"finish_reason={getattr(choice, 'finish_reason', None)}"
    )


def call_ai(
    system_prompt,
    user_prompt,
    temperature=0.85,
    max_output_tokens=400,
    conversation_history=None,
    *,
    feature="conversations",
    difficulty=None,
):
    """Tenta os provedores conforme dificuldade da tarefa e orçamento por funcionalidade.

    A consulta de cooldown é protegida por lock, mas a chamada HTTP ocorre fora
    dele. Assim, uma requisição lenta da Rem não mantém a Ram presa na fila.
    """
    import ai_router
    import feature_budget

    if not feature_budget.consume(feature):
        print(f"[ORÇAMENTO] Limite diário atingido para '{feature}'. Chamada ignorada.")
        return ""

    level = difficulty or ai_router.classify_task_difficulty(
        system_prompt, user_prompt, feature=feature
    )
    order = ai_router.provider_order_for(level)
    provider_map = {
        "Gemini": (gemini_client, call_gemini),
        "Groq": (groq_client, call_groq),
        "Cloudflare": (bool(CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID), call_cloudflare),
        "OpenRouter": (openrouter_client, call_openrouter),
        "NVIDIA": (nvidia_client, call_nvidia),
    }
    providers = [
        (name, *provider_map[name])
        for name in order
        if name in provider_map
    ]
    request_started = time.monotonic()

    for name, available, function in providers:
        if not available:
            continue
        if not provider_is_ready(name):
            print(f"[IA] {name} ignorado: em período temporário de espera.")
            continue

        provider_started = time.monotonic()
        try:
            print(f"[IA] Tentando provedor {name} (feature={feature}, dificuldade={level}).")
            answer = function(
                system_prompt,
                user_prompt,
                temperature,
                max_output_tokens,
                conversation_history=conversation_history,
            )
            elapsed = time.monotonic() - provider_started
            if answer:
                with provider_state_lock:
                    provider_cooldowns[name] = 0.0
                ai_limits.record_success(name)
                print(f"[IA] Resposta recebida do provedor {name} ({elapsed:.2f}s).")
                print(f"[TEMPO] Geração IA concluída em {time.monotonic() - request_started:.2f}s.")
                return answer
            raise RuntimeError("O provedor retornou uma resposta vazia.")
        except Exception as error:
            elapsed = time.monotonic() - provider_started
            print(f"[TEMPO] Provedor {name} falhou após {elapsed:.2f}s.")
            mark_provider_failure(name, error)

    print(f"[TEMPO] Tentativas de IA concluídas sem resposta em {time.monotonic() - request_started:.2f}s.")
    print("[IA] Todos os provedores configurados falharam ou estão em espera.")
    return ""

