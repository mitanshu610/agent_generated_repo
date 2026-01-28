"""brand_analysis DAO layer."""

from db.dao.base import BaseDAO
from .models import BrandAnalysisJob, BrandAnalysisReport


class BrandAnalysisJobDAO(BaseDAO[BrandAnalysisJob]):
    model = BrandAnalysisJob


class BrandAnalysisReportDAO(BaseDAO[BrandAnalysisReport]):
    model = BrandAnalysisReport
