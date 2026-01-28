"""Pydantic schemas for brand_analysis."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class BrandAnalysisJobCreate(BaseModel):
    brand_dna_text: str = Field(..., min_length=20, description="Unstructured brand DNA text")
    requested_brands: Optional[list[str]] = Field(default=None, description="Optional explicit brand list")
    locale: str = Field(default="en-US")
    industry: str = Field(default="fashion")
    web_provider: str = Field(default="tavily", description="tavily|serper|custom")
    web_provider_config: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class BrandAnalysisJobUpdate(BaseModel):
    status: Optional[str] = None
    progress_pct: Optional[int] = Field(default=None, ge=0, le=100)
    extracted_brands: Optional[list[str]] = None
    error_message: Optional[str] = None


class BrandAnalysisJobResponse(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    status: str
    progress_pct: int
    brand_dna_text: str
    locale: str
    industry: str
    web_provider: str
    web_provider_config: dict[str, Any]
    extracted_brands: list[str]
    requested_brands: Optional[list[str]] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BrandAnalysisReportResponse(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    report_markdown: str
    brands_payload: dict[str, Any]
    generated_at: datetime
    citations: list[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BrandAnalysisSubmitResponse(BaseModel):
    job: BrandAnalysisJobResponse
    workflow_id: str


class BrandAnalysisHealthResponse(BaseModel):
    status: str
    agent: dict[str, Any]
