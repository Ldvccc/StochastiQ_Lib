"""Base de benchmarks (colonnes typées, calibration, idempotence)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-06 10:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None

INDEXED = ['ansatz_fingerprint', 'backend', 'mode', 'n_qubits', 'problem_family', 'project_id', 'repetition_group', 'run_id', 'source']


def upgrade() -> None:
    op.create_table('benchmark_runs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('key', sa.String(length=120), nullable=False),
    sa.Column('source', sa.String(length=10), nullable=False),
    sa.Column('run_id', sa.Integer(), nullable=True),
    sa.Column('project_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('ansatz', sa.String(length=120), nullable=False),
    sa.Column('ansatz_fingerprint', sa.String(length=80), nullable=False),
    sa.Column('loss', sa.String(length=10), nullable=True),
    sa.Column('optimizer', sa.String(length=10), nullable=True),
    sa.Column('layers', sa.Integer(), nullable=False),
    sa.Column('n_qubits', sa.Integer(), nullable=False),
    sa.Column('shots', sa.Integer(), nullable=True),
    sa.Column('seed', sa.Integer(), nullable=True),
    sa.Column('hyperparams', sa.JSON(), nullable=False),
    sa.Column('problem_family', sa.String(length=40), nullable=True),
    sa.Column('problem_entropy', sa.Float(), nullable=True),
    sa.Column('problem_mean_mi', sa.Float(), nullable=True),
    sa.Column('problem_max_mi', sa.Float(), nullable=True),
    sa.Column('problem_support', sa.Float(), nullable=True),
    sa.Column('problem_max_probability', sa.Float(), nullable=True),
    sa.Column('mode', sa.String(length=10), nullable=False),
    sa.Column('backend', sa.String(length=80), nullable=False),
    sa.Column('calibration', sa.JSON(), nullable=True),
    sa.Column('calibration_source', sa.String(length=10), nullable=True),
    sa.Column('repetition_group', sa.String(length=80), nullable=True),
    sa.Column('fidelity', sa.Float(), nullable=True),
    sa.Column('tvd', sa.Float(), nullable=False),
    sa.Column('kl', sa.Float(), nullable=True),
    sa.Column('hellinger', sa.Float(), nullable=True),
    sa.Column('best_classical_tvd', sa.Float(), nullable=True),
    sa.Column('wall_time_s', sa.Float(), nullable=True),
    sa.Column('qpu_time_s', sa.Float(), nullable=True),
    sa.Column('n1q_transpiled', sa.Integer(), nullable=True),
    sa.Column('n2q_transpiled', sa.Integer(), nullable=True),
    sa.Column('depth_transpiled', sa.Integer(), nullable=True),
    sa.Column('library_version', sa.String(length=20), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['run_id'], ['runs.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('key')
    )
    with op.batch_alter_table('benchmark_runs', schema=None) as batch_op:
        for column in INDEXED:
            batch_op.create_index(batch_op.f(f'ix_benchmark_runs_{column}'), [column], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('benchmark_runs', schema=None) as batch_op:
        for column in reversed(INDEXED):
            batch_op.drop_index(batch_op.f(f'ix_benchmark_runs_{column}'))
    op.drop_table('benchmark_runs')
