import pytest
from fastapi.testclient import TestClient

from app.config import ALLOWED_COLORS
from app.main import app

client = TestClient(app)


@pytest.mark.parametrize("chosen_color", ALLOWED_COLORS)
def test_submit_accepts_allowed_colors(chosen_color: str) -> None:
    response = client.post("/submit", json={"chosen_color": chosen_color})

    assert response.status_code == 200
    body = response.json()
    assert body["total_votes"] == 0
    assert set(body["statistics"]) == set(ALLOWED_COLORS)
    assert all(value == 0 for value in body["statistics"].values())


def test_health_returns_true() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"healthy": True}


def test_submit_rejects_unknown_color() -> None:
    response = client.post("/submit", json={"chosen_color": "Blue"})

    assert response.status_code == 422


def test_submit_rejects_missing_chosen_color() -> None:
    response = client.post("/submit", json={})

    assert response.status_code == 422


def test_submit_rejects_empty_chosen_color() -> None:
    response = client.post("/submit", json={"chosen_color": ""})

    assert response.status_code == 422
