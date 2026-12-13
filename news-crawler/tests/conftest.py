"""테스트 공용 설정.

app 패키지는 import 시점에 get_settings() 를 호출하므로 import 전에 환경변수를 채운다.
쉘 · 로컬 .env 보다 우선하도록 직접 대입한다.
"""

import os

os.environ["DATABASE_URL"] = "postgresql+asyncpg://test@localhost:5432/test"
