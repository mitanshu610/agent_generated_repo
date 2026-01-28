"""Temporal activities for brand_analysis.

Activities implement DB operations, brand-by-brand analysis via the LangGraph agent,
and report persistence.

All file I/O uses try/except (for optional local caching).
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

from temporalio import activity

from logger.config import logger
from db.session import get_async_session

from brand_analysis.dao import BrandAnalysisJobDAO, BrandAnalysisReportDAO
from brand_analysis.services import BrandAnalysisService
from brand_analysis.agents.web_search_agent import run_brand_analysis_agent_query


_CACHE_DIR = Path("/tmp/brand_analysis")


def _safe_write_text(path: Path, content: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    except Exception as e:
        logger.warning(f"Failed writing cache file {path}: {e}")


def _safe_write_json(path: Path, obj: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        logger.warning(f"Failed writing cache json {path}: {e}")


@activity.defn
async def brand_analysis_mark_running_activity(job_id: str) -> dict:
    jid = uuid.UUID(job_id)
    async with get_async_session() as session:
        svc = BrandAnalysisService(BrandAnalysisJobDAO(session), BrandAnalysisReportDAO(session))
        job = await svc.update_job_status(jid, status="running", progress_pct=1, error_message=None)
        await session.commit()
        return {"job_id": str(job.id), "status": job.status}


@activity.defn
async def brand_analysis_run_activity(job_id: str) -> dict:
    """Run full brand analysis and persist report."""

    jid = uuid.UUID(job_id)

    async with get_async_session() as session:
        job_dao = BrandAnalysisJobDAO(session)
        rep_dao = BrandAnalysisReportDAO(session)
        svc = BrandAnalysisService(job_dao, rep_dao)

        job = await job_dao.get(jid)
        brands = job.extracted_brands or []
        if not brands:
            await svc.update_job_status(jid, status="failed", progress_pct=100, error_message="No brands extracted")
            await session.commit()
            return {"job_id": job_id, "status": "failed"}

        citations: list[dict] = []
        brand_sections: list[dict] = []

        # overall framing
        context = {
            "industry": job.industry,
            "locale": job.locale,
            "job_id": str(job.id),
            "brand_dna_text": job.brand_dna_text[:4000],
        }

        for idx, brand in enumerate(brands, start=1):
            progress = int(5 + (idx - 1) / max(1, len(brands)) * 85)
            await svc.update_job_status(jid, status="running", progress_pct=progress)
            await session.commit()

            prompt = (
                "You are a fashion brand analyst. Analyze the following brand in relation to the provided brand DNA. "
                "Use web search when helpful to verify positioning, price tier, and key signals. "
                "Return a JSON object with keys: brand, positioning, price_tier, aesthetic_codes (list), "
                "customer_profile, signals (list), opportunities (list), risks (list), citations (list of {title,url}).\n\n"
                f"Brand DNA:\n{context['brand_dna_text']}\n\n"
                f"Brand to analyze: {brand}\n"
            )

            raw = await run_brand_analysis_agent_query(
                query=prompt,
                thread_id=f"brand-analysis-{job.id}",
                context=context,
                web_provider=job.web_provider,
                web_provider_config=job.web_provider_config,
            )

            # Try parse JSON from response
            parsed = None
            try:
                start = raw.find("{")
                end = raw.rfind("}")
                if start != -1 and end != -1 and end > start:
                    parsed = json.loads(raw[start : end + 1])
            except Exception as e:
                logger.warning(f"Failed parsing agent JSON for {brand}: {e}")

            if not isinstance(parsed, dict):
                parsed = {
                    "brand": brand,
                    "positioning": "Unknown (parsing failed)",
                    "price_tier": "Unknown",
                    "aesthetic_codes": [],
                    "customer_profile": "Unknown",
                    "signals": ["Agent response could not be parsed as JSON.", raw[:1000]],
                    "opportunities": [],
                    "risks": [],
                    "citations": [],
                }

            brand_sections.append({k: parsed.get(k) for k in ["brand", "positioning", "price_tier", "aesthetic_codes", "customer_profile", "signals", "opportunities", "risks"]})
            for c in (parsed.get("citations") or [])[:8]:
                if isinstance(c, dict) and c.get("url"):
                    citations.append({"title": c.get("title") or brand, "url": c.get("url")})

            # Optional cache
            _safe_write_text(_CACHE_DIR / f"{job.id}" / f"{idx:02d}-{brand}.txt", raw)
            _safe_write_json(_CACHE_DIR / f"{job.id}" / f"{idx:02d}-{brand}.json", parsed if isinstance(parsed, dict) else {"raw": raw})

        overall_summary = (
            "This report synthesizes competitive and aesthetic signals across the extracted comparison set. "
            "Use it to triangulate positioning, pricing, and whitespace opportunities consistent with the provided DNA."
        )

        job = await job_dao.get(jid)
        md = svc.assemble_markdown_report(job, brand_sections, overall_summary=overall_summary, citations=citations)

        brands_payload = {
            "job_id": str(job.id),
            "brands": brand_sections,
            "generated_at": datetime.utcnow().isoformat() + "Z",
        }

        rep = await svc.upsert_report(
            jid,
            report_markdown=md,
            brands_payload=brands_payload,
            model_info={"provider": "vertex-ai", "model": "anthropic"},
            citations=citations,
        )

        await svc.update_job_status(jid, status="completed", progress_pct=100)
        await session.commit()

        _safe_write_text(_CACHE_DIR / f"{job.id}" / "report.md", md)
        _safe_write_json(_CACHE_DIR / f"{job.id}" / "payload.json", brands_payload)

        return {"job_id": str(job.id), "report_id": str(rep.id), "status": "completed"}


@activity.defn
async def brand_analysis_mark_failed_activity(job_id: str, error_message: str) -> dict:
    jid = uuid.UUID(job_id)
    async with get_async_session() as session:
        svc = BrandAnalysisService(BrandAnalysisJobDAO(session), BrandAnalysisReportDAO(session))
        job = await svc.update_job_status(jid, status="failed", progress_pct=100, error_message=error_message)
        await session.commit()
        return {"job_id": str(job.id), "status": job.status}
