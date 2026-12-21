"""Activation des questions métier et empreinte des données importées

Une question est désormais comptée quand le client l'active (et non plus à sa première étude) :
la colonne de date change de nom. Les problèmes importés gardent l'empreinte de leur fichier.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-21 09:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('question_uses', schema=None) as batch_op:
        batch_op.alter_column('first_study_at', new_column_name='activated_at')
    # Simple ajout de colonne (sans clé étrangère) : SQLite ne reconstruit pas la table problems.
    with op.batch_alter_table('problems', schema=None) as batch_op:
        batch_op.add_column(sa.Column('data_hash', sa.String(length=64), nullable=True))
        batch_op.create_index(batch_op.f('ix_problems_data_hash'), ['data_hash'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('problems', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_problems_data_hash'))
        batch_op.drop_column('data_hash')
    with op.batch_alter_table('question_uses', schema=None) as batch_op:
        batch_op.alter_column('activated_at', new_column_name='first_study_at')
