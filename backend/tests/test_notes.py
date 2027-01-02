import pytest
from fastapi.testclient import TestClient

from main import app, db

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    with db() as conn:
        conn.execute("DELETE FROM notes")


def make(title, content=""):
    res = client.post("/notes", json={"title": title, "content": content})
    assert res.status_code == 201
    return res.json()


def test_create_and_get_note():
    note = make("Milk", "buy oat drink")
    res = client.get(f"/notes/{note['id']}")
    assert res.status_code == 200
    assert res.json()["title"] == "Milk"


def test_list_notes():
    make("One")
    make("Two")
    res = client.get("/notes")
    assert res.status_code == 200
    assert len(res.json()) == 2


def test_update_note():
    note = make("Old", "x")
    res = client.put(f"/notes/{note['id']}", json={"title": "New", "content": "y"})
    assert res.status_code == 200
    assert res.json()["title"] == "New"
    assert res.json()["content"] == "y"


def test_delete_note():
    note = make("Bye")
    assert client.delete(f"/notes/{note['id']}").status_code == 204
    assert client.get(f"/notes/{note['id']}").status_code == 404


def test_missing_note_returns_404():
    assert client.get("/notes/9999").status_code == 404
    assert client.put("/notes/9999", json={"title": "No"}).status_code == 404
    assert client.delete("/notes/9999").status_code == 404


def test_empty_title_rejected():
    res = client.post("/notes", json={"title": "", "content": "x"})
    assert res.status_code == 422


def test_search_returns_only_matching_note():
    make("Milk", "buy oat drink")
    make("Work", "ship it")
    res = client.get("/notes", params={"q": "oat"})
    assert res.status_code == 200
    assert [n["title"] for n in res.json()] == ["Milk"]


def test_search_matches_title_and_no_match_is_empty():
    make("Milk", "x")
    assert len(client.get("/notes", params={"q": "ilk"}).json()) == 1
    assert client.get("/notes", params={"q": "zzz"}).json() == []


def test_search_treats_percent_literally():
    make("Sale", "50% off")
    make("Plain", "nothing")
    res = client.get("/notes", params={"q": "%"})
    assert [n["title"] for n in res.json()] == ["Sale"]


def test_busy_database_returns_503_with_retry_after(monkeypatch):
    """If no database connection frees up in time, the API must say 'busy', not crash."""
    import main
    from psycopg_pool import PoolTimeout

    def busy():
        raise PoolTimeout("no connection available")

    monkeypatch.setattr(main, "db", busy)
    res = client.get("/notes")
    assert res.status_code == 503
    assert res.headers["retry-after"] == "2"
    assert res.json()["detail"] == "Server busy, please try again"


@pytest.mark.skipif(not __import__("main").USE_PG, reason="the pool only exists with PostgreSQL")
def test_requests_queue_for_connections_instead_of_failing():
    """With a small pool, many simultaneous requests must all succeed by waiting their turn."""
    from concurrent.futures import ThreadPoolExecutor

    make("Queue", "x")

    def call(_):
        with TestClient(app) as c:
            return c.get("/notes").status_code

    with ThreadPoolExecutor(max_workers=30) as ex:
        codes = list(ex.map(call, range(60)))
    assert codes.count(200) == 60
