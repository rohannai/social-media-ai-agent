from threading import Lock

from langchain_ollama import ChatOllama

from app.config import Settings
from app.prompts import build_post_prompt
from app.schemas import GenerationRequest, GenerationResponse, SocialPost


class GenerationBusyError(Exception):
    """An inference request is already running in this process."""


class PostGenerator:
    def __init__(self, settings: Settings) -> None:
        self._model_name = settings.ollama_model
        self._lock = Lock()
        model = ChatOllama(
            model=settings.ollama_model,
            base_url=str(settings.ollama_base_url),
            client_kwargs={"timeout": settings.ollama_timeout_seconds, "trust_env": False},
            temperature=0.2,
            num_ctx=2048,
            num_predict=384,
            keep_alive="2m",
        )
        self._structured_model = model.with_structured_output(
            SocialPost, method="json_schema"
        )

    def generate(self, request: GenerationRequest) -> GenerationResponse:
        if not self._lock.acquire(blocking=False):
            raise GenerationBusyError

        try:
            chain = build_post_prompt(request.platform) | self._structured_model
            post = chain.invoke({"transcript": request.transcript})
            return GenerationResponse(
                platform=request.platform, model=self._model_name, post=post
            )
        finally:
            self._lock.release()

