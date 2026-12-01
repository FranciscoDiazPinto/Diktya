"""Associate coverage plans and operational scopes with a fair."""
import sqlalchemy as sa
from alembic import op

revision = "029_fair_layouts"
down_revision = "028_fair_catalog_sync"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "monitoring_fairs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("site_id", sa.String(160), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("ap_ids", sa.JSON(), nullable=False),
        sa.UniqueConstraint("site_id", "name", name="uq_monitoring_fair_site_name"),
    )
    with op.batch_alter_table("monitoring_plans") as batch:
        batch.add_column(sa.Column("fair_id", sa.Integer()))
        batch.create_foreign_key("fk_plan_fair", "monitoring_fairs", ["fair_id"], ["id"])
        batch.create_index("ix_monitoring_plans_fair_id", ["fair_id"])
    with op.batch_alter_table("monitoring_placements") as batch:
        batch.add_column(sa.Column("layout_group", sa.Integer(), nullable=False, server_default="0"))
        batch.drop_constraint("uq_monitoring_placement_device", type_="unique")
        batch.create_unique_constraint("uq_monitoring_placement_group_device", ["layout_group", "device_id"])
    with op.batch_alter_table("wifi_scopes") as batch:
        batch.add_column(sa.Column("fair_layout_id", sa.Integer()))
        batch.create_foreign_key("fk_scope_fair", "monitoring_fairs", ["fair_layout_id"], ["id"])
        batch.create_unique_constraint("uq_scope_fair", ["fair_layout_id"])


def downgrade():
    # The old schema can retain only the original general placements.
    op.execute(sa.text("DELETE FROM monitoring_placements WHERE layout_group <> 0"))
    with op.batch_alter_table("wifi_scopes") as batch:
        batch.drop_constraint("uq_scope_fair", type_="unique")
        batch.drop_constraint("fk_scope_fair", type_="foreignkey")
        batch.drop_column("fair_layout_id")
    with op.batch_alter_table("monitoring_placements") as batch:
        batch.drop_constraint("uq_monitoring_placement_group_device", type_="unique")
        batch.create_unique_constraint("uq_monitoring_placement_device", ["device_id"])
        batch.drop_column("layout_group")
    with op.batch_alter_table("monitoring_plans") as batch:
        batch.drop_index("ix_monitoring_plans_fair_id")
        batch.drop_constraint("fk_plan_fair", type_="foreignkey")
        batch.drop_column("fair_id")
    op.drop_table("monitoring_fairs")
