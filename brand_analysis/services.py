"""Domain services for brand_analysis.

Implements extraction heuristics, job lifecycle rules, and report assembly.
"""

from __future__ import annotations

import re
import uuid
from typing import Optional

from sqlalchemy.exc import IntegrityError

from logger.config import logger

from .dao import BrandAnalysisJobDAO, BrandAnalysisReportDAO
from .models import BrandAnalysisJob, BrandAnalysisReport


_BRAND_SPLIT_RE = re.compile(r"[\n,;/]|\s{2,}")


class BrandAnalysisService:
    def __init__(self, job_dao: BrandAnalysisJobDAO, report_dao: BrandAnalysisReportDAO):
        self.job_dao = job_dao
        self.report_dao = report_dao

    def _extract_candidate_brands(self, text: str) -> list[str]:
        """Heuristic brand extraction from brand DNA text.

        Strategy:
        - Look for capitalized token sequences (e.g., "Maison Margiela")
        - Split on punctuation/newlines and capture likely brand phrases
        - De-duplicate and filter obvious non-brand words
        """
        candidates: set[str] = set()
        cleaned = re.sub(r"\s+", " ", text).strip()

        # Pattern: two or more capitalized words OR single strong token (all caps)
        for m in re.finditer(r"\b([A-Z][a-zA-Z&'\-]+(?:\s+[A-Z][a-zA-Z&'\-]+){0,3})\b", cleaned):
            phrase = m.group(1).strip()
            if len(phrase) < 3:
                continue
            if phrase.lower() in {"the", "and", "with", "for", "brand", "dna", "style"}:
                continue
            # Avoid sentences: drop if too long
            if len(phrase.split()) > 4:
                continue
            candidates.add(phrase)

        # Also split chunks
        for chunk in _BRAND_SPLIT_RE.split(text):
            chunk = chunk.strip()
            if 2 <= len(chunk) <= 60 and any(c.isalpha() for c in chunk):
                # keep chunks with Title Case or ALLCAPS tokens
                if re.match(r"^[A-Z0-9][A-Za-z0-9&'\- ]+$", chunk):
                    if len(chunk.split()) <= 5:
                        candidates.add(chunk)

        # Post-filter: remove generic adjectives
        blacklist = {
            "Luxury",
            "Streetwear",
            "Minimalist",
            "Sustainable",
            "Heritage",
            "Contemporary",
            "Modern",
            "Classic",
        }
        out = [c for c in candidates if c not in blacklist]
        out.sort(key=lambda x: (len(x.split()), x.lower()))
        # limit to reasonable number
        return out[:30]

    async def create_job(
        self,
        user_id: Optional[uuid.UUID],
        brand_dna_text: str,
        requested_brands: Optional[list[str]],
        locale: str,
        industry: str,
        web_provider: str,
        web_provider_config: dict,
        idempotency_key: Optional[str],
    ) -> BrandAnalysisJob:
        """Create a job. If idempotency_key is provided and a job exists, return it."""

        if idempotency_key:
            try:
                existing = await self.job_dao.filter({"idempotency_key": idempotency_key})
                if existing:
                    return existing[0]
            except Exception as e:
                logger.warning(f"Idempotency lookup failed: {e}")

        extracted = requested_brands or self._extract_candidate_brands(brand_dna_text)

        job = BrandAnalysisJob(
            user_id=user_id,
            brand_dna_text=brand_dna_text,
            requested_brands=requested_brands,
            extracted_brands=extracted,
            locale=locale,
            industry=industry,
            web_provider=web_provider,
            web_provider_config=web_provider_config or {},
            status="queued",
            progress_pct=0,
            idempotency_key=idempotency_key,
        )
        try:
            return await self.job_dao.create(job)
        except IntegrityError:
            # rare race: refetch
            if idempotency_key:
                existing = await self.job_dao.filter({"idempotency_key": idempotency_key})
                if existing:
                    return existing[0]
            raise

    async def update_job_status(
        self,
        job_id: uuid.UUID,
        status: str,
        progress_pct: Optional[int] = None,
        extracted_brands: Optional[list[str]] = None,
        error_message: Optional[str] = None,
    ) -> BrandAnalysisJob:
        job = await self.job_dao.get(job_id)
        updates = {"status": status}
        if progress_pct is not None:
            updates["progress_pct"] = max(0, min(100, int(progress_pct)))
        if extracted_brands is not None:
            updates["extracted_brands"] = extracted_brands
        if error_message is not None:
            updates["error_message"] = error_message
        return await self.job_dao.update(job, updates)

    async def upsert_report(
        self,
        job_id: uuid.UUID,
        report_markdown: str,
        brands_payload: dict,
        model_info: dict,
        citations: list,
    ) -> BrandAnalysisReport:
        existing = []
        try:
            existing = await self.report_dao.filter({"job_id": job_id})
        except Exception as e:
            logger.warning(f"Report lookup failed: {e}")

        if existing:
            rep = existing[0]
            return await self.report_dao.update(
                rep,
                {
                    "report_markdown": report_markdown,
                    "brands_payload": brands_payload,
                    "model_info": model_info,
                    "citations": citations,
                },
            )

        rep = BrandAnalysisReport(
            job_id=job_id,
            report_markdown=report_markdown,
            brands_payload=brands_payload,
            model_info=model_info,
            citations=citations,
        )
        return await self.report_dao.create(rep)

    def assemble_markdown_report(
        self,
        job: BrandAnalysisJob,
        brand_sections: list[dict],
        overall_summary: str,
        citations: list[dict],
    ) -> str:
        brands_md = []
        for b in brand_sections:
            brands_md.append(
                "\n".join(
                    [
                        f"## {b['brand']}",
                        f"**Positioning:** {b.get('positioning','N/A')}",
                        f"**Price tier:** {b.get('price_tier','N/A')}",
                        f"**Aesthetic codes:** {', '.join(b.get('aesthetic_codes', [])) or 'N/A'}",
                        f"**Customer profile:** {b.get('customer_profile','N/A')}",
                        "",
                        "### Signals & evidence",
                        *(f"- {s}" for s in b.get("signals", [])[:10]),
                        "",
                        "### Opportunities",
                        *(f"- {o}" for o in b.get("opportunities", [])[:8]),
                        "",
                        "### Risks",
                        *(f"- {r}" for r in b.get("risks", [])[:8]),
                    ]
                )
            )

        cites_md = "\n".join(
            [
                "## Citations",
                *(f"- [{c.get('title','source')}]({c.get('url','#')})" for c in citations),
            ]
        )

        md = "\n".join(
            [
                "# Brand Analysis Report",
                "",
                f"**Job ID:** `{job.id}`",
                f"**Industry:** {job.industry}",
                f"**Locale:** {job.locale}",
                f"**Web provider:** {job.web_provider}",
                "",
                "## Extracted brands",
                "- " + "\n- ".join(job.extracted_brands or []),
                "",
                "## Overall summary",
                overall_summary.strip() or "N/A",
                "",
                "## Brand deep-dives",
                "",
                "\n\n".join(brands_md) if brands_md else "(No brands found)",
                "",
                cites_md,
            ]
        )
        return md
