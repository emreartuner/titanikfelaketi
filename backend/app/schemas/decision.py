"""Pydantic schemas for decision engine API."""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


# --- Enums ---

class SessionStatus(str, Enum):
    INTAKE = "intake"
    QUESTIONING = "questioning"
    VALIDATING = "validating"
    ANALYZING = "analyzing"
    SCORING = "scoring"
    RECOMMENDING = "recommending"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    EXECUTING = "executing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class QuestionType(str, Enum):
    SINGLE_CHOICE = "single_choice"
    MULTI_CHOICE = "multi_choice"
    TEXT = "text"
    NUMBER = "number"
    RANGE = "range"
    BOOLEAN = "boolean"
    DATE = "date"
    FILE_UPLOAD = "file_upload"
    MATRIX = "matrix"


class TaskPriority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    DEFERRED = "deferred"
    EXPIRED = "expired"


# --- Decision Session ---

class DecisionStartRequest(BaseModel):
    project_id: UUID
    title: str = Field(..., max_length=500)
    description: str | None = None
    domain: str = "general"
    goal_type: str | None = None
    initial_context: dict = Field(default_factory=dict)

class DecisionStartResponse(BaseModel):
    session_id: UUID
    status: SessionStatus
    initial_questions: list["QuestionOut"]
    message: str


class SessionStatusResponse(BaseModel):
    session_id: UUID
    status: SessionStatus
    progress: dict
    ai_confidence: Decimal | None
    next_action: str


# --- Questions ---

class QuestionOption(BaseModel):
    value: str
    label: str
    description: str | None = None

class QuestionOut(BaseModel):
    id: UUID
    question_text: str
    question_type: QuestionType
    category: str
    options: list[QuestionOption] = []
    validation_rules: dict = {}
    is_required: bool = True
    display_order: int = 0
    depends_on: dict | None = None


class AnswerSubmitRequest(BaseModel):
    answers: list["AnswerItem"]

class AnswerItem(BaseModel):
    question_id: UUID
    value: dict
    raw_text: str | None = None

class AnswerSubmitResponse(BaseModel):
    accepted: list[UUID]
    rejected: list["AnswerRejection"]
    follow_up_questions: list[QuestionOut]
    session_status: SessionStatus
    validation_summary: dict

class AnswerRejection(BaseModel):
    question_id: UUID
    reason: str
    suggestion: str | None = None


# --- Decision Options ---

class CostEstimate(BaseModel):
    min_amount: Decimal
    max_amount: Decimal
    currency: str = "USD"
    breakdown: dict = {}

class TimelineEstimate(BaseModel):
    min_days: int
    max_days: int
    phases: list[dict] = []

class DecisionOptionOut(BaseModel):
    id: UUID
    title: str
    description: str
    option_type: str | None
    rationale: str
    pros: list[str]
    cons: list[str]
    constraints: list[str]
    requirements: list[str]
    estimated_cost: CostEstimate | None
    estimated_timeline: TimelineEstimate | None
    ai_confidence: Decimal
    is_recommended: bool
    scores: list["ScoreOut"] = []
    total_weighted_score: Decimal | None = None

class ScoreOut(BaseModel):
    dimension: str
    weight: Decimal
    score: Decimal
    weighted_score: Decimal
    explanation: str

class DecisionOptionsResponse(BaseModel):
    session_id: UUID
    options: list[DecisionOptionOut]
    recommendation: "RecommendationOut"
    scoring_dimensions: list[str]

class RecommendationOut(BaseModel):
    recommended_option_id: UUID
    confidence: Decimal
    reasoning: str
    caveats: list[str]


# --- Decision Selection ---

class DecisionSelectRequest(BaseModel):
    option_id: UUID
    user_notes: str | None = None
    override_recommendation: bool = False

class DecisionSelectResponse(BaseModel):
    session_id: UUID
    selected_option_id: UUID
    action_plan: "ActionPlanOut"
    requires_approval: bool
    approval_id: UUID | None = None


# --- Action Plans ---

class WorkstreamOut(BaseModel):
    name: str
    description: str
    tasks: list["TaskOut"]
    estimated_days: int

class ActionPlanOut(BaseModel):
    id: UUID
    title: str
    summary: str
    workstreams: list[WorkstreamOut]
    total_estimated_days: int | None
    total_estimated_cost: CostEstimate | None
    risk_assessment: dict
    dependencies: list[dict]
    status: str

class TaskOut(BaseModel):
    id: UUID
    workstream: str
    title: str
    description: str
    task_type: str
    priority: TaskPriority
    status: str
    assigned_to: UUID | None
    estimated_hours: Decimal | None
    due_date: str | None
    dependencies: list[dict]


# --- Tasks ---

class TaskCreateRequest(BaseModel):
    action_plan_id: UUID
    workstream: str
    title: str = Field(..., max_length=500)
    description: str
    task_type: str = "action"
    priority: TaskPriority = TaskPriority.MEDIUM
    assigned_to: UUID | None = None
    estimated_hours: Decimal | None = None
    due_date: str | None = None


# --- Approvals ---

class ApprovalRequestCreate(BaseModel):
    session_id: UUID
    action_plan_id: UUID | None = None
    task_id: UUID | None = None
    approval_type: str
    title: str
    description: str
    assigned_to: UUID

class ApprovalResponseSubmit(BaseModel):
    status: ApprovalStatus
    response_note: str | None = None

class ApprovalOut(BaseModel):
    id: UUID
    approval_type: str
    title: str
    description: str
    status: ApprovalStatus
    requested_by: UUID
    assigned_to: UUID
    decision_data: dict
    created_at: datetime
    responded_at: datetime | None
