"""Schema 1.0.0: add P10 UCS and Shmin gradient, make schema_version text.

Version 1.0.0 asks for Core Derived P10 Rock UCS and Shmin gradient where
version 0 asked for Core Derived Min Rock UCS and Frac gradient. These are
different measurements, so the new columns are added beside the old ones
(kept for version 0 records) rather than renaming them.

well.schema_version becomes text to hold "1.0.0"; version 0 records keep "0".
Its server default is dropped so every record states its version.

Written by hand: no Postgres was available to autogenerate against, and
autogenerate cannot express the type conversion.

Revision ID: a3b4c5d6e7f8
Revises: f2a3b4c5d6e7
Create Date: 2026-12-02 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a3b4c5d6e7f8"
down_revision: Union[str, Sequence[str], None] = "f2a3b4c5d6e7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("sand_body", sa.Column(
        "core_derived_p10_rock_ucs", sa.Numeric(), nullable=True, comment="Core Derived P10 Rock UCS",
    ))
    op.add_column("sand_body", sa.Column(
        "core_derived_p10_rock_ucs_unit", sa.Text(), nullable=True, comment="Unit for Core Derived P10 Rock UCS",
    ))
    op.add_column("sand_body", sa.Column(
        "shmin_gradient", sa.Numeric(), nullable=True, comment="Shmin gradient",
    ))
    op.add_column("sand_body", sa.Column(
        "shmin_gradient_unit", sa.Text(), nullable=True, comment="Unit for Shmin gradient",
    ))
    op.alter_column("well", "schema_version", existing_type=sa.Integer(), existing_nullable=False,
                    server_default=None)
    op.alter_column("well", "schema_version", existing_type=sa.Integer(), type_=sa.Text(), existing_nullable=False,
                    postgresql_using="CASE schema_version WHEN 1 THEN '1.0.0' ELSE schema_version::text END")


def downgrade() -> None:
    # The integer column has no "1.0.0"; 1 stands for it (the upgrade maps it back).
    op.alter_column("well", "schema_version", existing_type=sa.Text(), type_=sa.Integer(), existing_nullable=False,
                    postgresql_using="CASE schema_version WHEN '1.0.0' THEN 1 ELSE schema_version::integer END")
    op.alter_column("well", "schema_version", existing_type=sa.Integer(), existing_nullable=False,
                    server_default="0")
    op.drop_column("sand_body", "shmin_gradient_unit")
    op.drop_column("sand_body", "shmin_gradient")
    op.drop_column("sand_body", "core_derived_p10_rock_ucs_unit")
    op.drop_column("sand_body", "core_derived_p10_rock_ucs")
