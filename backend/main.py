import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# --- Database selection -------------------------------------------------------
# If DB_HOST is set (Cloud Run + Cloud SQL, or CI), use PostgreSQL.
# Otherwise fall back to a local SQLite file, so `uvicorn main:app` still works on a laptop.
USE_PG = bool(os.environ.get("DB_HOST"))
DB_PATH = Path(os.environ.get("DB_DIR", Path(__file__).parent)) / "notes.db"

if USE_PG:
    import psycopg
    from psycopg.rows import dict_row

# SQL differences between the two databases
PH = "%s" if USE_PG else "?"          # parameter placeholder
LIKE = "ILIKE" if USE_PG else "LIKE"  # case-insensitive match (SQLite LIKE already is)

# Extra allowed frontend origins, comma-separated (set on Cloud Run after the frontend is deployed)
EXTRA_ORIGINS = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]

app = FastAPI(title="Notes API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5500", "http://127.0.0.1:5500", *EXTRA_ORIGINS],
    allow_methods=["*"],
    allow_headers=["*"],
)


@contextmanager
def db():
    """Open a connection, commit on success, roll back on error, always close."""
    if USE_PG:
        conn = psycopg.connect(
            host=os.environ["DB_HOST"],  # a hostname, or /cloudsql/<connection-name> on Cloud Run
            dbname=os.environ.get("DB_NAME", "notes"),
            user=os.environ.get("DB_USER", "notes_app"),
            password=os.environ.get("DB_PASSWORD", ""),
            row_factory=dict_row,
        )
    else:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def to_dict(row):
    """Row -> plain dict, with updated_at always as 'YYYY-MM-DD HH:MM:SS' (UTC)."""
    d = dict(row)
    if isinstance(d.get("updated_at"), datetime):
        d["updated_at"] = d["updated_at"].astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    return d


SCHEMA_PG = """CREATE TABLE IF NOT EXISTS notes (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
)"""

SCHEMA_SQLITE = """CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)"""

with db() as conn:
    conn.execute(SCHEMA_PG if USE_PG else SCHEMA_SQLITE)


class NoteIn(BaseModel):
    title: str = Field(min_length=2, max_length=5)
    content: str = Field(default="", max_length=20000)


@app.get("/notes")
def list_notes(q: str = ""):
    """List notes, optionally filtered by a search term in title or content."""
    like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    with db() as conn:
        rows = conn.execute(
            f"SELECT * FROM notes WHERE title {LIKE} {PH} ESCAPE '\\' OR content {LIKE} {PH} ESCAPE '\\' "
            "ORDER BY updated_at DESC, id DESC",
            (like, like),
        ).fetchall()
    return [to_dict(r) for r in rows]


@app.get("/notes/{note_id}")
def get_note(note_id: int):
    with db() as conn:
        row = conn.execute(f"SELECT * FROM notes WHERE id = {PH}", (note_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Note not found")
    return to_dict(row)


@app.post("/notes", status_code=201)
def create_note(note: NoteIn):
    with db() as conn:
        row = conn.execute(
            f"INSERT INTO notes (title, content) VALUES ({PH}, {PH}) RETURNING *",
            (note.title, note.content),
        ).fetchone()
    return to_dict(row)


@app.put("/notes/{note_id}")
def update_note(note_id: int, note: NoteIn):
    with db() as conn:
        row = conn.execute(
            f"UPDATE notes SET title = {PH}, content = {PH}, updated_at = CURRENT_TIMESTAMP "
            f"WHERE id = {PH} RETURNING *",
            (note.title, note.content, note_id),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Note not found")
    return to_dict(row)


@app.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int):
    with db() as conn:
        cur = conn.execute(f"DELETE FROM notes WHERE id = {PH}", (note_id,))
        deleted = cur.rowcount
    if deleted == 0:
        raise HTTPException(404, "Note not found")
