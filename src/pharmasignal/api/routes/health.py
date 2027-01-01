from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from pharmasignal.api.dependencies import Repository
from pharmasignal.api.problems import problem_responses

router = APIRouter(prefix="/health", tags=["health"])


class Health(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("", summary="Liveness check")
async def health() -> Health:
    return Health()


@router.get("/ready", summary="Readiness check", responses=problem_responses(500, 503))
async def ready(repository: Repository) -> Health:
    await repository.ping()
    return Health()
