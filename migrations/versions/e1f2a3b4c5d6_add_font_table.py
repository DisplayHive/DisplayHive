"""add font table for user-uploaded webfonts

Adds the ``font`` table for uploaded custom fonts. The files live under
DATA_DIR/fonts (application/core/paths.py); ``filename`` is the
server-generated stored name and is unique, so a DB row always maps to exactly
one file and /fonts/<filename> can look it up unambiguously.

Revision ID: e1f2a3b4c5d6
Revises: b7e3a1c5d9f2
Create Date: 2026-12-31
"""

import sqlalchemy as sa
from alembic import op

revision = 'e1f2a3b4c5d6'
down_revision = 'b7e3a1c5d9f2'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'font',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('uuid', sa.String(length=36), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('original_filename', sa.String(length=255), nullable=True),
        sa.Column('format', sa.String(length=20), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_font_uuid', 'font', ['uuid'], unique=True)
    op.create_index('ix_font_filename', 'font', ['filename'], unique=True)


def downgrade():
    op.drop_index('ix_font_filename', table_name='font')
    op.drop_index('ix_font_uuid', table_name='font')
    op.drop_table('font')
