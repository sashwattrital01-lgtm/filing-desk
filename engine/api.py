"""Optional FastAPI route integration for free-text filing questions."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .facts import COMPANIES
from .qa import answer_question


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=1000)
    company: str


def custom_routes(app: FastAPI) -> None:
    """Attach POST /api/v1/ask without imposing a service implementation."""

    @app.post("/api/v1/ask")
    def ask(request: AskRequest) -> dict:
        if request.company.upper() not in COMPANIES:
            raise HTTPException(
                status_code=422,
                detail=f"company must be one of {', '.join(COMPANIES)}",
            )
        try:
            return answer_question(request.question, request.company)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
