import logging

import httpx

logger = logging.getLogger(__name__)


class HttpWaker:
    def __init__(self, http: httpx.AsyncClient, *, url: str, secret: str, timeout: float) -> None:
        self._http = http
        self._url = url
        self._secret = secret
        self._timeout = timeout

    async def wake(self) -> bool:
        try:
            res = await self._http.post(
                self._url, headers={"X-Internal-Key": self._secret}, timeout=self._timeout
            )
            res.raise_for_status()
            return True
        except Exception as exc:
            logger.warning("wake failed: %s (%s)", self._url, exc)
            return False
