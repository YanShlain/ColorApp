import logging

import httpx

from app import config

logger = logging.getLogger(__name__)
PEER_TIMEOUT_SECONDS = 5.0


class PeerUnavailableError(Exception):
    """Raised when a configured peer cannot be reached."""


def fetch_peer_counts() -> list[dict[str, int]]:
    if not config.server_ips:
        return []

    peer_totals: list[dict[str, int]] = []
    with httpx.Client(timeout=PEER_TIMEOUT_SECONDS) as client:
        for peer in config.server_ips:
            url = f"http://{peer}/internal/vote-totals"
            try:
                response = client.get(url)
                response.raise_for_status()
                peer_totals.append(response.json())
            except Exception as exc:
                logger.error("Peer unreachable: %s (%s)", peer, exc)
                raise PeerUnavailableError(f"Peer unreachable: {peer}") from exc

    return peer_totals
