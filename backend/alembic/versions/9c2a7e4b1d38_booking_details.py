"""booking details

Adds a single new table, booking_details, that extends a booking with the
trekker-entered participant list and emergency contact. Additive and nullable
only: no existing table or column is touched, so existing rows are untouched
and the migration is safe to run against the live database on deploy.

The foreign key uses ON DELETE CASCADE so that, even if an older application
version is still running during a rolling deploy, deleting a booking (or trek)
cannot fail on an orphaned detail row.

Revision ID: 9c2a7e4b1d38
Revises: 075d87c61eab
Create Date: 2026-12-23 11:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "9c2a7e4b1d38"
down_revision: Union[str, None] = "075d87c61eab"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "booking_details",
        sa.Column("booking_id", sa.String(), nullable=False),
        sa.Column("participants", sa.JSON(), nullable=True),
        sa.Column("emergency_contact_name", sa.String(), nullable=True),
        sa.Column("emergency_contact_phone", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["booking_id"], ["bookings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("booking_id"),
    )


def downgrade() -> None:
    # Drops the table, which removes everything trekkers entered here. The base
    # bookings table and all other tables are left exactly as they were.
    op.drop_table("booking_details")
