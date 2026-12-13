# 0002. 서버 설정 필수값과 서버별 .env

- 종류: 수정

---

## 2026-12-13 — 필수 설정의 코드 기본값 제거, .env 를 서버별로 분리

사용자가 "DATABASE_URL 을 왜 코드 기본값으로 두나, .env 에서 읽어야 하지 않나"라고 지적했다. 기본값이 있으면 .env 누락이나 변수명 오타가 있어도 조용히 localhost DB 에 붙어 설정 실수가 숨는다. DB 비밀번호와 누구나 아는 `change-me` 내부 키가 코드에 박히고, 운영에서 설정을 빠뜨리면 내부 엔드포인트가 공개 키로 열린다.

- 결정 1: 필수 값의 기본값을 제거했다. 빠지면 기동 시 pydantic `ValidationError` 로 멈춘다.
  - app-server: `DATABASE_URL`, `LLM_DATABASE_URL`, `INTERNAL_API_KEY`
  - llm-server: `DATABASE_URL`, `INTERNAL_API_KEY`
  - 폴링 주기 · timeout 같은 비밀 아닌 튜닝 값은 기본값을 유지한다.
- 결정 2 (사용자 요청): `.env` 를 서버별로 나눴다.
  - `app-server/.env`, `llm-server/.env` 에 서버 설정을 두고 각 템플릿 `.env.example` 을 함께 둔다.
  - 루트 `.env` 는 compose 변수 보간(`POSTGRES_*`)만 맡는다. `INTERNAL_API_KEY` 와 `LLM_API_KEY` 는 루트 `.env.example` 에서 뺐다.
  - `INTERNAL_API_KEY` 는 두 서버 `.env` 에서 같은 값이어야 한다.
- docker-compose: 두 서버가 각자의 `.env` 를 `env_file` 로 읽는다. 컨테이너 네트워크에서 달라지는 값(DB 호스트 `db`, 상대 서버 URL)만 `environment` 로 덮어쓴다. `INTERNAL_API_KEY: ${...:-change-me}` 기본값은 제거했다.
- 대안: 루트 `.env` 하나에 모든 값을 두고 compose 로만 주입하는 방식을 검토했으나, 로컬에서 uv 로 서버를 직접 실행할 때 설정 출처가 따로 필요해서 택하지 않았다.

- `app-server/app/core/config.py`, `llm-server/app/core/config.py` — 수정: 필수 필드에서 기본값 제거
- `app-server/.env.example`, `llm-server/.env.example` — 추가: 서버별 템플릿. 로컬 `.env` 는 gitignore 대상이고 무작위 공유 키로 생성했다.
- `.env.example` (루트) — 수정: 서버 설정 키 제거
- `docker-compose.yml` — 수정: `env_file` 추가, `INTERNAL_API_KEY` · `LLM_API_KEY` 주입 제거
- `README.md`, `CLAUDE.md`(명령어), `docs/architecture/app-server.md`(7. 설정), `docs/architecture/llm-server.md`(6. 보안), `docs/async_llm_jobs.md`(4. 설정 표) — 수정: 문서 갱신
- `app-server/tests/`, `llm-server/tests/` — 추가: conftest, test_config, 깨우기 라우터 test_router. 각 `pyproject.toml` 에 `[tool.pytest.ini_options]` 추가. conftest 는 import 전에 환경변수를 직접 대입해, 셸에 export 된 값보다 우선하게 한다.
- 검증: 두 서버 `ruff format --check`, `ruff check` — 통과
- 검증: `uv run pytest` — app-server 7 passed, llm-server 6 passed (셸에 다른 `INTERNAL_API_KEY` 를 export 한 상태에서도 통과)
- 검증: `.env` 없이 Settings 로드 — `ValidationError` 에 빠진 필드 표시. app [DATABASE_URL, INTERNAL_API_KEY, LLM_DATABASE_URL], llm [DATABASE_URL, INTERNAL_API_KEY]
- 검증: 로컬 기동(18000/18001 포트) — health 200, 깨우기는 `.env` 키면 202, `change-me` 면 401
- 검증: docker compose — 미실행: WSL 에 docker CLI 없음. YAML 파싱으로 `env_file` 과 `environment` 키만 확인했다.
- 남은 일: 운영 배포 시 비밀 주입 방식(secrets manager 등) 미정
