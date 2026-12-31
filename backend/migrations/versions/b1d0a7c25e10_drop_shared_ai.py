"""bỏ AI chung: cấu hình, khóa và cache

Revision ID: b1d0a7c25e10
Revises: a3c41d7e9b52
Create Date: 2026-12-31 22:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'b1d0a7c25e10'
down_revision: Union[str, Sequence[str], None] = 'a3c41d7e9b52'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table('llm_cache')
    op.drop_table('llm_setting')
    op.drop_table('llm_profile')
    op.execute("DELETE FROM job WHERE kind = 'qualify' AND status = 'queued'")


def downgrade() -> None:
    op.create_table('llm_profile',
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('adapter', sa.String(length=30), nullable=False),
    sa.Column('model', sa.String(length=200), nullable=False),
    sa.Column('base_url', sa.String(length=500), nullable=True),
    sa.Column('api_key_sealed', sa.Text(), nullable=True),
    sa.Column('key_hint', sa.String(length=20), nullable=True),
    sa.Column('api_key_env', sa.String(length=100), nullable=True),
    sa.Column('data_leaves_premises', sa.Boolean(), nullable=False),
    sa.Column('refusal_fallback', sa.Boolean(), nullable=False),
    sa.Column('structured_output', sa.String(length=20), nullable=False),
    sa.Column('prompt_cache', sa.String(length=20), nullable=False),
    sa.Column('context_tokens', sa.Integer(), nullable=False),
    sa.Column('vision', sa.Boolean(), nullable=False),
    sa.Column('sampling_params', sa.Boolean(), nullable=False),
    sa.Column('max_concurrency', sa.Integer(), nullable=False),
    sa.Column('timeout_s', sa.Float(), nullable=False),
    sa.Column('input_per_mtok', sa.Float(), nullable=False),
    sa.Column('output_per_mtok', sa.Float(), nullable=False),
    sa.Column('cache_read_per_mtok', sa.Float(), nullable=False),
    sa.Column('cache_write_per_mtok', sa.Float(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('name')
    )
    op.create_table('llm_setting',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('extractor', sa.String(length=100), nullable=True),
    sa.Column('guard_llm', sa.String(length=100), nullable=True),
    sa.Column('light', sa.String(length=100), nullable=True),
    sa.Column('local_only', sa.Boolean(), nullable=False),
    sa.Column('updated_by', sa.String(length=200), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('llm_cache',
    sa.Column('key', sa.String(length=64), nullable=False),
    sa.Column('response', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('key')
    )
