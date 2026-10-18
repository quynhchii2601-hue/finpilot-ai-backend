"""Create the initial financial transaction table."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "transactions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Numeric(20, 4), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("kind", sa.String(7), nullable=False),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_transactions_positive_amount"),
        sa.CheckConstraint("kind IN ('income', 'expense')", name="ck_transactions_kind"),
        sa.CheckConstraint("length(currency) = 3", name="ck_transactions_currency_length"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_transactions_created_at_id", "transactions", ["created_at", "id"])


def downgrade() -> None:
    op.drop_index("ix_transactions_created_at_id", table_name="transactions")
    op.drop_table("transactions")
