# Atlas Enterprise RAG

Atlas is a single-workspace demo for asking questions about a document library. It uses retrieval-augmented generation (RAG) to find relevant passages and return answers with source excerpts. The browser UI includes chat, a document library, approval review, and workspace metrics.

**Run this demo locally with non-sensitive documents.** Every request to a route that uses `Depends(principal)` receives the same demo identity with administrator access. See [what needs to change before deployment](#before-deployment).

## Quick start

Run these commands from the repository root in PowerShell. The setup below uses Python 3.13. You’ll also need a PostgreSQL database, an Amazon S3 bucket, a Pinecone account, and a Groq API key.

### 1. Install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Configure the services

Create a `.env` file in the repository root and replace the placeholders below. Keep the file out of version control.

```dotenv
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=<aws-access-key-id>
AWS_SECRET_ACCESS_KEY=<aws-secret-access-key>
S3_BUCKET=<s3-bucket-name>
DATABASE_URL=postgresql://<user>:<password>@<host>:5432/<database>?sslmode=require

PINECONE_API_KEY=<pinecone-api-key>
PINECONE_INDEX_NAME=<pinecone-index-name>
PINECONE_INDEX_HOST=<pinecone-index-host>
PINECONE_EMBED_MODEL=llama-text-embed-v2
EMBED_DIM=1024

GROQ_API_KEY=<groq-api-key>
GROQ_CHAT_MODEL=openai/gpt-oss-20b
RIUS_DISABLED=true
```

- Use a PostgreSQL URL reachable from your machine. For a local app connecting to Render PostgreSQL, use the external connection URL.
- Give the app’s AWS credentials read and write access to the bucket’s `tenants/` prefix. Browser uploads also need bucket CORS configured for the app’s origin, the `PUT` method, and the `Content-Type` request header.
- Use a Pinecone index with the cosine metric and a dimension that matches `EMBED_DIM`. Settings require `PINECONE_INDEX_HOST`, and the Pinecone client opens the index by `PINECONE_INDEX_NAME`. [Settings](app/config.py) · [Index setup](app/vector.py)

### 3. Initialize PostgreSQL and start the app

Point `DATABASE_URL` at the database you want to initialize before running the first command.

```powershell
.\.venv\Scripts\python.exe -m scripts.init_db
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

| URL | What it shows |
| --- | --- |
| [127.0.0.1:8000](http://127.0.0.1:8000/) | Atlas workspace |
| [/api/docs](http://127.0.0.1:8000/api/docs) | Interactive API documentation |
| [/health/live](http://127.0.0.1:8000/health/live) | The app is responding |
| [/health/ready](http://127.0.0.1:8000/health/ready) | The app can run a simple PostgreSQL query |

If Uvicorn reports `Attribute "main" not found`, check that the launch target is `app.main:app`. The part after the colon names the FastAPI instance inside `app/main.py`.

## Try an answer with a source

The browser sends the file to S3 and then calls `POST /api/documents/complete`. That completion route is missing from the API, so use the worker directly after uploading for this demo. Run the following in another PowerShell window from the repository root while the server is running. This creates a sample document and indexes it in the configured services.

```powershell
Set-Content -Path .\demo-notes.txt -Value 'The Atlas demo runs every Friday at 10 a.m.' -Encoding ascii

$upload = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/documents/uploads' `
    -ContentType 'application/json' -Body (@{ filename = 'demo-notes.txt' } | ConvertTo-Json)

Invoke-WebRequest -UseBasicParsing -Method Put -Uri $upload.upload_url `
    -ContentType $upload.headers.'Content-Type' -InFile .\demo-notes.txt

$key = "tenants/demo-workspace/incoming/$($upload.document_id)/v1.txt"
.\.venv\Scripts\python.exe -c "import sys; from worker.ingest import process_s3_key; process_s3_key(sys.argv[1])" $key
```

Refresh the **Documents** tab and check that `demo-notes.txt` is `ready`. In **Knowledge chat**, ask **When does the Atlas demo run?** The answer should cite the sample document once its vectors are available to search.

## How it works

1. **Ingestion.** FastAPI creates a pending document in PostgreSQL and returns a presigned S3 upload URL. The worker reads the uploaded file, extracts and chunks its text, embeds the chunks with Pinecone, and stores the vectors in a workspace-specific namespace. It supports PDF, DOCX, TXT, and Markdown. PDFs need extractable text. [API](app/main.py) · [Ingestion worker](worker/ingest.py)
2. **Retrieval and answers.** LangGraph uses the question and recent conversation context to retrieve relevant passages. Retrieval is scoped to the workspace and filtered by document ownership or group access. Groq generates an answer from the retrieved passages. If no passage meets the relevance threshold, the API returns `no_evidence`. [RAG pipeline](app/graph.py) · [Vector search](app/vector.py)
3. **Conversation and review.** PostgreSQL stores messages, feedback, approval requests, and audit events. With approvals enabled, certain chat requests create a pending review. Approving or rejecting records the decision only. [API](app/main.py) · [Database schema](infra/schema.sql)

## Demo identity

Routes declare `p: Principal = Depends(principal)`. FastAPI calls [`principal()`](app/demo_context.py) and passes its result to the route as `p`. The current function returns these values for every caller.

| Field | Demo value | Where the database uses it |
| --- | --- | --- |
| `subject` | `demo-operator` | `documents.owner_sub` identifies a document owner. |
| `tenant` | `demo-workspace` | `documents.tenant_id` and other tenant columns scope records to a workspace. |
| `groups` | `("workspace",)` | `documents.allowed_groups` lists the groups with access to each document. |
| `admin` | `True` | The approvals and guardrail metrics routes check this field in Python. |

The schema has document access rules. A user’s workspace memberships, group memberships, and admin role would need a separate source, such as a new `workspace_memberships` table. [Database schema](infra/schema.sql)

## Before deployment

- **Replace the demo identity.** Keep `Depends(principal)` on the routes and wire it to a function that verifies the caller’s login and resolves their workspace membership and permissions. [Demo identity](app/demo_context.py) · [Route dependencies](app/main.py)
- **Enforce permissions for real users.** Require admin access for `/api/admin/metrics`, check conversation ownership before reading or appending messages, and assign upload sharing groups from workspace policy. [API](app/main.py) · [Conversation storage](app/memory.py)
- **Connect upload to ingestion.** Wire the browser’s completion request to a backend that checks access to the uploaded document and triggers the worker. [Browser upload](app/static/js/app.js) · [Ingestion worker](worker/ingest.py)
