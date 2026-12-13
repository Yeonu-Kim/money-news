# news-crawler

뉴스 수집 워커. 키워드별 Google News RSS 를 1시간마다 읽고, 언론사 페이지에서 본문을 받아 `news` 에 `status=rawed` 로 넣는다.
HTTP 서버가 아니다(포트 없음). **`news` 테이블의 주인이 아니다** — 스키마는 app-server Alembic 소유.
아키텍처: [../docs/architecture/news-crawler.md](../docs/architecture/news-crawler.md)

## 명령어 (이 디렉터리에서)

```bash
uv run ruff format . && uv run ruff check .
uv run pytest
uv run python -m app.main          # 워커 (기동 직후 1회 + 1시간마다)
uv run python -m app.main --once   # 한 회차만 돌고 종료
```

## 구조 규칙

- `app/core/` — 설정 · DB 엔진 · signal/consumer(`signals.py` 는 app-server 복사본). 모듈을 import 하지 않는다.
- `app/modules/crawl/` — 수집 한 덩어리.
  - `google_rss.py` · `google_decoder.py` · `extractor.py` · `urls.py` — 외부 요청 · 파싱. DB 를 모른다. 파싱은 순수 함수로 분리해 테스트한다.
  - `repository.py` — `news` SELECT · INSERT. commit 하지 않는다.
  - `service.py` — `crawl_once`. 트랜잭션 경계(항목마다 commit). 외부 함수는 인자로 주입받아 테스트에서 바꾼다.
  - `worker.py` — `SignalConsumer` + `SignalTicker` 로 주기 실행. 루프를 직접 만들지 않는다.

## `news` 접근 (불변식)

- 허용: `news` INSERT(`status='rawed'`, `ON CONFLICT (url_hash) DO NOTHING`)와 중복 검사용 SELECT.
- 금지: UPDATE · DELETE, 다른 테이블 접근, 테이블 생성 · 변경(`metadata.create_all` 포함).
- `repository.py` 의 `news` Table 은 쓰는 컬럼만 옮겨 적은 미러다. app-server 의 `news` 모델이 바뀌면 같이 맞춘다.
- `url` 은 `normalize_url` 결과, `url_hash` 는 그 sha256. 정규화 규칙을 바꾸면 기존 행과 해시가 달라져 중복이 생길 수 있으므로 ADR 로 결정한다.
- 본문 추출에 실패한 기사는 저장하지 않는다(다음 회차에 재시도).

## 외부 요청 예절

- Google 디코딩은 순차 + `CRAWL_DECODE_DELAY_SECONDS` 간격. 언론사 본문은 `CRAWL_FETCH_CONCURRENCY` 이하 동시 요청.
- 타임아웃은 `CRAWL_HTTP_TIMEOUT_SECONDS`. 실패는 항목 단위로 건너뛰고 회차를 멈추지 않는다.
- Google 디코딩(`batchexecute`)은 비공식 방식이다. 바뀌면 `google_decoder.py` 만 고친다.
- 테스트에서 실제 인터넷에 붙지 않는다(`httpx.MockTransport`). 실제 점검은 `--once` 로 사람이 돌린다.

## 코드 스타일

- Python 3.12, ruff(line 100, `E F I UP B`). 타입 힌트 필수, `async` 우선.
- 설정은 `get_settings()` 로만 읽는다. 비밀값(`DATABASE_URL`)은 기본값 없이 `Field(min_length=1)`.
- CPU 작업(HTML 파싱)은 `asyncio.to_thread` 로 이벤트 루프 밖에서.
