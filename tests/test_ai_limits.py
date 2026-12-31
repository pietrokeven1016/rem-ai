import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import discord
import pytest

import ai_limits

NOW = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc).timestamp()


@pytest.fixture(autouse=True)
def clean():
    ai_limits.reset_state()
    yield
    ai_limits.reset_state()


def failure(text, status=429, headers=None):
    error = RuntimeError(text)
    error.status_code = status
    error.response = SimpleNamespace(headers=headers or {})
    return error


def report(**extra):
    args = dict(configured=ai_limits.PROVIDERS, cooldowns={}, openrouter={},
                cloudflare={}, now=NOW)
    args.update(extra)
    return ai_limits.build_report(**args)


def test_gemini_daily_limit_resets_at_pacific_midnight():
    info = ai_limits.classify_error("Gemini", failure(
        "429 RESOURCE_EXHAUSTED {'quotaId': 'GenerateRequestsPerDayPerProject', "
        "'quotaValue': '20', 'retryDelay': '39s'}"), NOW)
    assert info["window"] == "dia" and info["quota"] == 20
    assert info["until"] == NOW + 20 * 3600  # 08:00 UTC do dia seguinte


def test_groq_uses_retry_after():
    info = ai_limits.classify_error(
        "Groq", failure("tokens per minute (TPM)", headers={"retry-after": "7"}), NOW)
    assert info["window"] == "minuto" and info["until"] == NOW + 7


def test_cloudflare_daily_allocation_resets_at_utc_midnight():
    info = ai_limits.classify_error("Cloudflare", failure(
        "3036 you have used up your daily free allocation of 10,000 neurons"), NOW)
    assert info["until"] == NOW + 12 * 3600


def test_openrouter_reset_header_in_milliseconds():
    info = ai_limits.classify_error("OpenRouter", failure(
        "free-models-per-day", headers={"x-ratelimit-reset": str(int((NOW + 90) * 1000))}), NOW)
    assert info["until"] == NOW + 90



def test_nvidia_retry_after_is_used_for_cooldown():
    info = ai_limits.classify_error(
        "NVIDIA", failure("429 rate limit exceeded", headers={"retry-after": "45"}), NOW)
    assert info["kind"] == "limit"
    assert info["until"] == NOW + 45

def test_timeout_is_not_a_limit_and_success_clears_state():
    ai_limits.record_failure("Groq", TimeoutError("timed out"), NOW)
    assert "erro que não é de limite" in report()
    ai_limits.record_failure("Groq", failure("rate limit", headers={"retry-after": "60"}), NOW)
    assert "volta em **1min 0s**" in report()
    ai_limits.record_success("Groq", NOW)
    assert "🔴" not in report()


def test_report_shows_remaining():
    ai_limits.record_groq_headers({
        "x-ratelimit-remaining-requests": "900", "x-ratelimit-limit-requests": "1000"}, NOW)
    text = report(
        openrouter={"data": {"free_model_daily_requests":
                             {"used": 50, "limit": 50, "remaining": 0}}},
        cloudflare={"used": 2500.0})
    assert "**900** de 1000" in text
    assert "~7500" in text
    assert "cota diária esgotada" in text


def test_command_only_answers_the_owner(monkeypatch):
    async def fake_report():
        return "relatório"

    monkeypatch.setattr(ai_limits, "current_report", fake_report)
    tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
    ai_limits.register_command(tree)
    callback = tree.get_command("limites_ia").callback

    def run(user_id):
        sent = []

        async def send(text, ephemeral=False):
            sent.append((text, ephemeral))

        async def defer(ephemeral=False):
            pass

        asyncio.run(callback(SimpleNamespace(
            user=SimpleNamespace(id=user_id),
            response=SimpleNamespace(send_message=send, defer=defer),
            followup=SimpleNamespace(send=send))))
        return sent

    assert run(928304614594449459) == [("relatório", True)]
    assert "exclusivo" in run(1)[0][0]


def test_gemini_estimate_is_zero_when_daily_limit_hit():
    ai_limits.record_failure("Gemini", failure(
        "{'quotaId': 'RequestsPerDay', 'quotaValue': '20'}"), NOW)
    assert "faltam **~0** de 20" in report()
