from fastapi import APIRouter, Depends, Response, status

from app.core.security import require_internal_key
from app.modules.jobs.supervisor import supervisor_signal

router = APIRouter(prefix="/internal", tags=["internal"])


@router.post(
    "/wake",
    status_code=status.HTTP_202_ACCEPTED,
    summary="작업 감독 깨우기 (앱 서버 전용)",
    dependencies=[Depends(require_internal_key)],
)
async def wake() -> Response:
    supervisor_signal.set()
    return Response(status_code=status.HTTP_202_ACCEPTED)
