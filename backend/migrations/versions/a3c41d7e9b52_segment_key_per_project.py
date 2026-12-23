"""segment key per project

Revision ID: a3c41d7e9b52
Revises: f8cc874cd733
Create Date: 2026-12-22 10:30:00

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a3c41d7e9b52'
down_revision: Union[str, Sequence[str], None] = 'f8cc874cd733'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint('raw_segment_pkey', 'raw_segment', type_='primary')
    op.create_primary_key('raw_segment_pkey', 'raw_segment', ['project_id', 'id'])


def downgrade() -> None:
    """Downgrade schema. Fails while two projects share a segment id."""
    op.drop_constraint('raw_segment_pkey', 'raw_segment', type_='primary')
    op.create_primary_key('raw_segment_pkey', 'raw_segment', ['id'])
