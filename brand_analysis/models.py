"""brand_analysis database models.

Persists asynchronous brand analysis jobs and their resulting markdown reports.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import String, Text, JSON, DateTime, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from db.dao.base_models import Base, TimestampMixin


class BrandAnalysisJob(Base, TimestampMixin):
    """A submitted brand analysis job.

    Stores the original "brand DNA" text, chosen web search provider, extracted brands,
    and overall job status.
    """

    __tablename__ = "brand_analysis_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Caller context (optional if auth not available)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)

    # Input
    brand_dna_text: Mapped[str] = mapped_column(Text, nullable=False)
    locale: Mapped[str] = mapped_column(String(16), default="en-US")
    industry: Mapped[str] = mapped_column(String(64), default="fashion")

    # Web search selection
    web_provider: Mapped[str] = mapped_column(String(32), default="tavily")
    web_provider_config: Mapped[dict] = mapped_column(JSON, default=dict)

    # Extraction result
    extracted_brands: Mapped[list] = mapped_column(JSON, default=list)
    requested_brands: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # Job status
    status: Mapped[str] = mapped_column(String(24), default="queued", index=True)  # queued|running|completed|failed
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)

    # Error
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Idempotency
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)


class BrandAnalysisReport(Base, TimestampMixin):
    """The final report for a job (markdown + structured JSON)."""

    __tablename__ = "brand_analysis_reports"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)

    # Result
    report_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    brands_payload: Mapped[dict] = mapped_column(JSON, default=dict)

    # Metadata
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    model_info: Mapped[dict] = mapped_column(JSON, default=dict)
    citations: Mapped[list] = mapped_column(JSON, default=list)
