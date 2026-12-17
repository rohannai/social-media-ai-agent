import os
from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas import GenerationResponse


TRANSCRIPT = (
    "We put basil seedlings near an east-facing window and checked the soil every "
    "morning. We watered when the top of the soil felt dry."
)


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "payload",
    [
        {"platform": "youtube", "transcript": TRANSCRIPT},
        {"platform": "linkedin", "transcript": "   "},
        {"platform": "instagram", "transcript": "a" * 1201},
        {"platform": "linkedin"},
    ],
)
def test_reject_invalid_input(client: TestClient, payload: dict[str, str]) -> None:
    assert client.post("/api/generate", json=payload).status_code == 422


@pytest.mark.parametrize("platform", ["linkedin", "instagram"])
def test_live_generation(platform: str) -> None:
    base_url = os.getenv("LIVE_API_URL")
    if not base_url:
        pytest.skip("Set LIVE_API_URL to exercise a running API and real Ollama model.")

    with httpx.Client(base_url=base_url, timeout=240, trust_env=False) as client:
        response = client.post(
            "/api/generate", json={"platform": platform, "transcript": TRANSCRIPT}
        )

    assert response.status_code == 200, response.text
    generated = GenerationResponse.model_validate(response.json())
    assert generated.platform == platform
    assert generated.model == os.getenv("OLLAMA_MODEL", "llama3:latest")
    print(f"\n{platform} ({response.elapsed.total_seconds():.2f}s): {generated.post.model_dump_json()}")

