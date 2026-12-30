English | [中文](./README_ZH.md)

# WenWen

[![CI](https://github.com/mahaoboy/wenwen-pdf/actions/workflows/ci.yml/badge.svg)](https://github.com/mahaoboy/wenwen-pdf/actions/workflows/ci.yml)
[![Latest Release](https://img.shields.io/github/v/release/mahaoboy/wenwen-pdf)](https://github.com/mahaoboy/wenwen-pdf/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Local-first PDF Q&A with cited answers.** Hybrid retrieval fuses BGE embeddings, BM25, and Reciprocal Rank Fusion (RRF).

WenWen (文问) is a full-stack document question-answering app. Upload a PDF, ask questions in a chat UI, and get answers grounded in retrieved passages. Each answer can include page numbers and source snippets so you can check the original text.

The product is optimized for Chinese documents: the default embedding model is `BAAI/bge-small-zh-v1.5`, keyword search uses jieba, and the generation prompt asks for Simplified Chinese answers. The main UI is Chinese. A second mode, **Contractor Compliance**, uses an English UI for tracking subcontractor insurance certificates.

## Features

- **PDF parsing.** PyMuPDF extracts text and layout; PDFPlumber is the fallback. If every page has no text blocks, extraction uses PaddleOCR. If PaddleOCR is not installed, that path raises an error.
- **Clause-aware chunking.** Chunks follow paragraph and clause boundaries (for example `第X条` and numbered headings), keep page numbers and bounding boxes, and overlap only when a chunk is split by length.
- **Hybrid retrieval.** Dense search over a per-document NumPy matrix plus in-process BM25 (jieba tokenization and smoothed IDF), fused with RRF (`k = 60`). Default return size is top 5 chunks. If the vector index fails, retrieval falls back to BM25.
- **Cited answers.** The model is instructed to answer only from retrieved passages and to mark sources as `[来源:{chunk_id}]`. Citations that do not match a retrieved chunk are dropped. The chat UI shows page numbers and expandable snippets.
- **Streaming and multi-turn chat.** Answers can stream over Server-Sent Events. The backend keeps conversation history per `session_id` and sends the last 3 turns as context.
- **Extractive fallback.** If neither a user DeepSeek key nor `DEEPSEEK_API_KEY` is set, the API returns a quoted passage from the top retrieved chunk instead of calling an LLM.
- **Bring your own key.** Signed-in users can save a DeepSeek API key on the settings page. A user key takes priority over the server key.
- **Privacy-oriented delete.** Deleting a document removes the uploaded file, chunks, chat messages, vector index, BM25 cache, and answer cache for that document.
- **Accounts and quotas.** Email/password auth with image captcha, email verification, JWT sessions, and free-tier limits of 3 documents and 20 questions (`FREE_DOC_LIMIT`, `FREE_QUESTION_LIMIT`).

## Architecture

```
Upload PDF
    → parse (PyMuPDF → PDFPlumber → PaddleOCR for image-only files)
    → chunk by clause / paragraph, keep page + bbox
    → embed locally with BGE (sentence-transformers)
    → retrieve: NumPy cosine search + BM25, fuse with RRF
    → generate with DeepSeek, or extract a quoted passage if no API key
    → validate citations against the retrieved chunks
    → return answer + page/snippet citations
```

Parsing runs in a background task after upload. Document status moves through `pending` → `parsing` → `ready` (or `error`). On process restart, documents stuck in `pending` or `parsing` are marked failed so the user can re-upload or reparse.

Vector indexes are stored as `backend/vectors/doc_{id}.npy` plus a JSON sidecar. SQLite holds users, documents, chunks, and messages. No separate vector database is required for the default setup.

## Tech stack

| Layer | Choice | Notes |
| --- | --- | --- |
| API | FastAPI, Uvicorn | REST under `/api` |
| Persistence | SQLAlchemy 2.x, SQLite | Default `DATABASE_URL=sqlite:///./wenwen.db` |
| PDF | PyMuPDF, PDFPlumber | Text-layer extraction |
| OCR | PaddleOCR, PaddlePaddle | Used when a PDF has no text layer; listed in `backend/requirements.txt` |
| Embeddings | sentence-transformers, BGE | Default `EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5`, `EMBEDDING_DIM=512` |
| Vector store | NumPy | Per-document matrix on disk |
| Keyword search | Custom BM25 + jieba | Smoothed IDF so small corpora do not collapse to zero |
| Fusion | Reciprocal Rank Fusion | `RRF_K = 60` in `backend/app/services/retrieval/hybrid.py` |
| LLM | DeepSeek (OpenAI-compatible client) | Default model `deepseek-chat` |
| Auth | JWT (HS256), bcrypt | Access tokens last 7 days |
| Frontend | Next.js 15 (App Router), React 19, Tailwind CSS 4 | Dev server on port 3000 |

`QWEN_*` variables exist in `.env.example` and `backend/app/core/config.py`, but the generation client currently calls DeepSeek only.

## Quick start

Requirements: Python 3.11+ (CI uses 3.12), Node.js 18+ (CI uses 22).

Clone the repo:

```bash
git clone https://github.com/mahaoboy/wenwen-pdf.git
cd wenwen-pdf
```

### Backend

Run these commands from the repository root. The API process must start with `backend/` as the working directory so it can load `backend/.env`.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
cp ../.env.example .env
```

Edit `backend/.env`:

- Set `SECRET_KEY` to a long random string before any shared deployment.
- Set `DEEPSEEK_API_KEY` if you want generated answers. Leave it empty to use extractive answers.
- Registration requires email verification. Configure SMTP (`SMTP_HOST`, `SMTP_USER`, `SMTP_PASS`) or Gmail API (`EMAIL_TRANSPORT=gmail_api`, `GMAIL_CLIENT_SECRET_PATH`, `GMAIL_TOKEN_PATH`). Those keys are read by `backend/app/core/config.py`; they are not all listed in `.env.example`.
- For local development without a mail provider, set `DEV_CODE_ECHO=true`. When mail is not sent, `POST /api/auth/register` then includes `dev_code`. The login page does not display that field; read it from the API response. Keep `DEV_CODE_ECHO=false` in production.

Start the API:

```bash
uvicorn app.main:app --reload --port 8000
```

Health check: [http://localhost:8000/api/health](http://localhost:8000/api/health)

The first embedding call downloads the BGE model. The backend sets `HF_ENDPOINT` to `https://hf-mirror.com` when that variable is unset.

### Frontend

In a second terminal:

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). `frontend/.env.example` sets `NEXT_PUBLIC_API_BASE=http://localhost:8000`. The backend allows CORS from `http://localhost:3000` by default (`ALLOWED_ORIGINS_RAW`).

### Tests

```bash
cd backend
source .venv/bin/activate
pytest tests/ -v
```

CI runs backend pytest on Python 3.12 (without PaddleOCR, PaddlePaddle, or sentence-transformers) and a frontend typecheck plus `npm run build` on Node.js 22. See [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## Configuration

Copy `.env.example` to `backend/.env`. Settings are loaded from environment variables and that file (`backend/app/core/config.py`).

| Variable | Default | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | `change-me-in-prod` | JWT signing key |
| `DATABASE_URL` | `sqlite:///./wenwen.db` | SQLAlchemy URL; path is relative to the backend working directory |
| `DEEPSEEK_API_KEY` | empty | Server-side LLM key; empty enables extractive answers unless the user saved a key |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | OpenAI-compatible API base URL |
| `DEEPSEEK_MODEL` | `deepseek-chat` | Chat model name |
| `EMBEDDING_MODEL` | `BAAI/bge-small-zh-v1.5` | Local sentence-transformers model |
| `EMBEDDING_DIM` | `512` | Expected embedding size for the default model |
| `ALLOWED_ORIGINS_RAW` | `http://localhost:3000` | Comma-separated CORS origins |
| `MAX_UPLOAD_MB` | `20` | Per-file PDF upload limit |
| `FREE_DOC_LIMIT` | `3` | Free-tier document cap |
| `FREE_QUESTION_LIMIT` | `20` | Free-tier question cap |
| `CAPTCHA_ECHO` | `false` | If `true`, captcha responses include the answer (tests only) |
| `DEV_CODE_ECHO` | `false` | If `true` and mail was not sent, register/resend may return the email code |
| `PASSWORD_RESET_DEV_ECHO` | `false` | If `true` and mail was not sent, forgot-password may return the reset URL |
| `APP_BASE_URL` | `http://localhost:3000` | Public site URL used in password-reset emails |
| `EMAIL_TRANSPORT` | `smtp` | `smtp` or `gmail_api` |
| `COMPLIANCE_SCHEDULER_ENABLED` | `true` | In-process reminder loop for Contractor Compliance |
| `COMPLIANCE_SCHEDULER_INTERVAL_MINUTES` | `360` | Reminder scan interval |
| `ADMIN_KEY` | empty | Enables `GET /api/admin/stats` when set; send it as `X-Admin-Key` |

Frontend: `NEXT_PUBLIC_API_BASE` in `frontend/.env.local`. For same-origin deploys behind nginx, the frontend can use an empty base and call `/api` on the current host.

## API overview

Authenticated routes expect `Authorization: Bearer <token>`.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Liveness check |
| `GET` | `/api/auth/captcha` | Image captcha |
| `POST` | `/api/auth/register` | Create an unverified account |
| `POST` | `/api/auth/verify-email` | Confirm the email code and return a JWT |
| `POST` | `/api/auth/login` | Login (verified accounts only) |
| `POST` | `/api/auth/forgot-password` | Send a password-reset email |
| `POST` | `/api/auth/reset-password` | Set a new password with a reset token |
| `GET` | `/api/documents` | List the current user's documents |
| `POST` | `/api/documents/upload` | Upload a PDF (`POST /api/documents` is the same handler) |
| `DELETE` | `/api/documents/{id}` | Delete a document and its indexes |
| `POST` | `/api/documents/{id}/reparse` | Re-run parsing for a document |
| `POST` | `/api/chat/ask` | Ask a question about one document |
| `GET` | `/api/chat/history` | Chat history (`document_id`, optional `session_id`) |
| `POST` | `/api/chat/documents/{doc_id}/stream` | Streaming chat (SSE) |
| `GET` | `/api/billing/quota` | Current plan and usage |
| `GET` / `PUT` | `/api/settings/llm` | Read or save the user's DeepSeek key |
| `POST` | `/api/settings/llm/verify` | Check that a DeepSeek key can list models |

Contractor Compliance routes live under `/api/compliance/` (subcontractors, certificates, dashboard, reminder run). Payment checkout (`POST /api/billing/orders`) returns `not_implemented`.

## Project layout

```
wenwen-pdf/
├── README.md                 # English
├── README_ZH.md              # Chinese
├── .env.example
├── CONTRIBUTING.md
├── CHANGELOG.md
├── LICENSE
├── .github/workflows/ci.yml
├── docs/                     # Chinese blog and promo notes
├── deploy/                   # nginx, systemd, and deploy.sh
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── core/             # settings, JWT, password hashing
│   │   ├── db/               # SQLAlchemy models and session
│   │   ├── schemas/
│   │   ├── api/routes/       # auth, documents, chat, billing, settings, compliance, metrics
│   │   └── services/
│   │       ├── parsing/      # extract, chunk, OCR
│   │       ├── retrieval/    # embeddings, NumPy store, BM25, hybrid RRF
│   │       ├── generation/   # DeepSeek client, prompts, citations, summaries
│   │       └── compliance/   # COI extraction, status, reminder mail
│   └── tests/
└── frontend/
    ├── app/                  # /, /login, /docs, /docs/[id], /settings, /reset, /admin
    ├── components/
    └── lib/
```

## Contractor Compliance

After login, the documents page can switch to **Contractor Compliance**. That mode is a vertical workflow on the same PDF stack:

1. Add a subcontractor (name, email, trade).
2. Upload a certificate of insurance PDF. The backend extracts insurer, policy number, coverage amount, effective date, and expiry date. With a DeepSeek key it tries structured LLM extraction and falls back to regular expressions.
3. Review and confirm the expiry date. Unconfirmed certificates are not treated as valid and do not trigger reminders.
4. Confirmed certificates can send reminder email 30, 14, and 7 days before expiry, and again after expiry. Each threshold is sent once per expiry date. The subcontractor is emailed and the account owner is copied.

Reminders run in a background thread when `COMPLIANCE_SCHEDULER_ENABLED` is true, or from cron via `python scripts/run_reminders.py` in `backend/`. The UI can also trigger a scan. This feature tracks dates and sends mail. It does not verify that a policy is authentic, and it is not legal or insurance advice.

## Deployment

A single-server Ubuntu layout is in [`deploy/`](deploy/README.md): nginx on port 80, backend and frontend bound to localhost, systemd units, and `deploy/deploy.sh`. Read that guide before exposing the app. Production needs a real `SECRET_KEY`, mail delivery, HTTPS, and `DEV_CODE_ECHO=false`.

## Limitations

- Generative answers call the DeepSeek API and send retrieved passages to that service. Embeddings, indexes, and files stay on the machine running the backend.
- The default embedding model and prompts target Chinese. Other languages are not the design center.
- Chat is scoped to one document at a time. Multi-document Q&A is not implemented.
- Retrieval returns a small top-k (5 by default), so questions that need many distant sections of a long PDF can miss context.
- NumPy indexes and SQLite fit a personal or small deployment. Larger corpora would need a different vector store and database; those migrations are not in this repo.
- Scanned PDFs need PaddleOCR. If import fails, image-only extraction raises an error.
- WeChat Pay and Alipay fields exist in config, but order creation is still a stub.
- User DeepSeek keys are stored in SQLite as plaintext in the current schema.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for issue reports, local setup, and pull request expectations. That guide is in Chinese.

## License

[MIT](LICENSE)
