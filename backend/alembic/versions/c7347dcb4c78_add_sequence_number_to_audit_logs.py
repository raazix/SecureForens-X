"""Add sequence_number to audit_logs

Revision ID: c7347dcb4c78
Revises: 4cbe49177535
Create Date: 2026-08-28 22:05:31.035422

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c7347dcb4c78'
down_revision: Union[str, Sequence[str], None] = '4cbe49177535'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add the column (nullable initially)
    op.add_column('audit_logs', sa.Column('sequence_number', sa.Integer(), nullable=True))
    
    # 2. Create the PostgreSQL sequence explicitly
    op.execute("CREATE SEQUENCE audit_logs_sequence_number_seq")
    
    # 3. Backfill existing rows deterministically
    op.execute("""
        WITH numbered AS (
            SELECT id, row_number() OVER (ORDER BY timestamp ASC, id ASC) as row_num
            FROM audit_logs
        )
        UPDATE audit_logs
        SET sequence_number = numbered.row_num
        FROM numbered
        WHERE audit_logs.id = numbered.id
    """)
    
    # 4. Make column NOT NULL
    op.alter_column('audit_logs', 'sequence_number', nullable=False)
    
    # 5. Set sequence default for future inserts (optional, but good practice. We'll explicitly fetch it in code though)
    op.execute("ALTER TABLE audit_logs ALTER COLUMN sequence_number SET DEFAULT nextval('audit_logs_sequence_number_seq')")
    
    # 6. Update the sequence's current value to max(sequence_number) so future inserts don't collide
    op.execute("""
        SELECT setval('audit_logs_sequence_number_seq', COALESCE((SELECT MAX(sequence_number) FROM audit_logs), 1))
    """)
    
    # 7. Create the index
    op.create_index(op.f('ix_audit_logs_sequence_number'), 'audit_logs', ['sequence_number'], unique=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_audit_logs_sequence_number'), table_name='audit_logs')
    op.execute("ALTER TABLE audit_logs ALTER COLUMN sequence_number DROP DEFAULT")
    op.drop_column('audit_logs', 'sequence_number')
    op.execute("DROP SEQUENCE IF EXISTS audit_logs_sequence_number_seq")
