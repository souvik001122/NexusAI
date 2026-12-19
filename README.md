# NexusAI — Agentic Research & Knowledge Copilot

NexusAI is being built in small, runnable stages. This first complete vertical
slice combines document RAG, a LangGraph research workflow, an MCP server, and a
Next.js interface on top of PostgreSQL and FAISS.

## Run locally with Docker

Prerequisites: Docker Desktop with Docker Compose. Create a local environment
file, then start the services:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
```

The API is available at <http://localhost:8000>; interactive API documentation
is at <http://localhost:8000/docs>. The web client is at
<http://localhost:3000>, and the MCP endpoint is at
<http://localhost:8001/mcp>. On first ingestion, the backend downloads the
configured sentence-transformers model and caches it in a Docker volume. Set
`LLM_API_KEY` in `.env` to enable hosted-model research chat; an
OpenAI-compatible local endpoint can be configured with `LLM_BASE_URL` and
`LLM_MODEL`.

The local Compose configuration uses a development-only PostgreSQL password.
Replace it and use managed secrets before deploying anywhere shared or public.

### Current API

- `GET /health` — API and database readiness.
- `POST /documents` — upload a UTF-8 `.txt`/`.md` file or a text-based `.pdf`.
- `GET /documents` — list ingested documents.
- `GET /documents/{document_id}` — inspect a document and its chunk count.
- `DELETE /documents/{document_id}` — remove a document and its indexed chunks.
- `POST /search` — semantic search with document and chunk citations.
- `POST /research/chat` — LangGraph planner, retrieval, answer, and verification
  flow. Configure an OpenAI-compatible model endpoint with `LLM_BASE_URL`,
  `LLM_MODEL`, and (for hosted providers) `LLM_API_KEY`.
- MCP server at <http://localhost:8001/mcp> — exposes cited document search and
  read-only document analytics over the Streamable HTTP transport.

PDFs that require OCR are not supported yet. Uploads are limited to 10 MiB by
default; configure `MAX_UPLOAD_BYTES` to change this limit.
The research chat returns `503` until an LLM API key is configured for the
default OpenAI endpoint. Local OpenAI-compatible endpoints such as Ollama can
be selected with `LLM_BASE_URL` and `LLM_MODEL`.
The MCP port is bound to localhost in the development Compose file and its
analytics tools use fixed, read-only ORM queries rather than accepting arbitrary
SQL. Add authentication and TLS before exposing either service to a network.
The frontend proxies API requests through Next.js to avoid browser-side CORS
configuration.

### Tests and checks

```powershell
$testPath = Join-Path (Get-Location) 'backend\tests'
docker compose run --rm --no-deps -v "${testPath}:/tmp/tests:ro" api sh -c "python -m pip install --no-cache-dir 'pytest>=8.3,<9' && PYTHONPATH=/app python -m pytest -q -p no:cacheprovider /tmp/tests"
docker compose build web
```

The first command runs all backend unit tests in the same dependency image as
the API. The frontend image build runs the production Next.js build and
TypeScript checks. The ESLint command can be run from the `frontend` directory
as `node .\node_modules\eslint\bin\eslint.js src`.

## Architecture

```text
backend/app/
  api/routes/       HTTP endpoints
  core/             Runtime configuration
  db/               SQLAlchemy engine and session
  models/           PostgreSQL document and chunk records
  schemas/          Validated API request/response types
  services/         Text extraction, chunking, and embeddings/FAISS
  mcp/              Streamable HTTP MCP server and tools
frontend/src/app/   Next.js document library and research chat
```

PostgreSQL is the source of truth for document metadata, chunks, and embedding
vectors. FAISS is rebuilt from those stored vectors when the API starts, so
restarting the container does not lose the searchable corpus. The MCP search
tool delegates to the API so it always uses the live FAISS index. The current
deployment runs a single API worker; scaling needs a shared indexing strategy.

## Roadmap

1. **Built:** ingestion, PostgreSQL persistence, FAISS search, and citations.
2. **Built:** LangGraph planner, retrieval, answer-generation, and
   citation-verification nodes.
3. **Built:** MCP document search and constrained, read-only SQL analytics.
4. **Built:** Next.js document management, research chat, and citation display.
5. **Next:** database migrations, authentication, observability, and deployment
   hardening.
