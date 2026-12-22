"""Testes para geração rara e silenciosa de imagens com IA (ai_images)."""
import base64

import ai_images


class _FakeResponse:
    def __init__(self, status_code=200, content=b"", headers=None, payload=None, text=""):
        self.status_code = status_code
        self.content = content
        self.headers = headers or {}
        self._payload = payload
        self.text = text

    def json(self):
        return self._payload


def test_should_trigger_rare_image_respects_cues_and_chance(monkeypatch):
    ai_images.reset_state()
    monkeypatch.setenv("IMAGE_GEN_ENABLED", "1")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "tok")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc")
    monkeypatch.setenv("IMAGE_GEN_CHANCE", "0.2")

    assert not ai_images.should_trigger_rare_image("rem", "ok", "entendi", rng=0.01)
    assert ai_images.should_trigger_rare_image(
        "rem", "te dei um colar de flores", "Rem sorriu corada!", rng=0.05
    )
    assert not ai_images.should_trigger_rare_image(
        "rem", "te dei um colar de flores", "Rem sorriu corada!", rng=0.80
    )


def test_generate_scene_image_handles_base64_and_quota_silently(monkeypatch):
    ai_images.reset_state()
    monkeypatch.setenv("IMAGE_GEN_ENABLED", "1")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "tok")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc")
    monkeypatch.setenv("IMAGE_GEN_DAILY_LIMIT", "1")
    # Evita chamada de tradução externa no teste
    monkeypatch.setattr(ai_images, "_translate_scene_to_english", lambda char, ctx: ctx)

    fake_png = b"\x89PNG\r\n\x1a\nFAKE"
    b64 = base64.b64encode(fake_png).decode("ascii")

    def fake_post(url, headers=None, json=None, timeout=None):
        assert "flux-1-schnell" in url
        assert "Rem from Re:Zero" in json["prompt"]
        return _FakeResponse(
            status_code=200,
            headers={"content-type": "application/json"},
            payload={"result": {"image": b64}},
        )

    img, status = ai_images.generate_scene_image(
        "rem", "Rem gostou do colar de flores", http_post=fake_post
    )
    assert status == "ok"
    assert img == fake_png

    # Segunda chamada no mesmo dia bate o limite e falha silenciosamente
    img2, status2 = ai_images.generate_scene_image(
        "rem", "outra cena", http_post=fake_post
    )
    assert img2 is None
    assert status2 == "quota_exceeded"


def test_generate_scene_image_handles_http_error_without_raising(monkeypatch):
    ai_images.reset_state()
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "tok")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc")
    monkeypatch.setattr(ai_images, "_translate_scene_to_english", lambda char, ctx: ctx)

    def broken_post(url, headers=None, json=None, timeout=None):
        return _FakeResponse(status_code=429, text="rate limit")

    img, status = ai_images.generate_scene_image(
        "ram", "Ram ficou brava", bypass_limits=True, http_post=broken_post
    )
    assert img is None
    assert status == "http_429"
