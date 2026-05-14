import pytest

from app.business import votes


@pytest.fixture(autouse=True)
def reset_vote_state() -> None:
    votes.reset_local_counts()
