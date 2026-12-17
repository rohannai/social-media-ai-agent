# Phase 1 learning guide

Follow a request from the HTTP boundary to Ollama and back. The walkthrough follows the source in order and groups lines that form a single statement.

## 1. The API entry point in `app/main.py`

| Line or statement | Meaning |
| --- | --- |
| `import logging` | Provides Python's logging API. The app uses Uvicorn's error logger so model failures appear with server logs. |
| `AsyncIterator`, `asynccontextmanager` | The first describes the lifespan function's return type. The second lets FastAPI run code around one `yield`. |
| `httpx`, `ResponseError` | HTTPX supplies network and timeout exceptions. Ollama's Python client supplies errors for rejected server responses. |
| `FastAPI`, `HTTPException`, `Request` | These create the ASGI app, return an intentional HTTP error, and expose the current app through an incoming request. |
| `OutputParserException`, `ValidationError` | These represent LangChain parsing and Pydantic validation failures. |
| `from app...` | These imports bring in the project's settings, generator, and API data models. |
| `logger = logging.getLogger(...)` | Gets the named logger. Error logs record categories and status codes so raw transcript and generated text stay out of those logs. |
| `@asynccontextmanager` and `lifespan` | FastAPI enters this function at startup. `app.state.generator` stores a shared generator, and `yield` lets startup finish. Constructing the client leaves model loading to Ollama when it receives a request. |
| `app = FastAPI(...)` | Creates the application referenced by `app.main:app`. FastAPI uses the title and version in Swagger. |
| `@app.get("/health")` and `health()` | Connect a GET route to a function returning a small dictionary. This tests HTTP liveness independently of model availability. |
| `@app.post(...)` | Connects a POST route and registers its successful response schema and expected errors in OpenAPI. |
| `generate_post(payload, request)` | FastAPI validates the JSON body as `GenerationRequest` and injects the current HTTP request. The synchronous handler runs in a thread pool, which lets the event loop continue serving other requests during inference. |
| `return request.app.state.generator.generate(payload)` | Delegates model work to the shared service and returns the validated result. |
| `except ... raise HTTPException(...)` | Translates a busy generator to 429, timeouts to 504, network failures to 503, and upstream response or parsing errors to 502. Timeouts are checked before the broader HTTPX request error. `from error` preserves the Python exception chain. |

## 2. Configuration in `app/config.py`

- `BaseSettings` gives a Pydantic model the ability to read environment variables. `SettingsConfigDict` points it at the UTF-8 `.env` file in the working directory.
- `HttpUrl` validates the server address as an HTTP or HTTPS URL. `Field` requires a nonempty model name and a positive timeout.
- Defaults use the local Ollama server, the existing model, and a 180-second HTTP timeout. The timeout applies to HTTP operations while waiting for Ollama.

## 3. Data contracts in `app/schemas.py`

| Statement | Meaning |
| --- | --- |
| `Literal["linkedin", "instagram"]` | Restricts the platform to two exact values. |
| `Annotated[str, StringConstraints(...)]` | Adds validation rules to ordinary strings. `Text` trims whitespace and must have content. `Hashtag` must start with `#` and contain ASCII letters, digits, or underscores. |
| `GenerationRequest(BaseModel)` | Defines what clients send. `ConfigDict` rejects extra keys and strips whitespace. `Field` bounds the transcript length. |
| `SocialPost(BaseModel)` | Defines the model output. The three text fields must have content, and the hashtag list must have two to five valid entries. |
| `GenerationResponse(BaseModel)` | Wraps the generated post with platform and model metadata supplied by the application. |

A schema can prove that a hook is present and a hashtag is formatted correctly. Factual grounding still depends on the prompt, the model, and human review.

## 4. Prompts in `app/prompts.py`

- `ChatPromptTemplate` builds role-based messages. The `Platform` import ties the function to the same platform values the API accepts.
- `PLATFORM_STYLE` maps each platform to a tone. `build_post_prompt(platform)` selects that style and returns a template.
- `from_messages(...)` puts writing instructions in the system message and the pasted transcript in the human message. The instructions ask for source-grounded claims and tell the model to treat the transcript as material.
- `.partial(...)` fills platform and style early. The final transcript is inserted when the chain runs, preserving ordinary braces in the input. Separating message roles provides guidance to the model. It gives no guarantee that the model will follow every instruction.

## 5. Inference in `app/generation.py`

| Statement | Meaning |
| --- | --- |
| `from threading import Lock` | Imports a synchronization primitive shared across request threads. |
| `from langchain_ollama import ChatOllama` | Imports the LangChain adapter that sends requests to the Ollama server. |
| `GenerationBusyError` | Names the case where another request already holds the lock, allowing the API to return a specific error. |
| `PostGenerator.__init__(settings)` | Saves model identity, creates the shared lock, and configures the client once per process. |
| `client_kwargs` | Sets the HTTP timeout and tells HTTPX to use the configured Ollama URL without reading environment proxy settings. |
| `temperature=0.2` | Lowers randomness. It can still produce different wording across calls. |
| `num_ctx=2048`, `num_predict=384`, `keep_alive="2m"` | Bound the context and generated output in tokens, then allow Ollama to keep the model warm briefly after use. A token is a model-specific piece of text. |
| `with_structured_output(SocialPost, method="json_schema")` | Uses JSON Schema to guide generation in Ollama and parses the result into a Pydantic object. |
| `self._lock.acquire(blocking=False)` | Attempts to reserve inference immediately. If it fails, the busy exception goes back to the API. |
| `build_post_prompt(...) \| self._structured_model` | The pipe composes a LangChain runnable that formats the prompt and sends it to the model with structured parsing. |
| `chain.invoke({"transcript": ...})` | Executes the chain synchronously and returns the parsed post. |
| `return GenerationResponse(...)` | Packages the validated draft with its platform and model. |
| `finally: self._lock.release()` | Releases the lock even when the network or model fails, so future requests can run. |

One Uvicorn worker is intentional. A second process would get its own lock. This design keeps the concurrency limit within the local backend process.

## 6. Tests and project files

- `tests/test_api.py` uses `TestClient` inside a context manager to run the lifespan. `pytest.mark.parametrize` runs the same test with different inputs. Live tests use HTTPX against an actual server when `LIVE_API_URL` is set. They parse the returned JSON as `GenerationResponse` and check platform and model identity.
- `tests/test_generation.py` checks prompt role placement, output validation, and the busy path. The transport tests use pytest's `monkeypatch` to raise network exceptions at the Ollama client boundary and check the error codes. The live tests are the evidence for actual generation.
- `app/__init__.py` identifies the directory as a Python package.
- `requirements.txt` pins installed packages, including indirect dependencies, for repeatable setup. `.venv` keeps them isolated from global Python.
- `.env.example` documents local settings. `.gitignore` keeps local settings, dependencies, and caches out of Git. `pytest.ini` points pytest at the tests directory.
- `README.md` documents use. `PROGRESS.md` records implementation and verification.

## Interview practice

1. Trace an Instagram request from JSON validation to the response. Explain which fields Ollama generates and which fields Python adds.
2. Explain the difference between liveness and readiness. How would you check model availability independently of the health endpoint?
3. Explain why the API returns 429 for overlapping requests and why the lock is released in `finally`. Describe what changes with multiple worker processes.
4. Explain what JSON Schema guarantees about response shape and what you would evaluate separately to measure content quality.
5. Explain the difference between characters and tokens. Describe why long transcripts will need a different strategy when chunking and summarization are added.

