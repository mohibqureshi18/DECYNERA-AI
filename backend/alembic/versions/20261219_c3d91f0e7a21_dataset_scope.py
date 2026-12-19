"""dataset scope: upload file hash, model run dataset

Revision ID: c3d91f0e7a21
Revises: a67435b3e9c9
Create Date: 2026-12-19 15:40:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3d91f0e7a21'
down_revision: Union[str, Sequence[str], None] = 'a67435b3e9c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('data_uploads', sa.Column('file_sha256', sa.String(length=64), nullable=True))
    op.create_index(op.f('ix_data_uploads_file_sha256'), 'data_uploads', ['file_sha256'], unique=False)
    with op.batch_alter_table('model_runs') as batch:
        batch.add_column(sa.Column('upload_id', sa.Uuid(), nullable=True))
        batch.add_column(sa.Column('dataset_name', sa.String(length=255), nullable=True))
        batch.create_foreign_key('fk_model_runs_upload_id_data_uploads', 'data_uploads',
                                 ['upload_id'], ['upload_id'], ondelete='SET NULL')


def downgrade() -> None:
    with op.batch_alter_table('model_runs') as batch:
        batch.drop_constraint('fk_model_runs_upload_id_data_uploads', type_='foreignkey')
        batch.drop_column('dataset_name')
        batch.drop_column('upload_id')
    op.drop_index(op.f('ix_data_uploads_file_sha256'), table_name='data_uploads')
    op.drop_column('data_uploads', 'file_sha256')
