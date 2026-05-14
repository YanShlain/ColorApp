import os

ALLOWED_COLORS = ["Red", "Green", "Don't care"]

# Other poll instances only (host:port). Do not list this instance. Empty = standalone.
server_ips: list[str] = []

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
