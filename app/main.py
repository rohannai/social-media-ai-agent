import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException, Request
from langchain_core.exceptions import OutputParserException
from ollama import ResponseError
from pydantic import ValidationError

from app.config import Settings
from app.generation import GenerationBusyError, PostGenerator
from app.schemas import GenerationRequest, GenerationResponse


logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.generator = PostGenerator(Settings())
    yield


app = FastAPI(title="Social Media AI Agent", version="0.1.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    """Check whether the API can respond."""
    return {"status": "ok"}


@app.post(
    "/api/generate",
    response_model=GenerationResponse,
    responses={
        429: {"description": "Generation already in progress"},
        502: {"description": "Ollama rejected the request or returned invalid output"},
        503: {"description": "Ollama is unreachable"},
        504: {"description": "Ollama request timed out"},
    },
)
def generate_post(payload: GenerationRequest, request: Request) -> GenerationResponse:
    try:
        return request.app.state.generator.generate(payload)
    except GenerationBusyError as error:
        raise HTTPException(429, "Generation in progress. Try again shortly.") from error
    except httpx.TimeoutException as error:
        logger.warning("Ollama generation timed out")
        raise HTTPException(504, "Ollama timed out during generation.") from error
    except (ConnectionError, httpx.RequestError) as error:
        logger.warning("Ollama connection failed (%s)", type(error).__name__)
        raise HTTPException(503, "Could not reach Ollama. Check that it is running.") from error
    except ResponseError as error:
        logger.warning("Ollama rejected generation (status %s)", error.status_code)
        raise HTTPException(502, "Ollama rejected generation. Check the local model.") from error
    except (OutputParserException, ValidationError) as error:
        logger.warning("Ollama output failed validation (%s)", type(error).__name__)
        raise HTTPException(502, "Ollama returned invalid post data. Try again.") from error

