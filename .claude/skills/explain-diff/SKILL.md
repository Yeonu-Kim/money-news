---
name: explain-diff
description: >-
  Explain code changes in Korean as compact per-file tables (left column: line
  location, right column: what changed and why), covering only the key changes, then
  impact, risks and what to test. Use when the user asks "뭐 바뀌었는지 설명해줘", "변경사항 라인별로 설명",
  "diff 설명", "이 커밋 설명해줘", "explain this diff/commit/PR", or wants to review
  what the AI changed before committing. Works on the working tree (default), staged
  changes, a commit, a range, or specific files.
---

# 변경 사항을 줄 단위로 설명하기

목표: 코드를 직접 읽지 않은 사람도 "어느 줄이 왜 바뀌었고 무엇이 달라지는지"를 표만 보고 따라갈 수 있게 한다.
diff 를 다시 붙여넣지 않고, **핵심 변경만** 골라 `위치 | 내용` 표로 요약한다.

## 1. 대상 정하기

인자가 없으면 작업 트리 전체(스테이징 + 미스테이징 + 새 파일).

| 요청             | 명령                                                             |
| ---------------- | ---------------------------------------------------------------- |
| (기본) 작업 트리 | `git diff HEAD` + 새 파일은 `git status --short` 의 `??` 를 Read |
| 스테이징만       | `git diff --cached`                                              |
| 커밋 하나        | `git show <sha>`                                                 |
| 범위             | `git diff <a>..<b>` 또는 `git log -p <a>..<b>`                   |
| 특정 파일        | 위 명령 뒤에 `-- <path>`                                         |

먼저 `git diff --stat`(또는 `--stat` 변형)으로 규모를 본다. git 저장소가 아니면 사용자에게 비교 대상을 묻는다.

**생략**: `package-lock.json`, `uv.lock`, `client/dist/`, 자동 생성 마이그레이션의 보일러플레이트 — "생성물, 설명 생략" 한 줄만.

## 2. 맥락 파악

설명하기 전에 바뀐 파일의 주변 코드를 읽는다(diff 만 보고 추측하지 않는다).
섹터의 `CLAUDE.md` 와 `docs/architecture/<섹터>.md` 를 참고해 규칙 위반이 있는지 함께 본다.
관련 ADR 이 있으면(`docs/adr/`) 그 번호를 인용한다.

## 3. 출력 형식

파일 순서: 의존 방향대로(core → modules → router/main → tests → docs). 파일이 많으면 중요한 것부터.

```markdown
## 요약

- 한두 줄: 이 변경 전체가 무엇을 하나.
- 파일 N개, +A / −D

## `app-server/app/modules/news/service.py` (수정) — 최신 뉴스 목록 조회 추가

| 위치      | 내용                                                                               |
| --------- | ---------------------------------------------------------------------------------- |
| `L12–L18` | + `list_news()` 추가 — 발행일 내림차순으로 `limit` 개 조회. `limit` 은 키워드 전용 |
| `L40`     | ~ `to_dto()` 가 dict 대신 `NewsOut` 반환 → 라우터 response_model 검증이 동작       |
| `-L52`    | - 미사용 헬퍼 `_legacy_query()` 삭제                                               |
```

규칙:

- **핵심만 쓴다.** 동작 · 계약(API, 스키마, 설정) · 데이터 흐름이 바뀐 줄만 표에 올린다. import 정렬, 포맷, 이름 바꾸기, 단순 타입 힌트, 주석 같은 사소한 변경은 생략한다(모아서 한 행 "기타: 포맷 · import 정리"도 필요할 때만).
- 표는 **두 열**: 왼쪽 `위치`, 오른쪽 `내용`. 파일마다 표 하나. 한 파일에 핵심 행이 없으면 그 파일은 요약의 파일 목록에만 적는다.
- `위치`: `파일명:Lnn` 또는 범위 `Lnn–Lmm`. 줄 번호는 **새 파일 기준**, 삭제 줄은 옛 파일 기준으로 `-Lnn`. 관련된 연속 줄은 한 행으로 묶는다.
- `내용`: 맨 앞에 `+` 추가 / `-` 삭제 / `~` 수정, 그 뒤 한 문장 — "무엇이 달라지나 / 왜". 코드 인용은 식별자 정도만(코드 블록 넣지 않음). 코드에서 확인 안 되는 의도는 "~로 보임".
- 새 파일은 함수 · 클래스 블록 단위로 행을 만든다.
- 버그 · 경계 위반(섹터 CLAUDE.md 규칙) · 누락된 테스트는 "영향 · 위험 · 테스트" 표에 적되 **코드를 고치지 않는다**(설명 스킬이다). 해당 사항이 없으면 그 표는 생략.

## 4. 큰 diff

파일 10개 또는 500줄이 넘으면 먼저 요약 + 파일 목록(각 한 줄 이유)을 보여 주고,
핵심 파일만 표로 설명한 뒤 나머지를 이어서 볼지 묻는다.
