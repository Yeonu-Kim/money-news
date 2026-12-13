from typing import Any

from sqlalchemy.dialects import postgresql

from app.modules.crawl.repository import (
    NewsRow,
    find_existing_hashes,
    find_existing_original_urls,
    insert_news,
)

MAX_PRESS_LENGTH = 100


class FakeResult:
    def __init__(self, value: Any) -> None:
        self._value = value

    def scalar_one_or_none(self) -> Any:
        return self._value

    def scalars(self) -> list[Any]:
        return self._value or []


class FakeSession:
    def __init__(self, result: Any = None) -> None:
        self.result = result
        self.statements: list[Any] = []

    async def execute(self, stmt: Any) -> FakeResult:
        self.statements.append(stmt)
        return FakeResult(self.result)


def _row(press: str = "언론사") -> NewsRow:
    return NewsRow(
        title="t",
        press=press,
        url="https://a.com/x",
        url_hash="a" * 64,
        original_url="https://news.google.com/rss/articles/x",
        content="body",
        published_at=None,
    )


def _compile(stmt: Any):
    return stmt.compile(dialect=postgresql.dialect())


async def test_insert_news_compiles_to_on_conflict_do_nothing_returning_id():
    session = FakeSession(result=1)

    await insert_news(session, _row())  # type: ignore[arg-type]

    sql = str(_compile(session.statements[0]))
    assert sql.startswith("INSERT INTO news")
    assert "ON CONFLICT (url_hash) DO NOTHING" in sql
    assert "RETURNING news.id" in sql


async def test_insert_news_sets_status_rawed():
    session = FakeSession(result=1)

    await insert_news(session, _row())  # type: ignore[arg-type]

    assert _compile(session.statements[0]).params["status"] == "rawed"


async def test_insert_news_truncates_press_to_100_chars():
    session = FakeSession(result=1)

    await insert_news(session, _row("가" * 150))  # type: ignore[arg-type]

    assert _compile(session.statements[0]).params["press"] == "가" * MAX_PRESS_LENGTH


async def test_insert_news_returns_true_when_row_inserted():
    assert await insert_news(FakeSession(result=7), _row()) is True  # type: ignore[arg-type]


async def test_insert_news_returns_false_on_conflict():
    assert await insert_news(FakeSession(result=None), _row()) is False  # type: ignore[arg-type]


async def test_find_existing_original_urls_empty_input_skips_query():
    session = FakeSession()
    assert await find_existing_original_urls(session, []) == set()  # type: ignore[arg-type]
    assert session.statements == []


async def test_find_existing_hashes_empty_input_skips_query():
    session = FakeSession()
    assert await find_existing_hashes(session, iter([])) == set()  # type: ignore[arg-type]
    assert session.statements == []


async def test_find_existing_hashes_returns_set_of_rows():
    session = FakeSession(result=["h1", "h2"])
    assert await find_existing_hashes(session, ["h1", "h2", "h3"]) == {"h1", "h2"}  # type: ignore[arg-type]
