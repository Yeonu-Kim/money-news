# client 아키텍처

> 상태: **초안** — 확정되는 결정은 ADR로 고정한다.
> 작성일: 2026-12-13 · 상위 문서: [overview.md](overview.md)

## 1. 역할

뉴스 목록 · 상세(요약 포함) · 카테고리 추천을 보여주고, 사용자 행동(조회, 클릭, 체류 등)을 app-server 로 보낸다.
현재는 `App.tsx` 에서 `/api/health` 만 확인하는 골격 상태.

## 2. 스택

React 19 · Vite 8 · TypeScript 7 · oxlint. 라우팅 · 서버 상태 라이브러리는 미정(→ ADR 후보: React Router, TanStack Query).

## 3. 디렉터리 구조 (목표)

```
src/
  main.tsx, App.tsx       # 진입점, 라우팅 루트
  api/
    client.ts             # fetch 래퍼: baseURL '/api', 에러 정규화, JSON 파싱
    types.ts              # app-server 응답 타입 (schemas.py 와 맞춘다)
  features/
    news/                 # 뉴스 목록 · 상세
      components/
      hooks/              # useNewsList 등 (서버 상태)
      api.ts              # news 관련 api 함수
    recommendation/
    activity/             # 행동 이벤트 전송 (배치 · 유실 허용)
  shared/
    components/           # 여러 feature 가 쓰는 UI
    hooks/, utils/
  assets/
```

## 4. 규칙

- **API 계층 단일화**: 컴포넌트는 `fetch` 를 직접 부르지 않는다. `features/*/api.ts` → `api/client.ts`.
- `/api` 는 dev 에서 Vite 프록시(`vite.config.ts`, `/api` 접두사를 떼고 `VITE_API_PROXY_TARGET` 로 전달), 운영에서는 리버스 프록시로 app-server 에 연결. llm-server 직접 호출 금지.
- **상태 분리**: 서버 상태(뉴스, 추천)는 fetch 훅/쿼리 라이브러리로, UI 상태는 컴포넌트 `useState`. 전역 스토어는 필요해질 때 ADR 로 도입.
- LLM 결과는 비동기로 채워진다 — 요약이 아직 없거나(`pending`) 실패(`dead`)한 상태 UI 를 항상 고려한다.
- 행동 로그 전송은 화면 동작을 막지 않는다(fire-and-forget, `navigator.sendBeacon` 고려).
- 타입: `any` 금지, API 응답 타입은 `api/types.ts` 한곳에서.

## 5. 검증

`npm run lint && npm run build` (build 에 `tsc -b` 포함). 테스트 러너(Vitest)는 미도입 → ADR 후보.
