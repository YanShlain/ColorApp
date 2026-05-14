from pydantic import BaseModel, Field, field_validator

from app.config import ALLOWED_COLORS


class HealthResponse(BaseModel):
    healthy: bool


class SubmitRequest(BaseModel):
    chosen_color: str = Field(..., min_length=1)

    @field_validator("chosen_color")
    @classmethod
    def validate_chosen_color(cls, value: str) -> str:
        if value not in ALLOWED_COLORS:
            allowed = ", ".join(ALLOWED_COLORS)
            raise ValueError(f"chosen_color must be one of: {allowed}")
        return value


class SubmitResponse(BaseModel):
    statistics: dict[str, int]
    total_votes: int
