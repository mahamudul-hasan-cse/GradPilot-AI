"""SOP Studio API schemas."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

SOP_FEEDBACK_MIN_WORDS = 50
SOP_FEEDBACK_MAX_CHARS = 15_000

from app.core.config import settings

_SOP_TEXT_MAX = settings.sop_max_plaintext_chars


class SOPDocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    target_type: str = Field(default="university", pattern="^(university|scholarship|general)$")
    application_id: UUID | None = None
    university_id: UUID | None = None
    scholarship_id: UUID | None = None
    university_name: str | None = None
    program_name: str | None = None
    scholarship_name: str | None = None
    target_word_count: int = Field(default=750, ge=200, le=2000)
    initial_content: str | None = Field(default=None, max_length=_SOP_TEXT_MAX)


class SOPDocumentUpdate(BaseModel):
    title: str | None = None
    status: str | None = None
    university_name: str | None = None
    program_name: str | None = None
    scholarship_name: str | None = None
    target_word_count: int | None = Field(default=None, ge=200, le=2000)


class SOPAutosaveRequest(BaseModel):
    content_html: str = Field(max_length=_SOP_TEXT_MAX * 2)
    content_plain: str | None = Field(default=None, max_length=_SOP_TEXT_MAX)
    cursor_position: int | None = None


class SOPDraftRequest(BaseModel):
    prompt: str | None = Field(default=None, max_length=4000)
    themes: list[str] = Field(default_factory=list)
    tone: str = Field(default="professional")
    target_word_count: int | None = None


class SOPRewriteRequest(BaseModel):
    content_plain: str = Field(max_length=_SOP_TEXT_MAX)
    instruction: str = Field(
        default="Improve clarity and flow while preserving meaning.",
        max_length=4000,
    )
    section: str | None = None


class SOPGrammarRequest(BaseModel):
    content_plain: str = Field(max_length=_SOP_TEXT_MAX)


class SOPTailorUniversityRequest(BaseModel):
    content_plain: str = Field(max_length=_SOP_TEXT_MAX)
    university_name: str
    program_name: str
    highlights: list[str] = Field(default_factory=list)


class SOPTailorScholarshipRequest(BaseModel):
    content_plain: str = Field(max_length=_SOP_TEXT_MAX)
    scholarship_name: str
    provider: str | None = None
    eligibility_notes: str | None = None


class SOPScoreRequest(BaseModel):
    content_plain: str = Field(max_length=_SOP_TEXT_MAX)


class SOPCommentCreate(BaseModel):
    body: str = Field(min_length=1)
    anchor_text: str | None = None
    version_id: UUID | None = None


class SOPCollaborationJoinRequest(BaseModel):
    role: str = Field(default="editor", pattern="^(editor|reviewer|viewer)$")


class SOPVersionResponse(BaseModel):
    id: UUID
    version_number: int
    content_html: str
    content_plain: str
    word_count: int
    change_summary: str | None
    source_action: str
    is_autosave: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class SOPCommentResponse(BaseModel):
    id: UUID
    author_name: str
    body: str
    anchor_text: str | None
    is_resolved: bool
    version_id: UUID | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SOPHistoryResponse(BaseModel):
    id: UUID
    action: str
    version_id: UUID | None
    details: dict | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SOPDocumentResponse(BaseModel):
    id: UUID
    title: str
    target_type: str
    status: str
    word_count: int
    target_word_count: int
    university_name: str | None
    program_name: str | None
    scholarship_name: str | None
    application_id: UUID | None
    current_version_id: UUID | None
    current_content_html: str | None = None
    current_content_plain: str | None = None
    created_at: datetime
    updated_at: datetime


class SOPGrammarIssue(BaseModel):
    issue: str
    suggestion: str
    reason: str


class SOPGrammarResponse(BaseModel):
    corrected_text: str
    issues: list[SOPGrammarIssue]
    issue_count: int


class SOPScoreBreakdown(BaseModel):
    overall: float
    clarity: float
    structure: float
    uniqueness: float
    program_fit: float
    feedback: list[str]
    reasons: dict[str, str]


class SOPPlagiarismResponse(BaseModel):
    check_id: str
    status: str
    similarity_percent: float | None
    message: str
    report_available: bool
    reason: str


class SOPVersionCompareResponse(BaseModel):
    version_a: SOPVersionResponse
    version_b: SOPVersionResponse
    word_count_delta: int
    similarity_percent: float
    diff_summary: str


class SOPExportResponse(BaseModel):
    format: str
    filename: str
    content_base64: str | None = None
    content_text: str | None = None
    mime_type: str


class SOPAIActionResponse(BaseModel):
    content_html: str
    content_plain: str
    word_count: int
    version_id: UUID
    reason: str
    change_summary: str


class SOPCollaborationSessionResponse(BaseModel):
    id: UUID
    session_token: str
    role: str
    user_id: UUID
    is_active: bool
    last_seen_at: datetime

    model_config = {"from_attributes": True}


class SOPStudioAnalyticsResponse(BaseModel):
    total_documents: int
    total_versions: int
    total_exports: int
    actions_by_type: dict[str, int]
    average_word_count: float
    documents_by_status: dict[str, int]


SOPFeedbackCategory = Literal[
    "clarity", "evidence", "programme_fit", "structure", "cliches", "missing_information"
]


def _strip_control_characters(value: str) -> str:
    # PostgreSQL rejects NUL, and the rest carry no meaning in an essay.
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value)


def _require_minimum_words(value: str) -> str:
    if len(value.split()) < SOP_FEEDBACK_MIN_WORDS:
        raise ValueError(f"Statement must be at least {SOP_FEEDBACK_MIN_WORDS} words")
    return value


_Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=2, max_length=200),
    AfterValidator(_strip_control_characters),
]


class SOPFeedbackRequest(BaseModel):
    statement: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=SOP_FEEDBACK_MAX_CHARS),
        AfterValidator(_strip_control_characters),
        AfterValidator(_require_minimum_words),
    ]
    university_name: _Name
    program_name: _Name
    program_details: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=3000),
        AfterValidator(_strip_control_characters),
    ] | None = None
    document_id: UUID | None = None


class SOPFeedbackPoint(BaseModel):
    category: SOPFeedbackCategory
    priority: Literal["high", "medium", "low"]
    quote: str
    # Too short for a rewritten paragraph, so advice stays advice.
    issue: str = Field(min_length=1, max_length=500)
    suggestion: str = Field(min_length=1, max_length=500)


class SOPFeedbackSummary(BaseModel):
    id: UUID
    document_id: UUID | None
    university_name: str
    program_name: str
    word_count: int
    point_count: int
    created_at: datetime


class SOPFeedbackResponse(SOPFeedbackSummary):
    points: list[SOPFeedbackPoint]
    ai_use_reminder: str
    provider: str | None = None
    model: str | None = None
    privacy_notice: str | None = None


class SOPFeedbackUsage(BaseModel):
    plan: Literal["free"] = "free"
    daily_limit: int
    daily_remaining: int
    daily_resets_at: datetime | None
    monthly_limit: int
    monthly_remaining: int
    monthly_resets_at: datetime | None
    # Smallest headroom left; handy for simple UI meters.
    remaining: int
    limit: int


class SOPFeedbackOverview(BaseModel):
    ai_available: bool
    ai_use_reminder: str
    privacy_notice: str | None = None
    provider: str | None = None
    model: str | None = None
    min_words: int
    max_chars: int
    usage: SOPFeedbackUsage
    reviews: list[SOPFeedbackSummary]
