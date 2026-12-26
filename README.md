# Enterprise RAG

Upload a PDF, DOCX, TXT, or Markdown file, ask a question, and expand the citations to see the passages behind the answer. The workspace also includes approval review, feedback, and document and guardrail metrics.

[Quick start](#quick-start) · [Try a cited answer](#try-a-cited-answer) · [Architecture](#architecture) · [Troubleshooting](#troubleshooting) · [Before deployment](#before-deployment)

> [!NOTE]
> Run this demo locally with non-sensitive documents. Every request uses the same demo administrator identity.

## Quick start

### 1. Install dependencies

Use PowerShell from the repository root with Python 3.13.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Set up the services

| Service | What you need |
| --- | --- |
| PostgreSQL | A connection URL reachable from your machine. For Render, use the external URL. |
| Amazon S3 | A bucket and credentials with read and write access to the `tenants/` prefix. Configure CORS for browser uploads. |
| Pinecone | A **document index** with integrated embedding on `chunk_text`, plus an API key from the same project. |
| Groq | An API key with access to the chat model. |

<details>
<summary>Pinecone schema for integrated embeddings</summary>

Create the document index in Pinecone before the first upload. Use `llama-text-embed-v2`, 1024 dimensions, and the cosine metric. Copy the ready index’s name and host for `.env`.

```json
{
  "fields": {
    "chunk_text": {
      "type": "string",
      "embed": {
        "model": "llama-text-embed-v2",
        "dimension": 1024,
        "metric": "cosine",
        "write_parameters": {"input_type": "passage", "truncate": "END"},
        "read_parameters": {"input_type": "query", "truncate": "END"}
      },
      "store_text": false
    }
  }
}
```

Pinecone embeds `chunk_text` during upsert and search. The worker also sends a `text` metadata field so chat can read and cite the passage. [Pinecone document chunks](https://docs.pinecone.io/guides/data/manage-document-chunks) · [Ingestion worker](worker/ingest.py)

</details>

<details>
<summary>S3 CORS for uploads from the browser</summary>

This policy allows the presigned `PUT` from the local app. Add `http://localhost:8000` to `AllowedOrigins` if you open the app at that address.

```json
[
  {
    "AllowedOrigins": ["http://127.0.0.1:8000"],
    "AllowedMethods": ["PUT"],
    "AllowedHeaders": ["Content-Type"],
    "MaxAgeSeconds": 300
  }
]
```

</details>

Create a `.env` file in the repository root and fill in these placeholders. Keep the file out of version control.

```dotenv
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=<aws-access-key-id>
AWS_SECRET_ACCESS_KEY=<aws-secret-access-key>
S3_BUCKET=<bucket-name>
DATABASE_URL=postgresql://<user>:<password>@<host>:5432/<database>?sslmode=require

PINECONE_API_KEY=<pinecone-api-key>
PINECONE_INDEX_NAME=<document-index-name>
PINECONE_INDEX_HOST=<document-index-host>
EMBED_DIM=1024

GROQ_API_KEY=<groq-api-key>
GROQ_CHAT_MODEL=openai/gpt-oss-20b
RIUS_DISABLED=true
```

### 3. Initialize the database and start the app

```powershell
.\.venv\Scripts\python.exe -m scripts.init_db
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

| Open | Use it to |
| --- | --- |
| [Workspace](http://127.0.0.1:8000/) | Upload documents, ask questions, and review approvals. |
| [Interactive API docs](http://127.0.0.1:8000/api/docs) | Try requests and inspect their inputs and responses. |
| [Liveness](http://127.0.0.1:8000/health/live) | Check whether the API is responding. |
| [Readiness](http://127.0.0.1:8000/health/ready) | Check whether the app can query PostgreSQL. |

## Try a cited answer

1. Create `demo-notes.txt` containing `The operations review starts every Friday at 10 a.m.`
2. Open **Documents**, upload the file, and wait for it to show `ready`.
3. Open **Knowledge chat**, start a **New conversation**, and ask **When does the operations review start?**
4. Expand the citation under the answer to inspect the source excerpt.

<details>
<summary>Run the upload and chat through the API from PowerShell</summary>

Run this in another PowerShell window while the app is running. The example uploads a temporary text file.

```powershell
$base = 'http://127.0.0.1:8000'
$upload = Invoke-RestMethod -Method Post -Uri "$base/api/documents/uploads" `
    -ContentType 'application/json' `
    -Body (@{ filename = 'demo-notes.txt' } | ConvertTo-Json)

$demoFile = [System.IO.Path]::GetTempFileName()
try {
    Set-Content -LiteralPath $demoFile -Value 'The operations review starts every Friday at 10 a.m.' -Encoding ascii
    Invoke-WebRequest -UseBasicParsing -Method Put -Uri $upload.upload_url `
        -ContentType $upload.headers.'Content-Type' -InFile $demoFile -ErrorAction Stop | Out-Null
} finally {
    Remove-Item -LiteralPath $demoFile
}

Invoke-RestMethod -Method Post -Uri "$base/api/documents/complete" `
    -ContentType 'application/json' `
    -Body (@{ document_id = $upload.document_id } | ConvertTo-Json)

$reply = Invoke-RestMethod -Method Post -Uri "$base/api/chat" `
    -ContentType 'application/json' `
    -Body (@{ question = 'When does the operations review start?' } | ConvertTo-Json)
$reply | ConvertTo-Json -Depth 6
```

Completion returns `status: ready`. If you ask immediately and no sources appear, wait briefly and try again while Pinecone makes the new chunks searchable. [Pinecone document chunks](https://docs.pinecone.io/guides/data/manage-document-chunks)

</details>

## Architecture

```mermaid
flowchart LR
    Browser["Browser"] -->|"Upload request or question"| API["FastAPI"]
    Browser -->|"Presigned PUT"| S3["Amazon S3"]
    API -->|"Document status, chat, approvals"| DB["PostgreSQL"]
    API -->|"Complete upload"| Worker["Ingestion worker"]
    Worker -->|"Read original file"| S3
    Worker -->|"Upsert text chunks"| Index["Pinecone Documents API"]
    API -->|"Run chat workflow"| Graph["LangGraph"]
    Graph -->|"Search with workspace and access filters"| Index
    Graph -->|"Generate from retrieved passages"| Groq["Groq"]
```

- **Upload.** The API registers the document as `pending` and returns a presigned S3 URL. After the browser uploads the file, `POST /api/documents/complete` runs ingestion synchronously. The worker tracks `processing`, then `ready` or `failed`. [Upload and completion routes](app/main.py) · [Ingestion worker](worker/ingest.py)
- **Retrieve and answer.** The graph passes the question as text to Pinecone. It searches within the tenant namespace and filters by document owner or allowed groups. Groq receives the retrieved passages, and the app returns the answer, document titles, page numbers, and excerpts. [Retrieval and citations](app/graph.py) · [Pinecone client](app/vector.py)
- **Review.** With `HITL_ENABLED=true`, requests such as deleting or exporting can create approval records. Approve and Reject save the decision and return `executed: false`. [Approval routes](app/main.py)

<details>
<summary>Enable GlassFlow Rius traces</summary>

Add these settings to `.env`, restart Uvicorn, and send a chat request. In the Rius workspace for your key, open **Traces** and filter by `enterprise-rag`.

```dotenv
RIUS_DISABLED=false
RIUS_APIKEY=<rius-api-key>
RIUS_SERVICE_NAME=enterprise-rag
```

The SDK exports instrumented spans for steps such as `process_s3_key`, `upsert`, `retrieve`, and `generate`. The app disables input and output content capture. Uvicorn access lines stay in the server terminal. [Tracing setup](app/observability.py)

</details>

## Troubleshooting

<details>
<summary>The browser cannot upload the file to S3</summary>

Check the bucket CORS rule against the exact browser origin. The presigned request expects `Content-Type: application/octet-stream` and expires after five minutes. Uploads use PDF, DOCX, TXT, or Markdown, and the browser caps file size at 10 MiB.

</details>

<details>
<summary>Completion returns 502 or the document shows failed</summary>

Look for `Ingestion failed for key` in the Uvicorn terminal, then read the last line of its traceback. Check S3 read access, whether the file contains extractable text, and whether the Pinecone project and `chunk_text` schema match your configuration. Once the cause is fixed, retry `POST /api/documents/complete` with the existing `document_id` if the file is already in S3.

</details>

<details>
<summary>Chat cannot find evidence that is in the document</summary>

Check that the document is `ready` and try a complete, specific question in a new conversation. The graph drops results below `MIN_RELEVANCE` (default `0.25`). If a citation has no excerpt, check whether those chunks were indexed before the worker started saving the `text` metadata field. [Retrieval threshold](app/graph.py)

</details>

<details>
<summary>A delete request was approved but the chunks are still searchable</summary>

The approval route records a decision. Removing a source file and removing its indexed chunks are separate operations. The demo does not execute either operation from the Approvals tab. [Approval handler](app/main.py)

</details>

## Before deployment

Replace the shared demo identity with authentication and resolve tenant membership, ownership, and groups for each request. Add authorization checks for upload completion, admin metrics, and conversation access before exposing the app to real users. [Demo identity](app/demo_context.py) · [API routes](app/main.py) · [Conversation storage](app/memory.py)

Plan how to handle long-running ingestion, failed jobs, and document deletion across S3, PostgreSQL, and Pinecone. The current upload completion request runs ingestion inline, and the approval flow only saves review decisions. [Schema](infra/schema.sql) · [Worker](worker/ingest.py)
