# money-news — 시스템 아키텍처 개요

> 상태: **초안** — 확정되는 결정은 ADR(`docs/adr/`)로 고정한다.
> 작성일: 2026-12-13
> 섹터별 상세: [client](client.md) · [app-server](app-server.md) · [llm-server](llm-server.md) · [news-crawler](news-crawler.md) · [db](db.md)

## 1. 한 줄 정의

증권 뉴스를 모아 LLM으로 요약 · 분류하고, 사용자 행동에 따라 추천 상세 카테고리를 바꿔 보여 주는 서비스.
**사용자 요청 경로(app-server)와 느리고 실패하기 쉬운 LLM 경로(llm-server)를 프로세스 단위로 분리**한 것이 핵심이다. DB 는 하나를 함께 쓰고, 소유권은 테이블 · 컬럼 단위로 나눈다.

## 2. 구성도

```mermaid
flowchart LR
  U[브라우저] -->|/api| C[client<br/>React + Vite]
  C -->|REST /api| A[app-server<br/>FastAPI :8000]
  A -->|앱 테이블<br/>INSERT llm_jobs · sinked_at 갱신| DB[(money_news)]
  L[llm-server<br/>FastAPI :8001] -->|llm_jobs claim / 마감| DB
  L -->|HTTP| P[LLM 공급자]
  N[news-crawler<br/>워커] -->|INSERT news rawed| DB
  N -->|HTTP| G[Google News RSS<br/>언론사 페이지]
  A -.->|POST /internal/wake| L
  L -.->|POST /internal/llm/wake| A
```

실선은 데이터, 점선은 "지금 테이블을 보라"는 깨우기 신호(데이터 없음).

## 3. 섹터와 책임

| 섹터 | 책임 | 소유 데이터 | 하지 않는 것 |
| --- | --- | --- | --- |
| client | 화면, 사용자 입력, 행동 이벤트 전송 | 없음 (브라우저 상태만) | llm-server 직접 호출 |
| app-server | 인증 · 뉴스 조회 · 행동 로그 · 추천 API, LLM 작업 등록/결과 반영 | 앱 테이블 전체, `llm_jobs` 의 `sinked_at` · `apply_attempts` | LLM 호출, `llm_jobs.status` 변경 |
| llm-server | LLM 작업 claim · 호출 · 재시도 · 마감 | `llm_jobs` (위 두 컬럼 제외) | 앱 테이블 접근, 사용자 요청 처리 |
| news-crawler | 1시간마다 Google News RSS 수집 · 본문 추출 → `news` INSERT(`rawed`) | 없음 (`news` 에 INSERT · SELECT 만) | 스키마 변경, `news` UPDATE · DELETE, 다른 테이블 접근 |
| db | DB · 롤 초기화 | — | 테이블 스키마 (app-server Alembic 이 전부 소유) |

## 4. 서버 간 계약

- **데이터는 테이블로**, 신호는 HTTP로. `llm_jobs` 가 두 서버 사이의 유일한 데이터 통로다.
- 깨우기: `POST /internal/wake`(→ llm-server), `POST /internal/llm/wake`(→ app-server). `X-Internal-Key` 필수, 응답 202, 본문 없음.
- 깨우기는 **최적화일 뿐 정확성 조건이 아니다.** 실패해도 양쪽 3초 ticker 가 signal 을 켜므로 결과는 최대 `LLM_POLL_INTERVAL_SECONDS` 만큼 늦을 뿐 유실되지 않는다.
- 상세 프로토콜: [../async_llm_jobs.md](../async_llm_jobs.md)

## 5. 주요 데이터 흐름 (예정)

1. **수집**: news-crawler 가 키워드별 Google News RSS 를 1시간마다 읽고 언론사 본문을 받아 `news` 에 `rawed` 로 저장한다([news-crawler.md](news-crawler.md)).
2. **요약 · 분류 요청**: 새 뉴스마다 `llm_jobs` 에 작업 INSERT → llm-server 깨우기.
3. **LLM 처리**: llm-server 가 claim → 호출 → `done`/`dead` → app-server 깨우기.
4. **반영**: app-server apply consumer 가 결과를 앱 테이블(요약 · 카테고리)에 옮기고 같은 트랜잭션에서 `sinked_at` 기록.
5. **추천**: 사용자 행동 로그 + 뉴스 카테고리로 추천 계산, client 에 제공.

## 6. 공통 패턴: signal / consumer / trigger

파이썬 섹터(app-server · llm-server · news-crawler) 모두 `app/core/signals.py` 의 같은 골격을 쓴다 (코드는 섹터별 복사본).

- **signal**: `asyncio.Event`. 켜짐/꺼짐만, 여러 번 켜도 하나로 합쳐짐.
- **consumer**: signal 이 켜지면 `run_once` 실행. 최소 간격 · 타임아웃 · 예외 격리.
- **trigger**: HTTP 깨우기 라우터, ticker, API 핸들러. `signal.set()` 만 한다.

## 7. 미정 사항 (ADR 후보)

- 인증 방식(JWT, 세션)
- 추천 알고리즘과 계산 시점(요청 시 / 배치)
- 배포 형태(docker-compose, 단일 호스트 여부)
- LLM 공급자 · 모델 선택
