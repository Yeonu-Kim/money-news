from fastapi import APIRouter, Depends, Response, status

from app.core.security import require_internal_key
from app.modules.llm_jobs.consumers import apply_signal

router = APIRouter(prefix="/internal/llm", tags=["internal"])


@router.post(
    "/wake",
    status_code=status.HTTP_202_ACCEPTED,
    summary="LLM 결과 반영 깨우기 (LLM 서버 전용)",
    dependencies=[Depends(require_internal_key)],
)
async def llm_wake() -> Response:
    apply_signal.set()
    return Response(status_code=status.HTTP_202_ACCEPTED)
