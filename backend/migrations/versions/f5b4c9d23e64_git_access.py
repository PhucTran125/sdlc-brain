"""git_access

Revision ID: f5b4c9d23e64
Revises: e4a3b8c12d53
Create Date: 2026-12-31 23:19:04.487922

"""
from typing import Sequence, Union

import os

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f5b4c9d23e64'
down_revision: Union[str, Sequence[str], None] = 'e4a3b8c12d53'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


DEFAULT_URLS = {'github': 'https://api.github.com', 'gitlab': 'https://gitlab.com'}
NAMES = {'github': 'GitHub', 'gitlab': 'GitLab'}
WITH_REPO = "git_host = :kind AND git_project IS NOT NULL AND git_project <> ''"


NEED_URL = (
    'Có dự án đang dùng GitLab nhưng chưa biết địa chỉ máy chủ. Đặt KB_GIT_BASE_URL (GitLab riêng '
    'của công ty, hoặc https://gitlab.com) cho bước migrate rồi chạy lại. Chưa có gì bị thay đổi.'
)


def _used(kind: str) -> bool:
    count = op.get_bind().execute(
        sa.text(f'SELECT count(*) FROM project WHERE {WITH_REPO}'), {'kind': kind}
    ).scalar()
    return bool(count)


def _move_projects(kind: str) -> None:
    if not _used(kind):
        return
    bind = op.get_bind()
    configured = os.environ.get('KB_GIT_BASE_URL')
    if kind == 'gitlab' and not configured:
        raise RuntimeError(NEED_URL)
    if kind == 'github' and _used('gitlab'):
        configured = None
    server = bind.execute(
        sa.text('INSERT INTO git_server (kind, name, base_url) VALUES (:k, :n, :u) RETURNING id'),
        {'k': kind, 'n': NAMES[kind], 'u': (configured or DEFAULT_URLS[kind]).rstrip('/')},
    ).scalar()
    bind.execute(
        sa.text(f'UPDATE project SET git_server_id = :server WHERE {WITH_REPO}'),
        {'server': server, 'kind': kind},
    )


def upgrade() -> None:
    op.create_table('git_server',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('base_url', sa.String(length=300), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('base_url')
    )
    op.create_table('git_token',
    sa.Column('account_id', sa.Integer(), nullable=False),
    sa.Column('server_id', sa.Integer(), nullable=False),
    sa.Column('token_sealed', sa.Text(), nullable=False),
    sa.Column('hint', sa.String(length=20), nullable=False),
    sa.Column('username', sa.String(length=200), nullable=False),
    sa.Column('expires_at', sa.Date(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['account_id'], ['account.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['server_id'], ['git_server.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('account_id', 'server_id')
    )
    op.add_column('project', sa.Column('git_server_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'project_git_server_id_fkey', 'project', 'git_server', ['git_server_id'], ['id']
    )
    branch = os.environ.get('KB_GIT_BASE_BRANCH') or 'main'
    op.add_column(
        'project',
        sa.Column('git_base_branch', sa.String(length=200), server_default=branch, nullable=False),
    )
    op.alter_column('project', 'git_base_branch', server_default=None)
    for kind in DEFAULT_URLS:
        _move_projects(kind)
    op.execute('UPDATE project SET git_project = NULL WHERE git_server_id IS NULL')
    op.drop_column('project', 'git_host')


def downgrade() -> None:
    op.add_column(
        'project',
        sa.Column('git_host', sa.String(length=20), server_default='none', nullable=False),
    )
    op.alter_column('project', 'git_host', server_default=None)
    op.execute(
        'UPDATE project SET git_host = s.kind FROM git_server s WHERE s.id = project.git_server_id'
    )
    op.drop_constraint('project_git_server_id_fkey', 'project', type_='foreignkey')
    op.drop_column('project', 'git_base_branch')
    op.drop_column('project', 'git_server_id')
    op.drop_table('git_token')
    op.drop_table('git_server')
