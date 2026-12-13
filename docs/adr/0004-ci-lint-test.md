# 0004. CI 에 lint · test 추가

- 종류: 추가

---

## 2026-12-13 — GitHub Actions CI 워크플로(섹터별 lint · test · build) 추가

사용자 요청은 "CI에 테스트코드, 린트 추가해줘"였고, 계기는 사용자가 "test fail 했는데 확인해줘"라고 한 것이다.
확인해 보니 섹터 디렉터리 안에서는 app-server · llm-server 모두 6 passed 였고, 실패는 실행 방식에서 났다.

1. 루트에서 `uv run pytest` 를 돌리면 루트에 파이썬 프로젝트가 없어 "Failed to spawn: pytest" 가 난다.
2. 루트에서 두 서버 tests 를 한 프로세스로 같이 돌리면 import 충돌로 수집 에러가 난다. 두 서버 모두 `app` 패키지를 쓰고 테스트 파일 이름(`test_config.py`, `test_router.py`)도 같아서 "import file mismatch" 가 난다.

사용자가 본 실패가 둘 중 어느 것인지는 확인하지 못했다.

결정: CI 는 섹터별 job 으로 나눠 각 디렉터리에서 실행한다. "섹터끼리 코드를 import 하지 않는다, 각자 `app/` 패키지" 라는 섹터 경계 규칙과도 맞는다. 형식은 knota/server 의 `.github/workflows/test.yml`(setup-uv, `uv run --locked`)을 참고했다.

워크플로 구성:

- 트리거: main 대상 `pull_request`, main `push`, `workflow_dispatch`. `concurrency` 로 같은 ref 의 이전 실행을 취소한다.
- `python` job: matrix `sector=[app-server, llm-server]`, `fail-fast: false`. 각 디렉터리에서 `uv sync --locked` → `ruff format --check` → `ruff check` → `pytest -q`. uv 캐시는 섹터별 `uv.lock` 기준이다.
- `client` job: Node 22, npm 캐시. `npm ci` → `npm run lint`(oxlint) → `npm run build`(`tsc -b` 타입 검사 포함).

- `.github/workflows/ci.yml` — 추가: 위 CI 워크플로
- `CLAUDE.md` — 수정: 명령어 절에 "pytest 는 섹터 디렉터리 안에서 실행(이유 포함)" 과 CI 소개 추가
- 검증: CI 와 같은 명령을 로컬에서 실행 — app-server: `uv sync --locked`, `ruff format --check`, `ruff check` 통과, pytest 6 passed. llm-server: 같은 명령 통과, pytest 6 passed. client: `npm ci`, oxlint exit 0, build 성공.
- 검증: workflow YAML 파싱 — 트리거와 job 구성 확인
- 검증: GitHub Actions 실제 실행 — 미실행: push 하지 않음
- 남은 일: 경로 필터(바뀐 섹터만 실행)는 넣지 않았다.
- 남은 일: docker 이미지 빌드 검증 job 이 없다.
- 남은 일: 브랜치 보호 규칙에 CI 를 필수 체크로 걸지는 사용자가 정한다.

<!-- 같은 task 의 다음 작업은 이 아래에 같은 형식(## 날짜 — 요약)으로 덧붙인다. 위 기록은 고치지 않는다. -->
