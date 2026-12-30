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
