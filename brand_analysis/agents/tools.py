"""Domain-specific tools for the brand_analysis agent.

All tools use async DB access via get_async_session() and DAOs.
"""

from __future__ import annotations

import json
import uuid
from typing import Optional

from langchain_core.tools import tool

from logger.config import logger
from db.session import get_async_session

from brand_analysis.dao import BrandAnalysisJobDAO, BrandAnalysisReportDAO


@tool
async def brand_analysis_get_job(job_id: str) -> str:
    """Fetch a brand analysis job by id."""
    try:
        jid = uuid.UUID(job_id)
    except Exception:
        return "Invalid job_id format."

    try:
        async with get_async_session() as session:
            dao = BrandAnalysisJobDAO(session)
            job = await dao.get(jid)
            payload = {
                "id": str(job.id),
                "status": job.status,
                "progress_pct": job.progress_pct,
                "extracted_brands": job.extracted_brands,
                "web_provider": job.web_provider,
                "created_at": job.created_at.isoformat() if job.created_at else None,
            }
            return json.dumps(payload, ensure_ascii=False)
    except Exception as e:
        logger.error(f"brand_analysis_get_job failed: {e}")
        return f"Error fetching job: {str(e)}"


@tool
async def brand_analysis_list_recent_jobs(limit: int = 10, status: Optional[str] = None) -> str:
    """List recent jobs, optionally filtered by status."""
    try:
        limit = max(1, min(50, int(limit)))
    except Exception:
        limit = 10

    try:
        async with get_async_session() as session:
            dao = BrandAnalysisJobDAO(session)
            filters = {}
            if status:
                filters["status"] = status
            jobs = await dao.filter(filters) if filters else await dao.list()
            jobs = sorted(jobs, key=lambda j: j.created_at, reverse=True)[:limit]
            payload = [
                {
                    "id": str(j.id),
                    "status": j.status,
                    "progress_pct": j.progress_pct,
                    "brands": (j.extracted_brands or [])[:8],
                }
                for j in jobs
            ]
            return json.dumps(payload, ensure_ascii=False)
    except Exception as e:
        logger.error(f"brand_analysis_list_recent_jobs failed: {e}")
        return f"Error listing jobs: {str(e)}"


@tool
async def brand_analysis_get_report(job_id: str) -> str:
    """Fetch a report markdown for a given job_id (if exists)."""
    try:
        jid = uuid.UUID(job_id)
    except Exception:
        return "Invalid job_id format."

    try:
        async with get_async_session() as session:
            dao = BrandAnalysisReportDAO(session)
            reps = await dao.filter({"job_id": jid})
            if not reps:
                return "No report found for this job yet."
            rep = reps[0]
            return rep.report_markdown
    except Exception as e:
        logger.error(f"brand_analysis_get_report failed: {e}")
        return f"Error fetching report: {str(e)}"


def get_brand_analysis_tools():
    return [brand_analysis_get_job, brand_analysis_list_recent_jobs, brand_analysis_get_report]
