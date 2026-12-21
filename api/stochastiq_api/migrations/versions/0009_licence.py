"""Licence, questions métier et éditions trimestrielles

Chaque problème existant devient sa propre question métier (même nom) ; on peut ensuite regrouper
les variantes d'un même jeu de données sous une seule question.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-19 15:10:49.731547
"""

from alembic import op
import sqlalchemy as sa


revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    # SQLite reconstruit la table problems pour y ajouter la clé étrangère ; avec les clés étrangères actives,
    # la suppression de l'ancienne table remettrait à NULL studies.problem_id (ON DELETE SET NULL). On garde
    # donc les liens pour les rétablir ensuite.
    links = bind.execute(sa.text("SELECT id, problem_id FROM studies WHERE problem_id IS NOT NULL")).fetchall()
    op.create_table('licences',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('licence_id', sa.String(length=64), nullable=False),
    sa.Column('customer', sa.String(length=120), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('questions', sa.Integer(), nullable=True),
    sa.Column('issued', sa.Date(), nullable=False),
    sa.Column('expires', sa.Date(), nullable=False),
    sa.Column('raw', sa.Text(), nullable=False),
    sa.Column('installed_by', sa.Integer(), nullable=True),
    sa.Column('installed_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['installed_by'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('licence_id')
    )
    op.create_table('questions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('questions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_questions_project_id'), ['project_id'], unique=False)

    op.create_table('question_uses',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('licence_id', sa.String(length=64), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=True),
    sa.Column('question_id', sa.Integer(), nullable=True),
    sa.Column('question_name', sa.String(length=100), nullable=False),
    sa.Column('first_study_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['question_id'], ['questions.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('licence_id', 'question_id', name='uq_question_use')
    )
    with op.batch_alter_table('question_uses', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_question_uses_licence_id'), ['licence_id'], unique=False)

    with op.batch_alter_table('problems', schema=None) as batch_op:
        batch_op.add_column(sa.Column('question_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_problems_question_id'), ['question_id'], unique=False)
        batch_op.create_foreign_key('fk_problems_question_id', 'questions', ['question_id'], ['id'], ondelete='SET NULL')

    with op.batch_alter_table('studies', schema=None) as batch_op:
        batch_op.add_column(sa.Column('edition', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('question_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('question_name', sa.String(length=100), nullable=True))
        batch_op.create_index(batch_op.f('ix_studies_question_id'), ['question_id'], unique=False)
        batch_op.create_foreign_key('fk_studies_question_id', 'questions', ['question_id'], ['id'], ondelete='SET NULL')


    for study_id, problem_id in links:
        bind.execute(sa.text("UPDATE studies SET problem_id = :p WHERE id = :id"), {"p": problem_id, "id": study_id})

    # Reprise : une question par problème existant, et les études déjà gardées rattachées à la même question.
    problems = bind.execute(sa.text("SELECT id, project_id, name, created_at FROM problems ORDER BY id")).fetchall()
    for problem_id, project_id, name, created_at in problems:
        bind.execute(
            sa.text("INSERT INTO questions (project_id, name, created_at) VALUES (:p, :n, :c)"),
            {"p": project_id, "n": name, "c": created_at},
        )
        question_id = bind.execute(sa.text("SELECT max(id) FROM questions")).scalar()
        bind.execute(sa.text("UPDATE problems SET question_id = :q WHERE id = :id"), {"q": question_id, "id": problem_id})
        bind.execute(
            sa.text("UPDATE studies SET question_id = :q, question_name = :n WHERE problem_id = :id"),
            {"q": question_id, "n": name, "id": problem_id},
        )


def downgrade() -> None:
    with op.batch_alter_table('studies', schema=None) as batch_op:
        batch_op.drop_constraint('fk_studies_question_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_studies_question_id'))
        batch_op.drop_column('question_name')
        batch_op.drop_column('question_id')
        batch_op.drop_column('edition')

    with op.batch_alter_table('problems', schema=None) as batch_op:
        batch_op.drop_constraint('fk_problems_question_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_problems_question_id'))
        batch_op.drop_column('question_id')

    with op.batch_alter_table('question_uses', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_question_uses_licence_id'))

    op.drop_table('question_uses')
    with op.batch_alter_table('questions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_questions_project_id'))

    op.drop_table('questions')
    op.drop_table('licences')
