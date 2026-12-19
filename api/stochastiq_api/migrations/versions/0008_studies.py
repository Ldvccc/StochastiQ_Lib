"""Études « Go / No-Go » gardées avec leurs documents (historique par problème)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-19 14:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'studies',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('project_id', sa.Integer(), nullable=False),
        sa.Column('problem_id', sa.Integer(), nullable=True),
        sa.Column('problem_name', sa.String(length=100), nullable=False),
        sa.Column('n_qubits', sa.Integer(), nullable=False),
        sa.Column('study_id', sa.String(length=40), nullable=False),
        sa.Column('verdict', sa.String(length=20), nullable=False),
        sa.Column('verdict_text', sa.String(length=200), nullable=False),
        sa.Column('client', sa.String(length=80), nullable=True),
        sa.Column('machines', sa.JSON(), nullable=False),
        sa.Column('base_rows', sa.Integer(), nullable=True),
        sa.Column('summary_html', sa.Text(), nullable=False),
        sa.Column('report_html', sa.Text(), nullable=False),
        sa.Column('model', sa.JSON(), nullable=True),
        sa.Column('study', sa.JSON(), nullable=False),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['problem_id'], ['problems.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('studies', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_studies_project_id'), ['project_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_studies_problem_id'), ['problem_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('studies', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_studies_problem_id'))
        batch_op.drop_index(batch_op.f('ix_studies_project_id'))
    op.drop_table('studies')
