# NexusAI - Agentic Research & Knowledge Copilot

**An agentic research and knowledge copilot for your documents.**

NexusAI is a local-first application for uploading text documents, searching
their contents, and asking questions with source citations. It combines a
Next.js interface with a FastAPI backend, a LangGraph research workflow, FAISS
semantic search, PostgreSQL persistence, and an MCP server.

## What it does

- Upload, browse, and remove `.txt`, `.md`, and text-based `.pdf` documents.
- Extract and chunk document text, create Sentence Transformers embeddings, and
  index the vectors in FAISS.
- Search document chunks and return their filenames, chunk indexes, and
  similarity scores.
- Ask research questions and receive answers grounded in retrieved excerpts,
  with citations to the source document chunks.
- Connect MCP clients to document search and read-only document analytics tools.
- Run the web app, API, MCP server, and PostgreSQL together with Docker Compose.

## Architecture

```mermaid
flowchart LR
    Browser --> Web["Next.js web app"]
    Web --> API["FastAPI"]
    API --> Graph["LangGraph research workflow"]
    Graph --> Plan["Planning"]
    Plan --> Retrieve["Document retrieval"]
    Retrieve --> FAISS["FAISS vector index"]
    Retrieve --> DB["PostgreSQL documents and chunks"]
    Graph --> Answer["Grounded answer generation"]
    Answer --> Verify["Citation and support verification"]
    Verify --> API
    Graph --> LLM["OpenAI-compatible LLM provider"]
    MCP["MCP server"] --> API
    MCP --> DB
```

PostgreSQL stores document metadata, extracted chunks, and their embeddings.
The API rebuilds its in-memory FAISS index from those stored vectors at startup.
The MCP document-search tool calls the API so it uses the live index; its
analytics tool runs fixed, read-only SQLAlchemy queries against PostgreSQL.

## Technology

| Area | Technology |
| --- | --- |
| Frontend | Next.js, React, TypeScript |
| API | Python, FastAPI, SQLAlchemy |
| Research workflow | LangGraph |
| Retrieval | Sentence Transformers, FAISS |
| Database | PostgreSQL |
| Tool integration | MCP Streamable HTTP |
| Local development | Docker Compose |
| Chat model | OpenAI-compatible API, such as Groq |

## Run locally

### Prerequisites

- Docker Desktop with Docker Compose
- A Groq API key (or credentials for another supported OpenAI-compatible chat
  provider) to use research chat

Clone the repository and create your local environment file:

```powershell
git clone https://github.com/souvik001122/NexusAI.git
cd NexusAI
Copy-Item .env.example .env
```

On macOS or Linux, use `cp .env.example .env` instead of `Copy-Item`.

### Configure the environment

Edit `.env`. Use a strong local database password, and make sure
`POSTGRES_PASSWORD` matches the password in `DATABASE_URL`. URL-encode reserved
characters if your password contains them. For Groq, set:

```dotenv
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_API_KEY=your-groq-api-key
LLM_MODEL=openai/gpt-oss-20b
```

Keep `.env` private; it is ignored by Git. Never put a real API key in
`.env.example` or commit it to the repository.

### Start the services

```powershell
docker compose up --build -d
docker compose ps
```

On first use, Docker builds the services and the API downloads the configured
embedding model when it is first needed. Open:

- Web app: <http://localhost:3000>
- API health: <http://localhost:8000/health>
- Interactive API docs: <http://localhost:8000/docs>
- MCP Streamable HTTP endpoint: <http://localhost:8001/mcp>

To follow API startup logs:

```powershell
docker compose logs -f api
```

Stop the services with `docker compose down`. This preserves the PostgreSQL
volume and its documents.

## Use the application

1. Open the web app and upload a text-based PDF, Markdown, or UTF-8 text file.
2. Wait for indexing to complete; the document library shows its chunk count.
3. Ask a question in the research chat. Answers include references to the
   retrieved document chunks.

The API can also be used directly:

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Check API and database readiness |
| `POST /documents` | Upload a `.txt`, `.md`, or `.pdf` file as multipart form data |
| `GET /documents` | List documents and their chunk counts |
| `GET /documents/{document_id}` | Get document details |
| `DELETE /documents/{document_id}` | Delete a document and its chunks |
| `POST /search` | Search document chunks |
| `POST /research/chat` | Run the LangGraph research workflow |

Example request for `POST /research/chat`:

```json
{
  "message": "Summarize the report's main findings.",
  "top_k": 5
}
```

The response contains an `answer` and a `citations` array with the source
filename, chunk index, text, and retrieval score. Upload limits and retrieval
settings are configurable in `.env`; see `.env.example`.

## MCP tools

The MCP server uses the Streamable HTTP transport and exposes:

| Tool | Purpose |
| --- | --- |
| `search_documents(query, limit)` | Search indexed documents and return cited excerpts |
| `get_document_analytics(days)` | Return document and chunk counts, recent uploads, and largest documents |

Analytics use predefined read-only queries; the server does not accept
arbitrary SQL from clients.

## Tests and checks

Run the backend unit tests using the API image:

```powershell
$testPath = Join-Path (Get-Location) 'backend\tests'
docker compose run --rm --no-deps -v "${testPath}:/tmp/tests:ro" api sh -c "python -m pip install --no-cache-dir 'pytest>=8.3,<9' && PYTHONPATH=/app python -m pytest -q -p no:cacheprovider /tmp/tests"
```

Build the web image to run its production build and TypeScript checks:

```powershell
docker compose build web
```

Run ESLint from the `frontend` directory:

```powershell
node .\node_modules\eslint\bin\eslint.js src
```

## Current limitations

- Scanned PDFs requiring OCR are not supported; PDF uploads must contain
  extractable text.
- Retrieval currently uses dense semantic search with a configurable top-k;
  it does not include hybrid keyword search or a reranker. Treat answers as
  research assistance and check the cited passages, especially for exhaustive
  lists.
- The FAISS index is held in API memory and the Compose setup is intended for a
  single API instance. Multi-instance deployment needs shared index management.
- Authentication, database migrations, and production deployment hardening are
  not implemented. The Compose configuration is for local development; do not
  expose these services publicly as-is.

## Project layout

```text
backend/
  app/api/routes/     FastAPI document, search, and research endpoints
  app/core/           Runtime configuration
  app/db/             Database engine, sessions, and startup
  app/mcp/            MCP server and tools
  app/models/         SQLAlchemy models
  app/services/       Chunking, embeddings, retrieval, and LangGraph workflow
  tests/              Backend unit tests
frontend/
  src/app/            Next.js document library and research chat
docker-compose.yml    Local services and volumes
```

## Roadmap

- Improve retrieval for exhaustive questions with hybrid search and reranking.
- Add OCR support for scanned PDFs.
- Add database migrations, authentication, and observability.
- Design shared index management before scaling beyond one API instance.
