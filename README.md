# Social Media AI Agent

Turn a short pasted transcript into a draft LinkedIn post or Instagram caption. The FastAPI service selects a platform-specific prompt, calls a local Llama 3 model through LangChain and Ollama, and validates the result before returning it.

YouTube URL ingestion is on the roadmap. To try a YouTube transcript today, paste a short excerpt into the API. Review generated drafts before publishing.

- [Implementation progress](PROGRESS.md)
- [Code walkthrough and interview guide](LEARNING_GUIDE.md)

## Run on Windows

Open PowerShell in the project root. Create a Python 3.12 environment and install the pinned packages.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Make sure the existing Ollama server is running and lists `llama3:latest`. If the server is off, open the Ollama desktop app or run `ollama serve` in a separate terminal.

```powershell
ollama list
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

If `llama3:latest` is missing, run `ollama pull llama3` first.

Open [Swagger UI](http://127.0.0.1:8000/docs), or send a request from a second PowerShell terminal.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health

$payload = @{
    platform = 'linkedin'
    transcript = 'We put basil seedlings near an east-facing window and watered when the top of the soil felt dry.'
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/generate `
    -ContentType 'application/json' -Body $payload -TimeoutSec 240 |
    ConvertTo-Json -Depth 5
```

| Method and path | Behavior |
| --- | --- |
| `GET /health` | Returns API liveness. |
| `POST /api/generate` | Accepts `linkedin` or `instagram` and 1–1,200 characters of trimmed transcript text. Returns platform, model, hook, body, call to action, and 2–5 hashtags. |

FastAPI returns 422 for invalid input. Generation returns 429 when busy, 502 for rejected requests or malformed model output, 503 when Ollama is unreachable, and 504 when the model request times out. Check the Uvicorn terminal for runtime logs.

Configuration is optional. Run `Copy-Item .env.example .env` to customize the server URL, model, or timeout. Environment variables take precedence over the file.

## Run tests

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

With the API and Ollama running, run the suite with both live model tests enabled. Each live test sends a real HTTP request and prints the generated post and elapsed time.

```powershell
$env:LIVE_API_URL = 'http://127.0.0.1:8000'
.\.venv\Scripts\python.exe -m pytest -q -s
Remove-Item Env:LIVE_API_URL
```

## Architecture

```text
HTTP request -> FastAPI + Pydantic -> platform prompt -> ChatOllama
HTTP response <- validated SocialPost <- Ollama JSON-schema output
```

The single Uvicorn worker shares one generator and one process-local lock. Overlapping generation requests receive 429 immediately. Ollama uses a 2,048-token context, a 384-token generation limit, and a two-minute model keep-alive to balance local memory usage and repeat-request latency. Phase 1 is a local service that accepts pasted text. The roadmap in [PROGRESS.md](PROGRESS.md) tracks YouTube ingestion and the remaining application work.

- [LangChain structured output reference](https://reference.langchain.com/python/langchain-ollama/chat_models/ChatOllama/with_structured_output)
- [FastAPI lifespan testing](https://fastapi.tiangolo.com/advanced/testing-events/)

