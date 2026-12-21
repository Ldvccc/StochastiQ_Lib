"""Exemples livrés : seuls eux échappent à la licence

Jusqu'ici, toute distribution de référence était gratuite ; un client pouvait donc obtenir verdict et rapport
en décrivant ses données par une forme de référence. Désormais seuls les exemples livrés avec l'application
(colonne ``example``) sont ouverts sans activation. Les études de cas déjà créées par la démonstration
(« Case study: … ») restent des exemples.

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-21 14:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = '0011'
down_revision = '0010'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ALTER TABLE simple (hors mode batch) : sous SQLite, le mode batch reconstruirait la table problems, et la
    # suppression de l'ancienne table remettrait à NULL le lien des études gardées (ON DELETE SET NULL).
    op.add_column('problems', sa.Column('example', sa.Boolean(), server_default=sa.false(), nullable=False))
    op.execute("UPDATE problems SET example = true WHERE origin = 'reference' AND name LIKE 'Case study:%'")


def downgrade() -> None:
    with op.batch_alter_table('problems', schema=None) as batch_op:
        batch_op.drop_column('example')
