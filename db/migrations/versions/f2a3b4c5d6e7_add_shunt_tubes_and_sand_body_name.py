"""Add "Shunt Tubes Used" to completion_interval and "Sand body name" to sand_body.

Shunt Tubes Used is an optional Yes/No answer under Liners and Screens, so it
is a nullable BOOLEAN like the other Boolean parameters. Sand body name is an
optional free-text name (at most 60 characters, enforced by the API) so the
same sand body can carry the same name across completion intervals,
laterals, and wells. Both are nullable like every dictionary-driven column.

Written by hand, following e1f2a3b4c5d6: no Postgres was available to
autogenerate against. The columns match db/generated exactly.

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
Create Date: 2026-12-01 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f2a3b4c5d6e7"
down_revision: Union[str, Sequence[str], None] = "e1f2a3b4c5d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("completion_interval", sa.Column(
        "shunt_tubes_used", sa.Boolean(), nullable=True, comment="Shunt Tubes Used",
    ))
    op.add_column("sand_body", sa.Column(
        "sand_body_name", sa.Text(), nullable=True, comment="Sand body name",
    ))


def downgrade() -> None:
    op.drop_column("sand_body", "sand_body_name")
    op.drop_column("completion_interval", "shunt_tubes_used")
