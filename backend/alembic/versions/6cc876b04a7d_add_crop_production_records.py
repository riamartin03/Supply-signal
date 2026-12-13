
"""add crop production records"""
from alembic import op
import sqlalchemy as sa

revision = '6cc876b04a7d'
down_revision = '0001_initial_schema'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'crop_production_records',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column(
            'dataset_id',
            sa.Integer(),
            sa.ForeignKey('datasets.id'),
            nullable=True
        ),
        sa.Column('state', sa.String(100), nullable=False),
        sa.Column('district', sa.String(100), nullable=False),
        sa.Column('crop', sa.String(120), nullable=False),
        sa.Column('season', sa.String(50), nullable=False),
        sa.Column('area', sa.Float(), nullable=True),
        sa.Column('production', sa.Float(), nullable=True),
        sa.Column('yield_value', sa.Float(), nullable=True),
        sa.Column('original_payload', sa.JSON(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.func.now()
        )
    )

    op.create_index(
        'ix_crop_production_records_state',
        'crop_production_records',
        ['state']
    )
    op.create_index(
        'ix_crop_production_records_district',
        'crop_production_records',
        ['district']
    )
    op.create_index(
        'ix_crop_production_records_crop',
        'crop_production_records',
        ['crop']
    )


def downgrade():
    op.drop_index(
        'ix_crop_production_records_crop',
        table_name='crop_production_records'
    )
    op.drop_index(
        'ix_crop_production_records_district',
        table_name='crop_production_records'
    )
    op.drop_index(
        'ix_crop_production_records_state',
        table_name='crop_production_records'
    )
    op.drop_table('crop_production_records')
