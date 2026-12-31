"""merge_in_app

Revision ID: a6c5dae34f75
Revises: f5b4c9d23e64
Create Date: 2026-12-31 23:23:57.164367

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a6c5dae34f75'
down_revision: Union[str, Sequence[str], None] = 'f5b4c9d23e64'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('submission', sa.Column('mr_sha', sa.String(length=64), nullable=True))
    op.add_column('submission', sa.Column('mr_error', sa.Text(), nullable=True))
    op.add_column('submission', sa.Column('merged_by_id', sa.Integer(), nullable=True))
    op.add_column('submission', sa.Column('merged_at', sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key(
        'submission_merged_by_id_fkey', 'submission', 'account', ['merged_by_id'], ['id']
    )


def downgrade() -> None:
    op.execute("UPDATE submission SET status = 'warned' WHERE status = 'mr_opening'")
    op.drop_constraint('submission_merged_by_id_fkey', 'submission', type_='foreignkey')
    op.drop_column('submission', 'merged_at')
    op.drop_column('submission', 'merged_by_id')
    op.drop_column('submission', 'mr_error')
    op.drop_column('submission', 'mr_sha')
