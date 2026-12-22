"""titoli della rassegna

Revision ID: 3117d49b478e
Revises: 3d9b0e7f52c1
Create Date: 2026-12-22 15:48:42.729482

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3117d49b478e"
down_revision: str | Sequence[str] | None = "3d9b0e7f52c1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "digest_headlines",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("topic", sa.Text(), nullable=False),
        sa.Column("source_name", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_digest_headlines_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_digest_headlines")),
        sa.UniqueConstraint(
            "user_id", "day", "position", name=op.f("uq_digest_headlines_user_id_day_position")
        ),
        sa.UniqueConstraint("user_id", "url", name=op.f("uq_digest_headlines_user_id_url")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("digest_headlines")
