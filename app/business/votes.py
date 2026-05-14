from app import config
from app.business import peers

_counts: dict[str, int] = {color: 0 for color in config.ALLOWED_COLORS}


def reset_local_counts() -> None:
    for color in config.ALLOWED_COLORS:
        _counts[color] = 0


def get_local_counts() -> dict[str, int]:
    return dict(_counts)


def _merge_counts(base: dict[str, int], other: dict[str, int]) -> dict[str, int]:
    merged = dict(base)
    for color in config.ALLOWED_COLORS:
        merged[color] = merged.get(color, 0) + other.get(color, 0)
    return merged


def _compute_percentages(counts: dict[str, int]) -> dict[str, int]:
    total_votes = sum(counts.values())
    if total_votes == 0:
        return {color: 0 for color in config.ALLOWED_COLORS}

    percentages = {color: 0 for color in config.ALLOWED_COLORS}
    remainders: list[tuple[float, str]] = []

    for color in config.ALLOWED_COLORS:
        exact_share = counts[color] * 100 / total_votes
        floored = int(exact_share)
        percentages[color] = floored
        remainders.append((exact_share - floored, color))

    remainder = 100 - sum(percentages.values())
    remainders.sort(key=lambda item: item[0], reverse=True)
    for index in range(remainder):
        _, color = remainders[index]
        percentages[color] += 1

    return percentages


def _merged_counts() -> dict[str, int]:
    merged = dict(_counts)
    if not config.server_ips:
        return merged

    for peer_counts in peers.fetch_peer_counts():
        merged = _merge_counts(merged, peer_counts)

    return merged


def submit_vote(chosen_color: str) -> dict[str, object]:
    _counts[chosen_color] += 1
    merged = _merged_counts()
    total_votes = sum(merged.values())
    statistics = _compute_percentages(merged)
    return {"statistics": statistics, "total_votes": total_votes}
