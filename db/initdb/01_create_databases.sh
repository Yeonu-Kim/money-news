#!/bin/sh
# 컨테이너 첫 기동(빈 볼륨) 때만 실행된다.
# POSTGRES_DB(앱 DB)는 이미지가 만들고, 여기서는 LLM 서버 DB 를 추가로 만든다.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
CREATE DATABASE ${LLM_POSTGRES_DB} OWNER ${POSTGRES_USER};
SQL
