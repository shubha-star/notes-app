# Notes app

Full-stack notes app: plain HTML/JS frontend, FastAPI backend, SQLite storage.

```
notes-app/
├── backend/    FastAPI REST API + SQLite (notes.db is created on first run)
└── frontend/   Single-page HTML/JS UI
```

## Run the backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

Quick test with curl:

```bash
curl -X POST localhost:8000/notes -H 'Content-Type: application/json' -d '{"title":"Hi","content":"First note"}'
curl localhost:8000/notes
curl -X PUT localhost:8000/notes/1 -H 'Content-Type: application/json' -d '{"title":"Hi","content":"Edited"}'
curl -X DELETE localhost:8000/notes/1
```

## Run the frontend

The backend only allows CORS from port 5500, so serve the folder on that port:

```bash
cd frontend
python3 -m http.server 5500
```

Open http://localhost:5500.
