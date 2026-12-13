"""언론사 기사 URL 정규화 · 해시. 같은 기사의 다른 표기를 하나로 모아 중복 저장을 막는다."""

import hashlib
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# 기사 식별과 무관한 추적 파라미터. 기사 id 가 쿼리에 있는 사이트가 많으므로 보수적으로만 지운다.
_TRACKING_PARAMS = {"fbclid", "gclid", "dclid", "igshid", "mc_cid", "mc_eid"}
_DEFAULT_PORTS = {"http": 80, "https": 443}


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()
    if parts.port is not None and parts.port != _DEFAULT_PORTS.get(scheme):
        host = f"{host}:{parts.port}"
    query = sorted(
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith("utm_") and k.lower() not in _TRACKING_PARAMS
    )
    return urlunsplit((scheme, host, parts.path or "/", urlencode(query), ""))


def url_hash(normalized_url: str) -> str:
    return hashlib.sha256(normalized_url.encode("utf-8")).hexdigest()
