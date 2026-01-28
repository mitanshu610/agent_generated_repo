"""brand_analysis routes."""

from fastapi import APIRouter

from brand_analysis.views import BrandAnalysisViews


router = APIRouter(prefix="/brand-analysis", tags=["brand-analysis"])

router.add_api_route("/jobs", BrandAnalysisViews.submit_job, methods=["POST"], response_model=None)
router.add_api_route("/jobs/{job_id}", BrandAnalysisViews.get_job, methods=["GET"], response_model=None)
router.add_api_route("/jobs/{job_id}/report", BrandAnalysisViews.get_report, methods=["GET"], response_model=None)
router.add_api_route("/health", BrandAnalysisViews.health, methods=["GET"], response_model=None)
