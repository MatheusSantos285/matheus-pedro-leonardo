from pydantic import BaseModel, ConfigDict, Field


class ClassifyRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description="Texto do ticket de suporte a ser classificado.",
    )

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {"text": "My camera does not turn on after the last update."}
        },
    )


class ClassifyResponse(BaseModel):
    intent: str
    probability: float = Field(..., ge=0.0, le=1.0)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"intent": "Technical issue", "probability": 0.31}
        }
    )