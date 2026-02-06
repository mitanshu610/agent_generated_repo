# =============================================================================
# utils/sqlalchemy.py
# =============================================================================
"""
SQLAlchemy base model and mixins.

All models MUST extend Base and EpochTimestampMixin.
Timestamps are stored as Unix epoch integers (NOT datetime objects).
"""
import time

from sqlalchemy import Column, BigInteger
from sqlalchemy.orm import declarative_base, declarative_mixin, Mapped


# =============================================================================
# Declarative Base
# =============================================================================

Base = declarative_base()


# =============================================================================
# Epoch Timestamp Mixin
# =============================================================================

@declarative_mixin
class EpochTimestampMixin:
    """
    Mixin to store timestamps as Unix epoch integers.

    MANDATORY for all models - no datetime objects in DB.

    Provides:
        created_at: int - Unix epoch seconds when record was created
        updated_at: int - Unix epoch seconds when record was last updated
    """

    created_at: Mapped[int] = Column(
        BigInteger,
        default=lambda: int(time.time()),
        nullable=False,
        index=True,
    )

    updated_at: Mapped[int] = Column(
        BigInteger,
        default=lambda: int(time.time()),
        onupdate=lambda: int(time.time()),
        nullable=False,
    )
