"""Acompanha limites de uso das IAs e monta o relatório do /limites_ia.

O estado fica em memória: reiniciar o bot zera contagens e bloqueios vistos.
OpenRouter e Cloudflare são consultados ao vivo; o Groq informa limites nos
cabeçalhos; Gemini e NVIDIA são acompanhados pelas chamadas e erros observados.
"""
from __future__ import annotations

import asyncio
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

OWNER_ID = "928304614594449459"
PROVIDERS = ("Gemini", "Groq", "Cloudflare", "OpenRouter", "NVIDIA")

_lock = threading.Lock()
_limits: dict[str, dict] = {}       # último limite atingido
_errors: dict[str, dict] = {}       # última falha que não é de limite
_calls: dict[str, tuple] = {}       # (dia, quantidade)
_groq_headers: dict = {}            # cabeçalhos x-ratelimit-* mais recentes
_gemini_daily_limit_seen: int | None = None


def reset_state() -> None:
    global _gemini_daily_limit_seen
    with _lock:
        _limits.clear()
        _errors.clear()
        _calls.clear()
        _groq_headers.clear()
        _gemini_daily_limit_seen = None


# --- Tempo -----------------------------------------------------------------

def _zone(name: str):
    # A cota diária do Gemini vira à meia-noite do Pacífico; as demais, em UTC.
    return ZoneInfo("America/Los_Angeles") if name == "Gemini" else timezone.utc


def _day(name: str, now: float) -> str:
    return datetime.fromtimestamp(now, _zone(name)).date().isoformat()


def next_daily_reset(name: str, now: float) -> float:
    zone = _zone(name)
    tomorrow = datetime.fromtimestamp(now, zone).date() + timedelta(days=1)
    return datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=zone).timestamp()


def parse_duration(text) -> float | None:
    """Converte '2m59.56s', '1h2m', '120ms' ou '39' em segundos."""
    value = str(text or "").strip().lower()
    if re.fullmatch(r"\d+(\.\d+)?", value):
        return float(value)
    if not re.fullmatch(r"(\d+(\.\d+)?(ms|h|m|s))+", value):
        return None
    units = {"h": 3600, "m": 60, "s": 1, "ms": 0.001}
    return sum(float(n) * units[u] for n, u in re.findall(r"(\d+(?:\.\d+)?)(ms|h|m|s)", value))


def format_duration(seconds: float) -> str:
    total = max(0, int(seconds + 0.999))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h {minutes}min"
    if minutes:
        return f"{minutes}min {secs}s"
    return f"{secs}s"


# --- Registro --------------------------------------------------------------

def _count_locked(name: str, now: float) -> None:
    day = _day(name, now)
    previous_day, amount = _calls.get(name, (day, 0))
    _calls[name] = (day, amount + 1 if previous_day == day else 1)


def record_success(name: str, now: float | None = None) -> None:
    now = time.time() if now is None else now
    with _lock:
        _count_locked(name, now)
        _limits.pop(name, None)
        _errors.pop(name, None)


def record_groq_headers(headers, now: float | None = None) -> None:
    now = time.time() if now is None else now
    try:
        found = {str(k).lower(): str(v) for k, v in headers.items()
                 if str(k).lower().startswith("x-ratelimit-")}
    except Exception:
        return
    if found:
        with _lock:
            _groq_headers.clear()
            _groq_headers.update(found, seen_at=now)


def _error_headers(error) -> dict:
    try:
        headers = error.response.headers
        return {str(k).lower(): str(v) for k, v in headers.items()}
    except Exception:
        return {}


def _search(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(1) if match else None


def classify_error(name: str, error, now: float) -> dict:
    """Devolve {'kind': limit|auth|credit|error, 'window', 'until', 'quota'}."""
    text = str(error)
    low = text.lower()
    headers = _error_headers(error)
    status = getattr(error, "status_code", None) or getattr(error, "code", None)
    if not isinstance(status, int):
        found = _search(r"\b(401|402|403|429)\b", low)
        status = int(found) if found else None

    is_limit = status == 429 or any(term in low for term in (
        "rate limit", "rate_limit", "quota", "resource_exhausted",
        "too many requests", "daily free allocation",
    ))
    if not is_limit:
        kind = "auth" if status in (401, 403) else "credit" if status == 402 else "error"
        return {"kind": kind, "window": None, "until": None, "quota": None}

    window = None
    if re.search(r"per[\s_-]?day|\((?:rpd|tpd)\)|daily|quota_exceeded", low):
        window = "dia"
    elif re.search(r"per[\s_-]?min|\((?:rpm|tpm)\)", low):
        window = "minuto"

    until = None
    if window == "dia" and name in ("Gemini", "Cloudflare"):
        until = next_daily_reset(name, now)
    if until is None:
        wait = parse_duration(headers.get("retry-after"))
        if wait is None:
            wait = parse_duration(_search(r"retryDelay['\"]?\s*:\s*['\"]([\d.hms]+)", text))
        if wait is None:
            wait = parse_duration(_search(r"(?:try again|retry) in ((?:\d+(?:\.\d+)?(?:ms|h|m|s))+)", text))
        if wait is not None:
            until = now + wait
    if until is None:
        reset = (headers.get("x-ratelimit-reset")
                 or headers.get("ratelimit-reset")
                 or headers.get("x-ratelimit-reset-requests")
                 or headers.get("x-ratelimit-reset-tokens")
                 or _search(r"x-ratelimit-reset['\"]?\s*:\s*['\"]?(\d{10,13})", text))
        if reset:
            reset_text = str(reset).strip()
            if reset_text.isdigit() and len(reset_text) >= 10:
                until = int(reset_text) / (1000 if len(reset_text) >= 13 else 1)
            else:
                wait = parse_duration(reset_text)
                if wait is not None:
                    until = now + wait
    if until is None and name == "Groq":
        for resource in ("requests", "tokens"):
            if headers.get(f"x-ratelimit-remaining-{resource}") == "0":
                wait = parse_duration(headers.get(f"x-ratelimit-reset-{resource}"))
                if wait is not None:
                    until = now + wait
                    break
    if until is None and window == "dia" and name == "OpenRouter":
        until = next_daily_reset(name, now)

    quota = _search(r"quotaValue['\"]?\s*:\s*['\"]?(\d+)", text)
    return {"kind": "limit", "window": window, "until": until,
            "quota": int(quota) if quota else None}


def record_failure(name: str, error, now: float | None = None) -> None:
    global _gemini_daily_limit_seen
    now = time.time() if now is None else now
    if name == "Groq":
        record_groq_headers(_error_headers(error), now)
    info = classify_error(name, error, now)
    info["at"] = now
    with _lock:
        _count_locked(name, now)
        if info["kind"] == "limit":
            _limits[name] = info
            _errors.pop(name, None)
            if name == "Gemini" and info["window"] == "dia" and info["quota"]:
                _gemini_daily_limit_seen = info["quota"]
        else:
            _errors[name] = info


# --- Consultas ao vivo -----------------------------------------------------

def fetch_openrouter() -> dict:
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        return {}
    try:
        response = httpx.get("https://openrouter.ai/api/v1/key",
                             headers={"Authorization": f"Bearer {key}"}, timeout=10.0)
        if response.status_code != 200:
            return {"problem": f"consulta recusada (HTTP {response.status_code})"}
        return {"data": response.json().get("data") or {}}
    except Exception as error:
        return {"problem": f"consulta falhou ({type(error).__name__})"}


def fetch_cloudflare(now: float | None = None) -> dict:
    now = time.time() if now is None else now
    account = os.getenv("CLOUDFLARE_ACCOUNT_ID")
    token = os.getenv("CLOUDFLARE_ANALYTICS_TOKEN") or os.getenv("CLOUDFLARE_API_TOKEN")
    if not (account and token):
        return {}
    query = (
        "query($account: string!, $day: Date!) { viewer { "
        "accounts(filter: {accountTag: $account}) { "
        "aiInferenceAdaptiveGroups(limit: 1, filter: {date_geq: $day, date_leq: $day}) "
        "{ sum { totalNeurons } } } } }"
    )
    try:
        response = httpx.post(
            "https://api.cloudflare.com/client/v4/graphql",
            headers={"Authorization": f"Bearer {token}"},
            json={"query": query,
                  "variables": {"account": account, "day": _day("Cloudflare", now)}},
            timeout=10.0,
        )
        body = response.json()
        if response.status_code != 200 or body.get("errors"):
            return {"problem": "não consegui ler o consumo; o token precisa da "
                               "permissão **Account Analytics: Read**"}
        groups = body["data"]["viewer"]["accounts"][0]["aiInferenceAdaptiveGroups"]
        return {"used": float(groups[0]["sum"]["totalNeurons"]) if groups else 0.0}
    except Exception as error:
        return {"problem": f"consulta falhou ({type(error).__name__})"}


# --- Relatório -------------------------------------------------------------

def _when(until: float, now: float) -> str:
    # <t:...> o Discord mostra no horário local de quem lê.
    return f"em **{format_duration(until - now)}** (<t:{int(until)}:f>)"


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "") or default)
    except ValueError:
        return default


def build_report(configured, cooldowns: dict, openrouter: dict, cloudflare: dict,
                 now: float | None = None) -> str:
    """`cooldowns` = segundos até o bot voltar a tentar cada provedor."""
    now = time.time() if now is None else now
    with _lock:
        limits = {k: dict(v) for k, v in _limits.items()}
        errors = {k: dict(v) for k, v in _errors.items()}
        calls = {k: n for k, (day, n) in _calls.items() if day == _day(k, now)}
        groq = dict(_groq_headers)
        gemini_seen = _gemini_daily_limit_seen

    blocks = []
    for name in PROVIDERS:
        if name not in configured:
            blocks.append(f"⚪ **{name}**: sem chave configurada")
            continue
        details = []
        limit = limits.get(name)
        # Esgotamento visto na consulta ao vivo, mesmo sem nenhuma falha.
        exhausted = False

        if name == "OpenRouter":
            data = openrouter.get("data") or {}
            free = data.get("free_model_daily_requests") or {}
            if free.get("remaining") is not None:
                details.append(f"Faltam **{free['remaining']}** de {free.get('limit', '?')} "
                               f"pedidos grátis hoje (usados: {free.get('used', '?')})")
                exhausted = free["remaining"] <= 0
            elif not openrouter.get("problem"):
                details.append("Saldo diário grátis não informado pelo OpenRouter")
            if data.get("limit_remaining") is not None:
                details.append(f"Crédito restante da chave: {data['limit_remaining']}")
            if openrouter.get("problem"):
                details.append(f"Saldo: {openrouter['problem']}")

        elif name == "Cloudflare":
            if "used" in cloudflare:
                total = _env_int("CLOUDFLARE_DAILY_NEURONS", 10000)
                left = max(0, total - cloudflare["used"])
                details.append(f"Faltam **~{left:.0f}** de {total} neurons grátis hoje "
                               "(a medição atrasa alguns minutos)")
                exhausted = left <= 0
            elif cloudflare.get("problem"):
                details.append(f"Saldo: {cloudflare['problem']}")

        elif name == "Groq":
            if groq:
                age = now - groq["seen_at"]
                for resource, label, window in (("requests", "pedidos", "hoje"),
                                                ("tokens", "tokens", "neste minuto")):
                    left = groq.get(f"x-ratelimit-remaining-{resource}")
                    total = groq.get(f"x-ratelimit-limit-{resource}")
                    if left is None:
                        continue
                    reset = parse_duration(groq.get(f"x-ratelimit-reset-{resource}"))
                    if resource == "tokens" and reset is not None and age >= reset:
                        details.append(f"Tokens por minuto: já recarregou (limite {total})")
                    else:
                        details.append(f"Faltam **{left}** de {total} {label} {window}")
                details.append(f"Medido há {format_duration(age)}")
            else:
                details.append("Saldo aparece depois da primeira resposta do Groq")

        elif name == "Gemini":
            used = calls.get(name, 0)
            total = _env_int("GEMINI_DAILY_LIMIT", 0) or gemini_seen
            spent = bool(limit and limit["window"] == "dia"
                         and (limit["until"] or 0) > now)
            if total:
                left = 0 if spent else max(0, total - used)
                details.append(f"Estimativa: faltam **~{left}** de {total} "
                               f"pedidos hoje (feitos pelo bot: {used})")
            else:
                details.append(f"Pedidos do bot hoje: {used}. Para estimar quanto falta, "
                               "defina GEMINI_DAILY_LIMIT")

        elif name == "NVIDIA":
            used = calls.get(name, 0)
            details.append(f"Chamadas do bot hoje: {used}. O painel da NVIDIA mostra "
                           "os limites/saldo da conta; este comando acompanha erros e cooldown.")

        active = limit and (limit["until"] is None or limit["until"] > now)
        retry = cooldowns.get(name, 0)
        if active:
            window = f" por {limit['window']}" if limit["window"] else ""
            if limit["until"]:
                status = f"🔴 limite{window} atingido, volta {_when(limit['until'], now)}"
            elif retry > 0:
                status = (f"🔴 limite{window} atingido; a API não disse quando volta. "
                          f"O bot testa de novo em {format_duration(retry)}")
            else:
                status = (f"🟡 bateu o limite{window} há {format_duration(now - limit['at'])}; "
                          "a API não disse quando volta. O bot testa no próximo uso")
        elif exhausted:
            status = f"🔴 cota diária esgotada, volta {_when(next_daily_reset(name, now), now)}"
        elif limit:
            status = "🟡 o prazo do limite já passou; falta uma resposta para confirmar"
        elif name in errors:
            kind = {"auth": "chave recusada", "credit": "sem crédito"}.get(
                errors[name]["kind"], "erro que não é de limite")
            status = f"🟠 {kind} há {format_duration(now - errors[name]['at'])}"
            if retry > 0:
                status += f"; o bot testa de novo em {format_duration(retry)}"
        else:
            status = "🟢 nenhum limite detectado"

        blocks.append("\n".join([f"**{name}**: {status}"] + [f"└ {d}" for d in details]))

    return ("**Limites das IAs**\n\n" + "\n\n".join(blocks)
            + "\n\n-# Contagens e bloqueios zeram quando o bot reinicia.")[:1990]


async def current_report() -> str:
    import providers

    openrouter, cloudflare = await asyncio.gather(
        asyncio.to_thread(fetch_openrouter), asyncio.to_thread(fetch_cloudflare))
    with providers.provider_state_lock:
        cooldowns = {name: max(0.0, until - time.monotonic())
                     for name, until in providers.provider_cooldowns.items()}
    return build_report(providers.configured_provider_names, cooldowns,
                        openrouter, cloudflare)


def register_command(tree) -> None:
    """Registra o /limites_ia, exclusivo do OWNER_ID (nem outros admins usam)."""

    @tree.command(name="limites_ia",
                  description="[Dono] Limites de uso das IAs e quando voltam")
    async def limites_ia(interaction):
        if str(interaction.user.id) != OWNER_ID:
            await interaction.response.send_message(
                "Este comando é exclusivo do proprietário do bot.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        try:
            text = await current_report()
        except Exception as error:
            print(f"[SLASH] limites_ia: {type(error).__name__}")
            text = "Não consegui montar o relatório agora."
        await interaction.followup.send(text, ephemeral=True)
