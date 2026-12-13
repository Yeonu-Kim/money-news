"""news 테이블 생성

Revision ID: 0001
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "news",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("press", sa.String(length=100), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("url_hash", sa.CHAR(length=64), nullable=False),
        sa.Column("original_url", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "rawed",
                "unreviewed",
                "reviewed",
                name="news_status",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            server_default="rawed",
            nullable=False,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_news")),
        sa.UniqueConstraint("url_hash", name=op.f("uq_news_url_hash")),
    )
    op.create_index(op.f("ix_news_status"), "news", ["status"])
    op.create_index(op.f("ix_news_original_url"), "news", ["original_url"])
    op.create_index("ix_news_published_at", "news", [sa.text("published_at DESC")])


def downgrade() -> None:
    op.drop_index("ix_news_published_at", table_name="news")
    op.drop_index(op.f("ix_news_original_url"), table_name="news")
    op.drop_index(op.f("ix_news_status"), table_name="news")
    op.drop_table("news")
