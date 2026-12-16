"""Problèmes importés d'échantillons : distribution de la partie de test mise de côté

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-15 08:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('problems', schema=None) as batch_op:
        batch_op.add_column(sa.Column('holdout_probabilities', sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('problems', schema=None) as batch_op:
        batch_op.drop_column('holdout_probabilities')
