import pytest
from fastapi.testclient import TestClient

from app.business.peers import PeerUnavailableError
from app.config import ALLOWED_COLORS
from app.main import app

client = TestClient(app)


@pytest.mark.parametrize("chosen_color", ALLOWED_COLORS)
def test_submit_accepts_allowed_colors(chosen_color: str) -> None:
    response = client.post("/submit", json={"chosen_color": chosen_color})

    assert response.status_code == 200
    body = response.json()
    assert body["total_votes"] == 1
    assert set(body["statistics"]) == set(ALLOWED_COLORS)
    assert body["statistics"][chosen_color] == 100
    assert sum(body["statistics"].values()) == 100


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


def test_submit_updates_local_percentages() -> None:
    first = client.post("/submit", json={"chosen_color": "Red"})
    second = client.post("/submit", json={"chosen_color": "Green"})

    assert first.status_code == 200
    assert second.status_code == 200
    body = second.json()
    assert body["total_votes"] == 2
    assert body["statistics"]["Red"] == 50
    assert body["statistics"]["Green"] == 50
    assert body["statistics"]["Don't care"] == 0


def test_vote_totals_returns_local_counts() -> None:
    client.post("/submit", json={"chosen_color": "Green"})

    response = client.get("/internal/vote-totals")

    assert response.status_code == 200
    assert response.json() == {"Red": 0, "Green": 1, "Don't care": 0}


def test_submit_merges_peer_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.config.server_ips", ["127.0.0.1:8002"])

    def fake_fetch_peer_counts() -> list[dict[str, int]]:
        return [{"Red": 1, "Green": 0, "Don't care": 0}]

    monkeypatch.setattr(
        "app.business.peers.fetch_peer_counts",
        fake_fetch_peer_counts,
    )

    response = client.post("/submit", json={"chosen_color": "Red"})

    assert response.status_code == 200
    body = response.json()
    assert body["total_votes"] == 2
    assert body["statistics"]["Red"] == 100
    assert sum(body["statistics"].values()) == 100


def test_submit_returns_500_when_peer_unreachable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.config.server_ips", ["127.0.0.1:8002"])

    def raise_peer_unavailable() -> list[dict[str, int]]:
        raise PeerUnavailableError("Peer unreachable: 127.0.0.1:8002")

    monkeypatch.setattr(
        "app.business.peers.fetch_peer_counts",
        raise_peer_unavailable,
    )

    response = client.post("/submit", json={"chosen_color": "Red"})

    assert response.status_code == 500


def test_submit_standalone_uses_local_counts_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.config.server_ips", [])

    response = client.post("/submit", json={"chosen_color": "Red"})

    assert response.status_code == 200
    body = response.json()
    assert body["total_votes"] == 1
    assert body["statistics"]["Red"] == 100


def test_index_page_is_served() -> None:
    response = client.get("/index.html")

    assert response.status_code == 200
    assert "What is your favorite color?" in response.text
