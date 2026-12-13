# 0001. AI 개발 하네스와 ADR 체계

- 종류: 추가

---

## 2026-12-13 — CLAUDE.md · 아키텍처 초안 · 서브에이전트 · 스킬 · ADR 도입

AI 에이전트가 섹터(client · app-server · llm-server · db)마다 다른 규칙을 알고 작업하고, 작업 내용을 task 단위로 남기도록 하네스를 만들었다.
규칙은 루트와 섹터별 CLAUDE.md 로 나눠 해당 디렉터리에서 작업할 때만 로드되게 했고, 아키텍처는 기존 코드(signal/consumer, llm_jobs 연동, docker-compose)를 읽고 초안으로 정리했다.

- `CLAUDE.md`, `{client,app-server,llm-server,db}/CLAUDE.md` — 추가: 섹터 경계 · 명령어 · 작업 흐름 · 금지사항
- `docs/architecture/{overview,app-server,llm-server,client,db}.md` — 추가: 섹터별 아키텍처 초안
- `docs/async_llm_jobs.md` — 추가: LLM 작업 프로토콜(코드 주석 기반)
- `docs/adr/{README,0000-template}.md` — 추가: task 단위 ADR 규칙 · 템플릿
- `.claude/agents/{adr-writer,test-writer}.md` — 추가: 서브에이전트
- `.claude/skills/{split-commits,explain-diff}/SKILL.md` — 추가: 스킬
- 검증: 문서 · 설정만 변경. 에이전트/스킬 frontmatter YAML 파싱 확인, 두 서버 `ruff check` 통과.
- 남은 일: 아키텍처 초안의 미정 사항(뉴스 수집 방식, 인증, 추천, LLM 공급자)을 각각 task 로 결정.

## 2026-12-13 — explain-diff 출력 형식과 ADR 형식 변경

사용자 요청으로 explain-diff 는 핵심 변경만 `위치 | 내용` 두 열 표로 요약하도록, ADR 은 task 단위(길어지면 subtask 로 분할) + 머리말(제목 · 종류) + 날짜별 기록을 아래로 덧붙이는 형식으로 바꿨다.

- `.claude/skills/explain-diff/SKILL.md` — 수정: 출력을 파일별 2열 표로, 사소한 변경 생략
- `docs/adr/{README,0000-template}.md` — 수정: 새 형식 · subtask 규칙
- `.claude/agents/adr-writer.md` — 수정: task 찾기 → 기존 ADR 에 덧붙이기 / 새로 만들기 / subtask 분할 절차
- `docs/adr/0001-record-architecture-decisions.md` → `0001-ai-dev-harness.md` — 새 형식으로 다시 작성
