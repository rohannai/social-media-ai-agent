import httpx
import pytest
from fastapi.testclient import TestClient
from ollama import Client
from pydantic import ValidationError

from app.main import app
from app.prompts import build_post_prompt
from app.schemas import SocialPost


def test_prompt_keeps_transcript_in_human_message() -> None:
    transcript = "A literal {placeholder} in the transcript."
    messages = build_post_prompt("linkedin").format_messages(transcript=transcript)
    assert "professional tone" in messages[0].content
    assert transcript in messages[1].content
    assert transcript not in messages[0].content


def test_output_validation_rejects_invalid_hashtags() -> None:
    with pytest.raises(ValidationError):
        SocialPost.model_validate(
            {
                "hook": "A garden note",
                "body": "We planted basil.",
                "call_to_action": "What did you plant?",
                "hashtags": ["basil", "#Herbs"],
            }
        )


def test_busy_returns_429() -> None:
    with TestClient(app) as client:
        generator = app.state.generator
        with generator._lock:
            response = client.post(
                "/api/generate", json={"platform": "linkedin", "transcript": "Basil tips"}
            )
        assert response.status_code == 429


@pytest.mark.parametrize(
    ("error", "status"),
    [(ConnectionError, 503), (httpx.ReadTimeout, 504)],
)
def test_ollama_transport_errors(
    monkeypatch: pytest.MonkeyPatch, error: type[Exception], status: int
) -> None:
    def fail_chat(*args: object, **kwargs: object) -> None:
        raise error("Simulated transport failure")

    monkeypatch.setattr(Client, "chat", fail_chat)
    with TestClient(app) as client:
        response = client.post(
            "/api/generate", json={"platform": "instagram", "transcript": "Basil tips"}
        )
    assert response.status_code == status

