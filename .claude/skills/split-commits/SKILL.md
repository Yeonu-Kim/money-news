---
name: split-commits
description: >-
  Split the current working-tree changes in money-news into several logical commits
  (by sector and purpose, Conventional Commits in Korean). Use whenever the user asks
  to commit work — "커밋해줘", "커밋 나눠줘", "작업한 거 커밋", "split into commits"
---

# 작업 내용을 논리 단위 커밋으로 나누기

한 번에 한 가지 이유로 바뀐 것만 한 커밋에 담는다. 리뷰어가 커밋 하나만 보고도 "왜"를 알 수 있어야 하고,
어떤 커밋을 되돌려도 나머지가 깨지지 않아야 한다.
절대 직접 커밋하지 않는다.

## 0. 전제 확인

```bash
git rev-parse --is-inside-work-tree   # 실패하면 중단: "git 저장소가 아닙니다. git init 할까요?" 라고 묻는다
git status --short
git diff --cached --stat              # 이미 스테이징된 게 있으면 사용자에게 알리고 그대로 둘지 묻는다
git log --oneline -10                 # 기존 메시지 스타일 확인
```

## 1. 변경 분석

```bash
git diff --stat
git diff                      # 파일별로 읽는다. 길면 git diff -- <path>
git status --short --untracked-files=all
```

새 파일(`??`)도 포함해 모든 변경을 읽는다. **제외할 것**은 커밋하지 않고 따로 알린다:

- `.env`, `.env.*`(단 `.env.example` 은 포함), 키 · 토큰이 든 파일
- `client/dist/`, `node_modules/`, `.venv/`, 캐시 디렉터리
- 사용자가 만든 것으로 보이는 무관한 변경(작업 범위 밖) — 포함할지 묻는다

## 2. 그룹 나누기

기준 (위가 우선):

1. **목적** — 기능 추가 / 버그 수정 / 리팩터 / 문서 / 설정 · 하네스가 섞이지 않게.
2. **섹터** — `client` · `app-server` · `llm-server` · `news-crawler` · `db` · `docs` · `harness`(`.claude/`, `CLAUDE.md`). 같은 기능이 여러 섹터에 걸치면 섹터별로 나누되, 계약(스키마 · 엔드포인트)을 먼저 커밋한다.
3. **의존 순서** — 각 커밋 시점에 코드가 import · lint 가 깨지지 않도록 순서를 정한다(core → module → router 등록 → 테스트 → 문서).

같이 가야 하는 것:

- 기능 코드와 그 테스트는 같은 커밋(또는 바로 다음 커밋).
- ADR(`docs/adr/NNNN-*.md`)과 인덱스 갱신은 그 결정을 구현한 커밋에. 결정이 여러 커밋에 걸치면 마지막 커밋에.
- 마이그레이션은 그 모델 변경과 같은 커밋.
- 섹터 `CLAUDE.md` / 아키텍처 문서 변경은 그 규칙을 만든 변경과 같은 커밋, 아니면 `docs` 커밋.

## 3. 메시지 형식

```
<type>(<scope>): <무엇을 했나, 한국어, 50자 내외>

<왜 했나 / 주요 변경 — 필요할 때만, 72자 줄바꿈>
```

- type: `feat` `fix` `refactor` `test` `docs` `chore` `build` `perf`
- scope: `client` `app-server` `llm-server` `news-crawler` `db` `docs` `harness` (둘 이상이면 가장 중심인 것 하나)
- 저장소의 기존 커밋 스타일(이모지 등)이 확고하면 그것을 따른다.
- 시스템/하네스가 지정한 Co-Authored-By 등 트레일러가 있으면 메시지 끝에 붙인다.
