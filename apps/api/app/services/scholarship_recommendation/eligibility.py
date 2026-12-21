"""Structured eligibility checks for scholarship matching."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.models.scholarship import Scholarship
from app.services.scholarship_verification import compute_is_expired, reference_today

DEGREE_ALIASES: dict[str, frozenset[str]] = {
    "bachelors": frozenset(
        {
            "bachelor",
            "bachelors",
            "undergraduate",
            "bs",
            "ba",
            "bsc",
            "b sc",
            "bachelor of science",
            "bachelor of arts",
        }
    ),
    "masters": frozenset(
        {
            "master",
            "masters",
            "msc",
            "m sc",
            "m.sc",
            "ma",
            "ms",
            "mba",
            "graduate",
            "postgraduate",
            "master of science",
            "master of arts",
            "master of engineering",
            "master's",
            "masters degree",
        }
    ),
    "phd": frozenset(
        {
            "phd",
            "ph d",
            "ph.d",
            "doctorate",
            "doctoral",
            "doctor",
            "doctor of philosophy",
        }
    ),
}

UNIVERSAL_NATIONALITY_TOKENS = frozenset(
    {"all", "global", "world", "any", "open", "international", "worldwide"}
)

# ISO-style codes and common names used in verified imports.
NATIONALITY_ALIASES: dict[str, str] = {
    "bd": "bangladesh",
    "bangladeshi": "bangladesh",
    "in": "india",
    "indian": "india",
    "pk": "pakistan",
    "pakistani": "pakistan",
    "np": "nepal",
    "nepali": "nepal",
    "ng": "nigeria",
    "nigerian": "nigeria",
    "gh": "ghana",
    "ghanaian": "ghana",
    "ke": "kenya",
    "kenyan": "kenya",
    "za": "south africa",
    "south african": "south africa",
}

REGION_MEMBERS: dict[str, frozenset[str]] = {
    "africa": frozenset(
        {
            "nigeria",
            "ghana",
            "kenya",
            "ethiopia",
            "south africa",
            "egypt",
            "uganda",
            "tanzania",
            "senegal",
            "rwanda",
            "zimbabwe",
            "zambia",
            "cameroon",
            "morocco",
            "algeria",
        }
    ),
    "asean": frozenset(
        {
            "indonesia",
            "malaysia",
            "philippines",
            "singapore",
            "thailand",
            "vietnam",
            "myanmar",
            "cambodia",
            "laos",
            "brunei",
        }
    ),
}


def _collapse_text(value: str) -> str:
    lowered = value.lower().strip()
    lowered = re.sub(r"[^a-z0-9\s]+", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def canonical_degree_level(level: str | None) -> str | None:
    """Map free-text degree labels (e.g. MSc, Master of Science) to bachelors|masters|phd."""
    if not level:
        return None
    collapsed = _collapse_text(level)
    if not collapsed:
        return None
    for canonical, aliases in DEGREE_ALIASES.items():
        if collapsed == canonical or collapsed in aliases:
            return canonical
    if re.search(r"\bmaster\b", collapsed):
        return "masters"
    if re.search(r"\bbachelor\b", collapsed) or re.search(r"\bundergrad", collapsed):
        return "bachelors"
    if re.search(r"\bphd\b", collapsed) or "doctor" in collapsed:
        return "phd"
    return collapsed


def normalize_nationality(value: str | None) -> str | None:
    if not value:
        return None
    collapsed = _collapse_text(value)
    if collapsed in NATIONALITY_ALIASES:
        return NATIONALITY_ALIASES[collapsed]
    if len(collapsed) == 2 and collapsed in NATIONALITY_ALIASES:
        return NATIONALITY_ALIASES[collapsed]
    return collapsed


def _token_matches_nationality(token: str, student: str) -> bool:
    normalized = _collapse_text(token)
    if normalized in UNIVERSAL_NATIONALITY_TOKENS:
        return True
    if normalized in REGION_MEMBERS:
        return student in REGION_MEMBERS[normalized]
    alias = NATIONALITY_ALIASES.get(normalized, normalized)
    student_alias = NATIONALITY_ALIASES.get(student, student)
    if alias == student_alias:
        return True
    return alias in student_alias or student_alias in alias


def nationality_is_eligible(
    student_nationality: str | None,
    eligible_nationalities: list[str] | None,
) -> bool | None:
    """
    Return True/False when structured nationality rules decide eligibility.
    Return None when the data does not constrain nationality (unknown).
    """
    if not eligible_nationalities:
        return None
    tokens = [t.strip() for t in eligible_nationalities if t and t.strip()]
    if not tokens:
        return None
    if any(_collapse_text(t) in UNIVERSAL_NATIONALITY_TOKENS for t in tokens):
        return True
    if not student_nationality:
        return None
    student = normalize_nationality(student_nationality)
    if not student:
        return None
    return any(_token_matches_nationality(t, student) for t in tokens)


def scholarship_is_match_candidate(scholarship: Scholarship, *, reference=None) -> bool:
    """Active, non-closed scholarships with open/expected/unannounced deadline status."""
    if not getattr(scholarship, "is_active", True):
        return False
    status = getattr(scholarship, "deadline_status", None)
    if status == "closed":
        return False
    if compute_is_expired(
        deadline=getattr(scholarship, "deadline", None),
        deadline_status=status,
        reference=reference,
    ):
        return False
    return True


def degree_levels_compatible(student_level: str | None, scholarship_level: str | None) -> bool | None:
    """True when levels align; False when clearly incompatible; None if scholarship level unknown."""
    student = canonical_degree_level(student_level)
    scholarship = canonical_degree_level(scholarship_level)
    if scholarship is None:
        return None
    if student is None:
        return None
    if student == scholarship:
        return True
    order = {"bachelors": 1, "masters": 2, "phd": 3}
    return order.get(student, 2) >= order.get(scholarship, 2)


@dataclass
class EligibilityAssessment:
    fits: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)
    nationality_eligible: bool | None = None
    degree_compatible: bool | None = None
    deadline_open: bool = True


def assess_structured_eligibility(
    scholarship: Scholarship,
    profile,
) -> EligibilityAssessment:
    """Populate fit / gap / unknown lists from structured scholarship fields only."""
    from app.services.scholarship_recommendation.scoring import ScholarshipStudentProfile

    if not isinstance(profile, ScholarshipStudentProfile):
        raise TypeError("profile must be ScholarshipStudentProfile")

    assessment = EligibilityAssessment()
    assessment.deadline_open = scholarship_is_match_candidate(scholarship)

    nat = nationality_is_eligible(profile.nationality, scholarship.eligible_nationalities)
    assessment.nationality_eligible = nat
    if nat is True:
        if scholarship.eligible_nationalities and any(
            _collapse_text(t) in UNIVERSAL_NATIONALITY_TOKENS for t in scholarship.eligible_nationalities
        ):
            assessment.fits.append("Open to all nationalities per published eligibility.")
        elif profile.nationality:
            assessment.fits.append(f"Your nationality ({profile.nationality}) meets published restrictions.")
    elif nat is False:
        restricted = ", ".join(scholarship.eligible_nationalities or [])
        assessment.gaps.append(f"Nationality not in published eligible list ({restricted}).")
    elif scholarship.eligible_nationalities:
        assessment.unknowns.append(
            "Scholarship lists nationality restrictions; add your nationality to verify eligibility."
        )

    degree_ok = degree_levels_compatible(profile.degree_level, scholarship.degree_level)
    assessment.degree_compatible = degree_ok
    student_canon = canonical_degree_level(profile.degree_level)
    scholarship_canon = canonical_degree_level(scholarship.degree_level)
    if degree_ok is True and scholarship_canon:
        assessment.fits.append(
            f"Your target degree ({profile.degree_level}) matches this {scholarship_canon} scholarship."
        )
    elif degree_ok is False:
        assessment.gaps.append(
            f"Degree level targets {scholarship.degree_level}; your profile lists {profile.degree_level}."
        )
    elif scholarship.degree_level:
        assessment.unknowns.append("Degree level on your profile could not be mapped to a standard level.")

    if scholarship.minimum_gpa is not None:
        if profile.cgpa >= scholarship.minimum_gpa:
            assessment.fits.append(f"CGPA meets minimum ({scholarship.minimum_gpa}).")
        else:
            assessment.gaps.append(
                f"CGPA {profile.cgpa} is below published minimum {scholarship.minimum_gpa}."
            )
    else:
        assessment.unknowns.append("No minimum CGPA published in structured data.")

    if scholarship.minimum_ielts is not None:
        if profile.ielts >= scholarship.minimum_ielts:
            assessment.fits.append(f"IELTS meets minimum ({scholarship.minimum_ielts}).")
        else:
            assessment.gaps.append(
                f"IELTS {profile.ielts} is below published minimum {scholarship.minimum_ielts}."
            )
    else:
        assessment.unknowns.append("No minimum IELTS published in structured data.")

    if scholarship.eligible_majors:
        major_lower = profile.major.lower()
        matched = any(
            major_lower in m.lower() or m.lower() in major_lower
            for m in scholarship.eligible_majors
        )
        if matched:
            assessment.fits.append("Field of study matches a listed eligible major.")
        else:
            assessment.gaps.append(
                "Your major is not among the published eligible fields "
                f"({', '.join(scholarship.eligible_majors[:5])})."
            )
    else:
        assessment.unknowns.append("Eligible fields of study are not specified in structured data.")

    status = scholarship.deadline_status
    if status == "unannounced":
        assessment.unknowns.append("Application deadline not yet announced.")
    elif status == "expected":
        assessment.fits.append("Intake marked as expected; confirm dates on the official source.")
    elif status == "open":
        if scholarship.deadline:
            assessment.fits.append(f"Deadline status: open (published date {scholarship.deadline.isoformat()}).")
        else:
            assessment.fits.append("Deadline status: open.")
    elif status == "closed" or not assessment.deadline_open:
        assessment.gaps.append("Scholarship deadline is closed or past.")

    if scholarship.research_required and not profile.has_research_experience:
        assessment.gaps.append("Research experience is required but not indicated on your profile.")
    if scholarship.work_experience_required_years and profile.work_experience_years < (
        scholarship.work_experience_required_years
    ):
        assessment.gaps.append(
            f"Requires {scholarship.work_experience_required_years}+ years work experience; "
            f"you listed {profile.work_experience_years}."
        )

    return assessment