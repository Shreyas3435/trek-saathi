"""map location fields

Adds optional, nullable coordinate columns for the trekking map:

  destinations: latitude, longitude, location_label, location_source
  treks:        start_latitude, start_longitude, start_point_label, start_point_note

Additive and nullable only, with no server defaults, so existing rows are not
rewritten and the migration is safe to run against the live database on deploy.
No coordinate data is seeded here; organisers and admins enter the points.

Revision ID: f241a8eee578
Revises: 9c2a7e4b1d38
Create Date: 2026-12-23 12:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f241a8eee578"
down_revision: Union[str, None] = "9c2a7e4b1d38"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("destinations", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("destinations", sa.Column("longitude", sa.Float(), nullable=True))
    op.add_column("destinations", sa.Column("location_label", sa.String(), nullable=True))
    op.add_column("destinations", sa.Column("location_source", sa.String(), nullable=True))
    op.add_column("treks", sa.Column("start_latitude", sa.Float(), nullable=True))
    op.add_column("treks", sa.Column("start_longitude", sa.Float(), nullable=True))
    op.add_column("treks", sa.Column("start_point_label", sa.String(), nullable=True))
    op.add_column("treks", sa.Column("start_point_note", sa.Text(), nullable=True))


def downgrade() -> None:
    # Drops the eight columns, losing whatever was entered in them. All other
    # tables and columns are left exactly as they were.
    op.drop_column("treks", "start_point_note")
    op.drop_column("treks", "start_point_label")
    op.drop_column("treks", "start_longitude")
    op.drop_column("treks", "start_latitude")
    op.drop_column("destinations", "location_source")
    op.drop_column("destinations", "location_label")
    op.drop_column("destinations", "longitude")
    op.drop_column("destinations", "latitude")
