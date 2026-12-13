# ADR (작업 기록)

AI 와 사람이 한 작업을 **task 단위로** 기록한다. 코드만 보고는 알 수 없는 "언제 · 무엇을 · 왜"를 남기는 곳이다.

## 형식

```
# NNNN. <task 제목>
- 종류: 추가 | 수정 | 삭제
---
## YYYY-MM-DD — <작업 요약>        ← 첫 기록
...
## YYYY-MM-DD — <작업 요약>        ← 같은 task 를 다시 작업하면 아래에 덧붙임
```

- **머리말**: 제목(task 이름), 종류(추가 · 수정 · 삭제 — task 전체의 성격).
- **내용**: 날짜 + 작업 내용 요약. 같은 task 의 새 작업은 **맨 아래에 새 기록으로 추가**한다. 위의 기록은 고치지 않는다.
- 템플릿: [0000-template.md](0000-template.md)

## task 와 subtask

- ADR 하나 = task 하나. 번호는 4자리 연번, 파일 `NNNN-<kebab-case>.md`.
- task 가 길어지면(본문 약 150줄 초과, 또는 기록 5개 초과이면서 내용이 독립된 덩어리로 나뉠 때) **subtask 로 나눈다**:

```
docs/adr/NNNN-<task>/
  README.md            # task 머리말 + subtask 목록 + task 전체에 걸친 기록
  01-<subtask>.md      # subtask 머리말(제목 · 종류) + 기록들
  02-<subtask>.md
```

- 기존 `NNNN-<task>.md` 는 `NNNN-<task>/README.md` 로 옮기고, 기록을 subtask 파일로 나눠 옮긴다(내용은 바꾸지 않는다).
- 이후 기록은 해당 subtask 파일 아래에 덧붙인다.

## 기록하지 않는 변경

오타 · 포맷팅 · 주석만 · 의존성 패치 버전 업.

## 목록

| 번호                                             | task                            | 종류 | 최근 기록  |
| ------------------------------------------------ | ------------------------------- | ---- | ---------- |
| [0001](0001-ai-dev-harness.md)                   | AI 개발 하네스와 ADR 체계       | 추가 | 2026-12-13 |
| [0002](0002-server-required-settings-and-env.md) | 서버 설정 필수값과 서버별 .env  | 수정 | 2026-12-13 |
| [0003](0003-merge-app-llm-database.md)           | app-server · llm-server DB 통합 | 수정 | 2026-12-13 |
| [0004](0004-ci-lint-test.md)                     | CI 에 lint · test 추가          | 추가 | 2026-12-13 |
| [0005](0005-remove-secret-defaults.md)           | 비밀값 기본값 제거              | 수정 | 2026-12-13 |
| [0006](0006-news-crawler-sector.md)              | 뉴스 크롤러 섹터 (Google News RSS) | 추가 | 2026-12-13 |
