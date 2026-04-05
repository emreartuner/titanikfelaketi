"""Strict JSON contracts for AI agent inputs and outputs.

These Pydantic models enforce the exact shape of data flowing to/from Claude.
They are used by ClaudeService.generate_structured() for parse + validate.
"""

from decimal import Decimal
from pydantic import BaseModel, Field


# =============================================================================
# INTAKE AGENT
# =============================================================================

class IntakeContext(BaseModel):
    industry: str | None = None
    scale: str | None = None
    urgency: str = "medium"
    complexity: str = "medium"

class IntakeOutput(BaseModel):
    domain: str
    goal_type: str
    entities: list[str]
    constraints_detected: list[str]
    ambiguities: list[str]
    initial_context: IntakeContext
    confidence: Decimal = Field(ge=0, le=1)


# =============================================================================
# QUESTION AGENT
# =============================================================================

class QuestionOptionAI(BaseModel):
    value: str
    label: str
    description: str | None = None

class ValidationRulesAI(BaseModel):
    min: float | None = None
    max: float | None = None
    pattern: str | None = None
    required: bool = True

class QuestionAI(BaseModel):
    question_text: str
    question_type: str
    category: str
    options: list[QuestionOptionAI] = []
    validation_rules: ValidationRulesAI = ValidationRulesAI()
    is_required: bool = True
    priority: int = 1
    depends_on: dict | None = None
    rationale: str

class CoverageAssessment(BaseModel):
    business_model: Decimal = Field(ge=0, le=1)
    financials: Decimal = Field(ge=0, le=1)
    operations: Decimal = Field(ge=0, le=1)
    legal: Decimal = Field(ge=0, le=1)
    timeline: Decimal = Field(ge=0, le=1)
    overall: Decimal = Field(ge=0, le=1)

class QuestionAgentOutput(BaseModel):
    questions: list[QuestionAI]
    coverage_assessment: CoverageAssessment
    sufficient_for_decision: bool


# =============================================================================
# VALIDATION AGENT
# =============================================================================

class AnswerValidation(BaseModel):
    question_id: str
    is_valid: bool
    issues: list[str] = []
    suggestion: str | None = None
    confidence: Decimal = Field(ge=0, le=1)

class CrossAnswerIssue(BaseModel):
    question_ids: list[str]
    issue: str
    severity: str  # warning | error

class ValidationAgentOutput(BaseModel):
    validations: list[AnswerValidation]
    cross_answer_issues: list[CrossAnswerIssue] = []
    overall_valid: bool
    readiness_for_decision: Decimal = Field(ge=0, le=1)


# =============================================================================
# DECISION AGENT
# =============================================================================

class CostEstimateAI(BaseModel):
    min_amount: Decimal
    max_amount: Decimal
    currency: str = "USD"
    breakdown: dict = {}

class TimelineEstimateAI(BaseModel):
    min_days: int
    max_days: int
    phases: list[dict] = []

class DecisionOptionAI(BaseModel):
    title: str
    description: str
    option_type: str
    rationale: str
    pros: list[str]
    cons: list[str]
    constraints: list[str] = []
    requirements: list[str] = []
    estimated_cost: CostEstimateAI | None = None
    estimated_timeline: TimelineEstimateAI | None = None
    confidence: Decimal = Field(ge=0, le=1)

class ScoringDimensionAI(BaseModel):
    name: str
    weight: Decimal = Field(ge=0, le=1)
    description: str

class RecommendationAI(BaseModel):
    recommended_index: int
    confidence: Decimal = Field(ge=0, le=1)
    reasoning: str
    caveats: list[str] = []

class DecisionAgentOutput(BaseModel):
    options: list[DecisionOptionAI]
    scoring_dimensions: list[ScoringDimensionAI]
    recommendation: RecommendationAI


# =============================================================================
# SCORING AGENT
# =============================================================================

class DimensionScore(BaseModel):
    dimension: str
    score: Decimal = Field(ge=0, le=100)
    weight: Decimal = Field(ge=0, le=1)
    weighted_score: Decimal
    explanation: str
    evidence: list[str] = []

class OptionScoreSet(BaseModel):
    option_index: int
    dimension_scores: list[DimensionScore]
    total_weighted_score: Decimal

class ScoringAgentOutput(BaseModel):
    scores: list[OptionScoreSet]
    ranking: list[int]
    confidence: Decimal = Field(ge=0, le=1)


# =============================================================================
# ACTION AGENT
# =============================================================================

class TaskAI(BaseModel):
    title: str
    description: str
    task_type: str = "action"
    priority: str = "medium"
    estimated_hours: Decimal | None = None
    dependencies: list[str] = []
    deliverables: list[str] = []
    acceptance_criteria: list[str] = []

class WorkstreamAI(BaseModel):
    name: str
    description: str
    estimated_days: int
    tasks: list[TaskAI]

class RiskItem(BaseModel):
    description: str
    severity: str
    mitigation: str

class RiskAssessmentAI(BaseModel):
    risks: list[RiskItem]
    overall_risk: str

class DependencyAI(BaseModel):
    from_task: str
    to_task: str
    type: str = "finish_to_start"

class ApprovalGateAI(BaseModel):
    name: str
    trigger: str
    approver_role: str

class ActionAgentOutput(BaseModel):
    title: str
    summary: str
    workstreams: list[WorkstreamAI]
    total_estimated_days: int
    total_estimated_cost: CostEstimateAI | None = None
    risk_assessment: RiskAssessmentAI
    dependencies: list[DependencyAI] = []
    approval_gates: list[ApprovalGateAI] = []
