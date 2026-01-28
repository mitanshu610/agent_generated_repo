"""brand_analysis views.

Endpoints:
- POST /brand-analysis/jobs (submit)
- GET /brand-analysis/jobs/{job_id}
- GET /brand-analysis/jobs/{job_id}/report
- GET /brand-analysis/health
"""

import uuid

from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from db.session import get_session
from logger.config import logger

from authcore.dependencies import get_current_user
from authcore.models import User

from utils.temporal.temporal_client import get_temporal_client

from brand_analysis.dao import BrandAnalysisJobDAO, BrandAnalysisReportDAO
from brand_analysis.schemas import (
    BrandAnalysisJobCreate,
    BrandAnalysisJobResponse,
    BrandAnalysisReportResponse,
    BrandAnalysisSubmitResponse,
    BrandAnalysisHealthResponse,
)
from brand_analysis.services import BrandAnalysisService
from brand_analysis.temporal.workflows import BrandAnalysisWorkflow
from brand_analysis.temporal.worker import TASK_QUEUE
from brand_analysis.agents.web_search_agent import check_brand_analysis_agent_health


class BrandAnalysisViews:
    @staticmethod
    async def submit_job(
        data: BrandAnalysisJobCreate,
        current_user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_session),
    ) -> BrandAnalysisSubmitResponse:
        svc = BrandAnalysisService(BrandAnalysisJobDAO(session), BrandAnalysisReportDAO(session))
        job = await svc.create_job(
            user_id=getattr(current_user, "id", None),
            brand_dna_text=data.brand_dna_text,
            requested_brands=data.requested_brands,
            locale=data.locale,
            industry=data.industry,
            web_provider=data.web_provider,
            web_provider_config=data.web_provider_config,
            idempotency_key=data.idempotency_key,
        )
        await session.commit()

        client = await get_temporal_client()
        workflow_id = f"brand-analysis-{job.id}"
        try:
            await client.start_workflow(
                BrandAnalysisWorkflow.run,
                args=[str(job.id)],
                id=workflow_id,
                task_queue=TASK_QUEUE,
            )
        except Exception as e:
            logger.error(f"Failed to start workflow: {e}")
            raise HTTPException(status_code=500, detail="Failed to start analysis workflow")

        return BrandAnalysisSubmitResponse(job=BrandAnalysisJobResponse.model_validate(job), workflow_id=workflow_id)

    @staticmethod
    async def get_job(
        job_id: uuid.UUID,
        current_user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_session),
    ) -> BrandAnalysisJobResponse:
        dao = BrandAnalysisJobDAO(session)
        try:
            job = await dao.get(job_id)
        except Exception:
            raise HTTPException(status_code=404, detail="Job not found")
        return BrandAnalysisJobResponse.model_validate(job)

    @staticmethod
    async def get_report(
        job_id: uuid.UUID,
        current_user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_session),
    ) -> BrandAnalysisReportResponse:
        dao = BrandAnalysisReportDAO(session)
        reps = await dao.filter({"job_id": job_id})
        if not reps:
            raise HTTPException(status_code=404, detail="Report not ready")
        return BrandAnalysisReportResponse.model_validate(reps[0])

    @staticmethod
    async def health() -> BrandAnalysisHealthResponse:
        agent = await check_brand_analysis_agent_health()
        return BrandAnalysisHealthResponse(status="ok", agent=agent)
