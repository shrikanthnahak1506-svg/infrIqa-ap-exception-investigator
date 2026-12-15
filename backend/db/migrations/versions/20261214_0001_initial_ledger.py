"""Create the InfrIQa AP-investigation ledger.

Revision ID: 20261214_0001
Revises:
Create Date: 2026-12-14
"""

from __future__ import annotations

from alembic import op

from app.db.database import drop_audit_immutability, install_audit_immutability
from app.db.models import Base

revision = "20261214_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    install_audit_immutability(bind)


def downgrade() -> None:
    bind = op.get_bind()
    drop_audit_immutability(bind)
    Base.metadata.drop_all(bind=bind)
