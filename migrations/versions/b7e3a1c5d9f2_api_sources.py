"""API sources: the Pretalx addresses and their cache become generic

The tables of the Pretalx page (``pretalx_api_url``, ``pretalx_api_cache``) become ``api_source`` and ``api_cache``: an
address now says which API it is (``adapter``, ``pretalx`` for the existing rows), so other content (weather, departures)
can use the same sources. The rights of the Pretalx page that managed them are copied to ``apisources.page`` and
``apisources.manage`` (the old ones stay: the Pretalx page itself still uses them for its display texts).

Revision ID: b7e3a1c5d9f2
Revises: a6d2f8b0c4e7
Create Date: 2026-10-21
"""

import sqlalchemy as sa
from alembic import op

revision = 'b7e3a1c5d9f2'
down_revision = 'a6d2f8b0c4e7'
branch_labels = None
depends_on = None

NEW_RIGHTS = (
    ('apisources.page', 'apisources', 'View API sources page', 'displayhive.pretalx.page'),
    ('apisources.manage', 'apisources', 'Manage API sources', 'displayhive.pretalx.manage'),
)


def _create_tables():
    op.create_table(
        'api_source',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('adapter', sa.String(60), nullable=False, server_default='generic'),
        sa.Column('url', sa.Text(), nullable=False),
        sa.Column('polling_enabled', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('polling_interval', sa.Integer(), nullable=False, server_default='300'),
        sa.Column('last_success', sa.DateTime(), nullable=True),
        sa.Column('last_failure', sa.DateTime(), nullable=True),
        sa.Column('last_error', sa.Text(), nullable=True),
        sa.Column('is_valid', sa.Boolean(), nullable=True),
    )
    op.create_table(
        'api_cache',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('source_id', sa.Integer(), sa.ForeignKey('api_source.id', ondelete='CASCADE'), nullable=False),
        sa.Column('cached_json', sa.Text(), nullable=False),
        sa.Column('fetched_at', sa.DateTime(), nullable=False),
    )


def _copy_rights(connection):
    """Whoever held a Pretalx right holds the matching API sources right (groups and per-user overrides)."""
    for key, category, label, old_key in NEW_RIGHTS:
        if not connection.execute(sa.text('SELECT 1 FROM right_definition WHERE key = :k'), {'k': key}).first():
            connection.execute(sa.text('INSERT INTO right_definition (key, category, label) VALUES (:k, :c, :l)'),
                               {'k': key, 'c': category, 'l': label})
        new_id = connection.execute(sa.text('SELECT id FROM right_definition WHERE key = :k'), {'k': key}).scalar()
        old_id = connection.execute(sa.text('SELECT id FROM right_definition WHERE key = :k'), {'k': old_key}).scalar()
        if old_id is None:
            continue
        connection.execute(sa.text(
            'INSERT INTO group_right (group_id, right_id) SELECT group_id, :new FROM group_right WHERE right_id = :old '
            'AND group_id NOT IN (SELECT group_id FROM group_right WHERE right_id = :new)'), {'new': new_id, 'old': old_id})
        connection.execute(sa.text(
            'INSERT INTO user_right (user_id, right_id, value) SELECT user_id, :new, value FROM user_right WHERE right_id = :old '
            'AND user_id NOT IN (SELECT user_id FROM user_right WHERE right_id = :new)'), {'new': new_id, 'old': old_id})


def upgrade():
    connection = op.get_bind()
    tables = set(sa.inspect(connection).get_table_names())
    if 'pretalx_api_url' in tables:
        op.rename_table('pretalx_api_url', 'api_source')
        with op.batch_alter_table('api_source') as batch:
            batch.add_column(sa.Column('adapter', sa.String(60), nullable=False, server_default='generic'))
            batch.add_column(sa.Column('last_error', sa.Text(), nullable=True))
        op.execute("UPDATE api_source SET adapter = 'pretalx'")
        if 'pretalx_api_cache' in tables:
            op.rename_table('pretalx_api_cache', 'api_cache')
            with op.batch_alter_table('api_cache') as batch:
                batch.alter_column('api_url_id', new_column_name='source_id')
        else:
            op.create_table(
                'api_cache',
                sa.Column('id', sa.Integer(), primary_key=True),
                sa.Column('source_id', sa.Integer(), sa.ForeignKey('api_source.id', ondelete='CASCADE'), nullable=False),
                sa.Column('cached_json', sa.Text(), nullable=False),
                sa.Column('fetched_at', sa.DateTime(), nullable=False),
            )
    else:
        _create_tables()
    if {'right_definition', 'group_right', 'user_right'} <= tables:
        _copy_rights(connection)


def downgrade():
    with op.batch_alter_table('api_cache') as batch:
        batch.alter_column('source_id', new_column_name='api_url_id')
    op.rename_table('api_cache', 'pretalx_api_cache')
    with op.batch_alter_table('api_source') as batch:
        batch.drop_column('last_error')
        batch.drop_column('adapter')
    op.rename_table('api_source', 'pretalx_api_url')
