"""Persist the baseline and review queue for each fair."""
from alembic import op
import sqlalchemy as sa

revision = '028_fair_catalog_sync'
down_revision = '027_vlan_batch_reservation'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('wifi_scopes', sa.Column('catalog_sync', sa.JSON(none_as_null=True)))


def downgrade():
    with op.batch_alter_table('wifi_scopes') as batch:
        batch.drop_column('catalog_sync')
