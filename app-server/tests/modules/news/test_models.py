import pytest
from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from app.modules.news.models import News, NewsStatus

NEWS_STATUSES = {"rawed", "unreviewed", "reviewed"}
table = News.__table__


def _ddl() -> str:
    return str(CreateTable(table).compile(dialect=postgresql.dialect()))


def _index(name: str):
    return next(i for i in table.indexes if i.name == name)


def test_news_status_values_are_exactly_the_three_states():
    assert {s.value for s in NewsStatus} == NEWS_STATUSES


def test_url_hash_has_unique_constraint_named_uq_news_url_hash():
    uniques = [c for c in table.constraints if isinstance(c, UniqueConstraint)]
    assert [(c.name, [col.name for col in c.columns]) for c in uniques] == [
        ("uq_news_url_hash", ["url_hash"])
    ]
    assert "CONSTRAINT uq_news_url_hash UNIQUE (url_hash)" in _ddl()


def test_url_hash_is_char_64():
    assert "url_hash CHAR(64) NOT NULL" in _ddl()


def test_status_check_constraint_allows_exactly_three_values():
    ddl = _ddl()
    assert "CHECK (status IN ('rawed', 'unreviewed', 'reviewed'))" in ddl
    assert len([c for c in table.constraints if isinstance(c, CheckConstraint)]) == 1


def test_status_check_constraint_is_named_with_convention():
    (check,) = [c for c in table.constraints if isinstance(c, CheckConstraint)]
    assert check.name == "ck_news_news_status"


def test_status_server_default_is_rawed():
    assert table.c.status.server_default.arg == "rawed"
    assert "DEFAULT 'rawed'" in _ddl()


def test_status_python_default_is_rawed():
    assert table.c.status.default.arg == NewsStatus.RAWED


def test_content_is_not_null():
    assert table.c.content.nullable is False
    assert "content TEXT NOT NULL" in _ddl()


def test_published_at_is_nullable_timestamptz():
    assert table.c.published_at.nullable is True
    assert "published_at TIMESTAMP WITH TIME ZONE," in _ddl()


@pytest.mark.parametrize(
    "column", ["title", "press", "url", "url_hash", "original_url", "status", "created_at"]
)
def test_required_columns_are_not_null(column: str):
    assert table.c[column].nullable is False


def test_press_is_varchar_100():
    assert "press VARCHAR(100) NOT NULL" in _ddl()


def test_status_index_exists():
    assert [c.name for c in _index("ix_news_status").columns] == ["status"]


def test_original_url_index_exists_and_is_not_unique():
    index = _index("ix_news_original_url")
    assert [c.name for c in index.columns] == ["original_url"]
    assert index.unique is False


def test_published_at_index_is_descending():
    index = _index("ix_news_published_at")
    sql = str(CreateIndex(index).compile(dialect=postgresql.dialect()))
    assert "published_at DESC" in sql


def test_news_has_exactly_the_expected_indexes():
    assert {i.name for i in table.indexes} == {
        "ix_news_status",
        "ix_news_original_url",
        "ix_news_published_at",
    }


def test_primary_key_is_named_pk_news():
    assert table.primary_key.name == "pk_news"
