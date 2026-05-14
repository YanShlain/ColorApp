from app.config import ALLOWED_COLORS


def get_local_counts() -> dict[str, int]:
    return {color: 0 for color in ALLOWED_COLORS}


def submit_vote(chosen_color: str) -> dict[str, object]:
    statistics = {color: 0 for color in ALLOWED_COLORS}
    return {"statistics": statistics, "total_votes": 0}
