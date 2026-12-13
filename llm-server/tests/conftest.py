"""테스트 공용 설정.

app 패키지는 import 시점에 get_settings() 를 호출하므로,
import 전에 환경변수를 먼저 채운다. 쉘에 export 된 값이나 로컬 .env 보다
우선하도록 setdefault 가 아니라 직접 대입한다(환경변수 > .env).
"""

import os

TEST_INTERNAL_KEY = "test-internal-key"

os.environ["DATABASE_URL"] = "postgresql+asyncpg://test@localhost:5432/test"

os.environ["INTERNAL_API_KEY"] = TEST_INTERNAL_KEY
os.environ["LLM_API_KEY"] = "test-llm-key"
os.environ["LLM_POLLER_ENABLED"] = "false"
