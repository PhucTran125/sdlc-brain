"""ownership

Revision ID: d3f2a7b01c42
Revises: c2e1f6a90b31
Create Date: 2026-12-31 23:06:14.857135

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd3f2a7b01c42'
down_revision: Union[str, Sequence[str], None] = 'c2e1f6a90b31'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


COLUMNS = (
    ('submission', 'created_by_id'),
    ('raw_item', 'uploaded_by_id'),
    ('audit_event', 'actor_id'),
)


def upgrade() -> None:
    for table, column in COLUMNS:
        op.add_column(table, sa.Column(column, sa.Integer(), nullable=True))
        op.create_foreign_key(f'{table}_{column}_fkey', table, 'account', [column], ['id'])


def downgrade() -> None:
    for table, column in COLUMNS:
        op.drop_constraint(f'{table}_{column}_fkey', table, type_='foreignkey')
        op.drop_column(table, column)
