"""Human-readable explanations for scholarship matches."""

from __future__ import annotations

from app.models.scholarship import Scholarship
from app.services.scholarship_recommendation.eligibility import assess_structured_eligibility
from app.services.scholarship_recommendation.scoring import (
    ScholarshipScoreBreakdown,
    ScholarshipStudentProfile,
)


class ScholarshipExplanationEngine:
    CATEGORY_LABELS = {
        "excellent": "Excellent Match",
        "strong": "Strong Match",
        "possible": "Possible Match",
        "low": "Low Match",
    }

    def explain(
        self,
        scholarship: Scholarship,
        profile: ScholarshipStudentProfile,
        breakdown: ScholarshipScoreBreakdown,
    ) -> str:
        assessment = assess_structured_eligibility(scholarship, profile)
        parts: list[str] = []
        if assessment.fits:
            parts.append("Why it fits: " + "; ".join(assessment.fits) + ".")
        if assessment.gaps:
            parts.append("Gaps: " + "; ".join(assessment.gaps) + ".")
        if assessment.unknowns:
            parts.append("Unknown / not in data: " + "; ".join(assessment.unknowns) + ".")
        parts.extend(self._research(scholarship, profile))
        parts.extend(self._country_preference(scholarship, profile, breakdown))
        parts.append(self._summary(breakdown))
        return " ".join(p for p in parts if p)

    def structured(
        self,
        scholarship: Scholarship,
        profile: ScholarshipStudentProfile,
    ) -> tuple[list[str], list[str], list[str]]:
        assessment = assess_structured_eligibility(scholarship, profile)
        return assessment.fits, assessment.gaps, assessment.unknowns

    def _country_preference(
        self,
        scholarship: Scholarship,
        profile: ScholarshipStudentProfile,
        breakdown: ScholarshipScoreBreakdown,
    ) -> list[str]:
        if breakdown.country_match >= 0.9 and scholarship.country:
            return [f"Destination preference aligns with {scholarship.country}."]
        if scholarship.country and profile.country_preference:
            return [
                f"Scholarship is tied to {scholarship.country}; "
                f"your stated preference is {profile.country_preference}."
            ]
        return []

    def _research(self, scholarship: Scholarship, profile: ScholarshipStudentProfile) -> list[str]:
        if scholarship.research_required and profile.has_research_experience:
            return ["Research experience noted on your profile."]
        return []

    def _summary(self, breakdown: ScholarshipScoreBreakdown) -> str:
        label = self.CATEGORY_LABELS.get(breakdown.match_category, breakdown.match_category)
        prob_pct = round(breakdown.eligibility_probability * 100, 1)
        return (
            f"{label} (score: {breakdown.scholarship_score:.0f}/100, "
            f"eligibility probability: {prob_pct}%)."
        )