# db

Postgres 16(`postgres:16-alpine`) 초기화 스크립트(`initdb/`). `docker-compose.yml` 이 `/docker-entrypoint-initdb.d` 로 마운트한다.
아키텍처: [../docs/architecture/db.md](../docs/architecture/db.md)

## 규칙

- DB 는 `money_news` 하나다(이미지가 `POSTGRES_DB` 로 만든다). app-server 와 llm-server 가 함께 쓴다.
- `initdb/` 에는 **DB · 롤 · 확장 생성까지만** 둔다. 테이블 스키마는 Alembic 마이그레이션이 소유한다.
- 파일 이름은 실행 순서대로 `NN_<설명>.sh|.sql`. 현재는 스크립트가 없다(`.gitkeep` 만).
- 볼륨이 비어 있을 때만 실행된다. 다시 돌리려면 `docker compose down -v` (데이터 삭제 — 사용자 확인 필수).
- DB 이름 · 계정은 `.env` / `docker-compose.yml` 의 `POSTGRES_*` 변수로 받는다. 하드코딩하지 않는다.
- 마이그레이션 소유(같은 DB 에 Alembic 을 하나 둘지, 서버별로 둘지)는 **미정**이다. 첫 마이그레이션 전에 정하고 ADR 로 남긴다.
- 스키마를 바꾸면 `docs/architecture/db.md` 를 갱신하고 ADR을 남긴다.
- 실제 비밀번호를 커밋하지 않는다. 로컬 기본값(`money/money`)만 허용.
