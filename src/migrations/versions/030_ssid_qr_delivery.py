"""Store temporary encrypted credentials for verified SSID deliveries."""

import sqlalchemy as sa
from alembic import op

revision = "030_ssid_qr_delivery"
down_revision = "029_fair_layouts"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("ssid_plans", sa.Column("delivery_payload", sa.LargeBinary()))
    op.add_column("ssid_plans", sa.Column("delivery_status", sa.String(16)))
    op.add_column("ssid_plans", sa.Column("delivery_expires_at", sa.DateTime(timezone=True)))


def downgrade():
    with op.batch_alter_table("ssid_plans") as batch:
        batch.drop_column("delivery_expires_at")
        batch.drop_column("delivery_status")
        batch.drop_column("delivery_payload")
