from pydantic import BaseModel, Field


class QuestionRequest(BaseModel):

    question: str = Field(
        ...,
        min_length=5,
        description="Regulatory question asked by the user"
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Number of regulatory chunks to retrieve"
    )


from datetime import date
from pydantic import BaseModel, Field


class SourceReference(BaseModel):

    chunk_id: str
    circular_number: str | None = None
    circular_date: date | None = None
    issuer: str | None = None
    subject: str | None = None
    source_pages: list[int] = Field(default_factory=list)
    cosine_distance: float


class QuestionResponse(BaseModel):

    question: str
    answer: str
    sources: list[SourceReference]