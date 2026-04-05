"""Core decision orchestration service.

Coordinates the full decision lifecycle:
intake → questions → validation → options → scoring → action plan
"""

import json
import logging
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.models.decision import (
    ActionPlan, Answer, DecisionOption, DecisionSession, Question, Score, Task,
)
from backend.app.schemas.decision import (
    AnswerSubmitRequest, AnswerSubmitResponse, AnswerRejection,
    DecisionOptionsResponse, DecisionOptionOut, DecisionSelectRequest,
    DecisionSelectResponse, DecisionStartRequest, DecisionStartResponse,
    QuestionOut, QuestionOption, RecommendationOut, ScoreOut,
    SessionStatusResponse, ActionPlanOut, WorkstreamOut, TaskOut,
)
from backend.app.services.ai.claude_service import ClaudeService
from backend.app.services.ai.contracts import (
    IntakeOutput, QuestionAgentOutput, ValidationAgentOutput,
    DecisionAgentOutput, ScoringAgentOutput, ActionAgentOutput,
)
from backend.app.services.ai.prompts import PromptTemplates
from backend.app.services.engines.rule_engine import RuleEngine

logger = logging.getLogger(__name__)
settings = get_settings()


class DecisionService:
    def __init__(self, db: AsyncSession, claude: ClaudeService):
        self.db = db
        self.claude = claude
        self.rules = RuleEngine()

    # =========================================================================
    # START SESSION
    # =========================================================================

    async def start_session(
        self, user_id: str, org_id: str, request: DecisionStartRequest,
    ) -> DecisionStartResponse:
        """Start a decision session: run intake analysis, generate initial questions."""

        # 1. AI Intake Analysis
        intake = await self.claude.generate_structured(
            prompt=PromptTemplates.INTAKE_PROMPT.format(
                user_input=request.title + (" - " + request.description if request.description else ""),
                domain=request.domain,
            ),
            system_prompt=PromptTemplates.INTAKE_SYSTEM,
            response_model=IntakeOutput,
        )

        # 2. Create session
        session = DecisionSession(
            project_id=request.project_id,
            org_id=org_id,
            title=request.title,
            description=request.description,
            domain=intake.domain,
            goal_type=intake.goal_type,
            status="questioning",
            context=intake.initial_context.model_dump(mode="json"),
            intake_data=intake.model_dump(mode="json"),
            ai_confidence=intake.confidence,
            started_by=user_id,
        )
        self.db.add(session)
        await self.db.flush()

        # 3. Generate initial questions
        questions = await self._generate_questions(session)

        return DecisionStartResponse(
            session_id=session.id,
            status=session.status,
            initial_questions=[self._question_to_schema(q) for q in questions],
            message=f"Session started. {len(questions)} questions generated for domain: {intake.domain}",
        )

    # =========================================================================
    # QUESTIONS
    # =========================================================================

    async def get_pending_questions(self, session_id: UUID, org_id: str) -> list[QuestionOut]:
        result = await self.db.execute(
            select(Question)
            .where(Question.session_id == session_id, Question.status == "pending")
            .order_by(Question.display_order)
        )
        return [self._question_to_schema(q) for q in result.scalars().all()]

    async def generate_follow_up_questions(self, session_id: UUID, org_id: str) -> list[QuestionOut]:
        session = await self._get_session(session_id)
        questions = await self._generate_questions(session)
        return [self._question_to_schema(q) for q in questions]

    async def submit_answers(
        self, session_id: UUID, org_id: str, user_id: str, request: AnswerSubmitRequest,
    ) -> AnswerSubmitResponse:
        session = await self._get_session(session_id)
        accepted = []
        rejected = []

        # Store answers
        for item in request.answers:
            answer = Answer(
                question_id=item.question_id,
                session_id=session_id,
                answered_by=user_id,
                value=item.value,
                raw_text=item.raw_text,
                validated=False,
            )
            self.db.add(answer)
            accepted.append(item.question_id)

            # Mark question as answered
            result = await self.db.execute(
                select(Question).where(Question.id == item.question_id)
            )
            question = result.scalar_one_or_none()
            if question:
                question.status = "answered"

        await self.db.flush()

        # Run AI validation
        validation = await self._validate_answers(session)

        # Check if ready for decision generation
        follow_ups = []
        if not validation.readiness_for_decision >= Decimal("0.8"):
            follow_ups_raw = await self._generate_questions(session)
            follow_ups = [self._question_to_schema(q) for q in follow_ups_raw]
            new_status = "questioning"
        else:
            new_status = "analyzing"

        session.status = new_status
        await self.db.flush()

        return AnswerSubmitResponse(
            accepted=accepted,
            rejected=rejected,
            follow_up_questions=follow_ups,
            session_status=new_status,
            validation_summary={
                "overall_valid": validation.overall_valid,
                "readiness": float(validation.readiness_for_decision),
                "issues": [i.model_dump() for i in validation.cross_answer_issues],
            },
        )

    # =========================================================================
    # OPTIONS & SCORING
    # =========================================================================

    async def get_or_generate_options(self, session_id: UUID, org_id: str) -> DecisionOptionsResponse:
        session = await self._get_session(session_id)

        # Check if options already exist
        result = await self.db.execute(
            select(DecisionOption).where(DecisionOption.session_id == session_id)
        )
        existing = result.scalars().all()

        if existing:
            return await self._build_options_response(session, existing)

        # Generate with AI
        answers_summary = await self._get_answers_summary(session_id)

        decision_output = await self.claude.generate_structured(
            prompt=PromptTemplates.DECISION_PROMPT.format(
                domain=session.domain,
                goal=session.title,
                context=json.dumps(session.context),
                answers=json.dumps(answers_summary),
                constraints=json.dumps(session.intake_data.get("constraints_detected", [])),
            ),
            system_prompt=PromptTemplates.DECISION_SYSTEM,
            response_model=DecisionAgentOutput,
        )

        # Score options
        scoring_output = await self.claude.generate_structured(
            prompt=PromptTemplates.SCORING_PROMPT.format(
                options=json.dumps([o.model_dump(mode="json") for o in decision_output.options]),
                dimensions=json.dumps([d.model_dump(mode="json") for d in decision_output.scoring_dimensions]),
                context=json.dumps(session.context),
            ),
            system_prompt=PromptTemplates.SCORING_SYSTEM,
            response_model=ScoringAgentOutput,
        )

        # Persist options and scores
        db_options = []
        for i, opt in enumerate(decision_output.options):
            is_recommended = i == decision_output.recommendation.recommended_index
            db_option = DecisionOption(
                session_id=session_id,
                title=opt.title,
                description=opt.description,
                option_type=opt.option_type,
                rationale=opt.rationale,
                pros=[str(p) for p in opt.pros],
                cons=[str(c) for c in opt.cons],
                constraints=[str(c) for c in opt.constraints],
                requirements=[str(r) for r in opt.requirements],
                estimated_cost=opt.estimated_cost.model_dump(mode="json") if opt.estimated_cost else None,
                estimated_timeline=opt.estimated_timeline.model_dump(mode="json") if opt.estimated_timeline else None,
                ai_confidence=opt.confidence,
                is_recommended=is_recommended,
                display_order=i,
            )
            self.db.add(db_option)
            await self.db.flush()

            # Save scores for this option
            if i < len(scoring_output.scores):
                for dim_score in scoring_output.scores[i].dimension_scores:
                    score = Score(
                        option_id=db_option.id,
                        session_id=session_id,
                        dimension=dim_score.dimension,
                        weight=dim_score.weight,
                        score=dim_score.score,
                        weighted_score=dim_score.weighted_score,
                        explanation=dim_score.explanation,
                        evidence=dim_score.evidence,
                    )
                    self.db.add(score)

            db_options.append(db_option)

        session.status = "recommending"
        await self.db.flush()

        return await self._build_options_response(session, db_options)

    # =========================================================================
    # SELECT & ACTION PLAN
    # =========================================================================

    async def select_option(
        self, session_id: UUID, org_id: str, user_id: str, request: DecisionSelectRequest,
    ) -> DecisionSelectResponse:
        session = await self._get_session(session_id)

        # Get selected option
        result = await self.db.execute(
            select(DecisionOption).where(DecisionOption.id == request.option_id)
        )
        option = result.scalar_one()

        # Generate action plan via AI
        action_output = await self.claude.generate_structured(
            prompt=PromptTemplates.ACTION_PROMPT.format(
                option=json.dumps({
                    "title": option.title,
                    "description": option.description,
                    "rationale": option.rationale,
                    "requirements": option.requirements,
                }),
                context=json.dumps(session.context),
                constraints=json.dumps(session.intake_data.get("constraints_detected", [])),
                timeline=json.dumps(option.estimated_timeline or {}),
            ),
            system_prompt=PromptTemplates.ACTION_SYSTEM,
            response_model=ActionAgentOutput,
        )

        # Persist action plan
        plan = ActionPlan(
            session_id=session_id,
            option_id=option.id,
            title=action_output.title,
            summary=action_output.summary,
            workstreams=[w.model_dump(mode="json") for w in action_output.workstreams],
            total_estimated_days=action_output.total_estimated_days,
            total_estimated_cost=action_output.total_estimated_cost.model_dump(mode="json") if action_output.total_estimated_cost else None,
            risk_assessment=action_output.risk_assessment.model_dump(mode="json"),
            dependencies=[d.model_dump(mode="json") for d in action_output.dependencies],
            status="draft",
        )
        self.db.add(plan)
        await self.db.flush()

        # Create tasks from workstreams
        for ws in action_output.workstreams:
            for i, task_ai in enumerate(ws.tasks):
                task = Task(
                    action_plan_id=plan.id,
                    session_id=session_id,
                    workstream=ws.name,
                    title=task_ai.title,
                    description=task_ai.description,
                    task_type=task_ai.task_type,
                    priority=task_ai.priority,
                    estimated_hours=task_ai.estimated_hours,
                    display_order=i,
                )
                self.db.add(task)

        # Check if approval is required (rule engine)
        requires_approval = self.rules.requires_approval(
            confidence=float(option.ai_confidence),
            override=request.override_recommendation,
        )

        if requires_approval:
            session.status = "pending_approval"
            plan.status = "pending_approval"
        else:
            session.status = "executing"
            plan.status = "approved"

        await self.db.flush()

        return DecisionSelectResponse(
            session_id=session_id,
            selected_option_id=option.id,
            action_plan=self._plan_to_schema(plan, action_output),
            requires_approval=requires_approval,
            approval_id=None,  # Set by approval service if needed
        )

    # =========================================================================
    # ACTION PLAN & TASKS
    # =========================================================================

    async def get_action_plan(self, session_id: UUID, org_id: str) -> ActionPlanOut:
        result = await self.db.execute(
            select(ActionPlan).where(ActionPlan.session_id == session_id)
        )
        plan = result.scalar_one()
        return ActionPlanOut(
            id=plan.id,
            title=plan.title,
            summary=plan.summary,
            workstreams=[WorkstreamOut(**w) for w in plan.workstreams],
            total_estimated_days=plan.total_estimated_days,
            total_estimated_cost=plan.total_estimated_cost,
            risk_assessment=plan.risk_assessment,
            dependencies=plan.dependencies,
            status=plan.status,
        )

    async def create_task(self, org_id: str, user_id: str, request) -> TaskOut:
        task = Task(
            action_plan_id=request.action_plan_id,
            session_id=request.action_plan_id,  # TODO: resolve from plan
            workstream=request.workstream,
            title=request.title,
            description=request.description,
            task_type=request.task_type,
            priority=request.priority,
            assigned_to=request.assigned_to,
            estimated_hours=request.estimated_hours,
        )
        self.db.add(task)
        await self.db.flush()
        return self._task_to_schema(task)

    async def update_task_status(self, task_id: UUID, org_id: str, new_status: str):
        result = await self.db.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one()
        task.status = new_status
        await self.db.flush()
        return {"task_id": task_id, "status": new_status}

    async def get_session_status(self, session_id: UUID, org_id: str) -> SessionStatusResponse:
        session = await self._get_session(session_id)
        return SessionStatusResponse(
            session_id=session.id,
            status=session.status,
            progress=self._compute_progress(session),
            ai_confidence=session.ai_confidence,
            next_action=self._next_action(session.status),
        )

    # =========================================================================
    # PRIVATE HELPERS
    # =========================================================================

    async def _get_session(self, session_id: UUID) -> DecisionSession:
        result = await self.db.execute(
            select(DecisionSession).where(DecisionSession.id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            raise ValueError(f"Session {session_id} not found")
        return session

    async def _generate_questions(self, session: DecisionSession) -> list[Question]:
        answers_summary = await self._get_answers_summary(session.id)
        gaps = session.intake_data.get("ambiguities", [])

        output = await self.claude.generate_structured(
            prompt=PromptTemplates.QUESTION_PROMPT.format(
                domain=session.domain,
                goal_type=session.goal_type or "general",
                context=json.dumps(session.context),
                answered_summary=json.dumps(answers_summary),
                gaps=json.dumps(gaps),
            ),
            system_prompt=PromptTemplates.QUESTION_SYSTEM,
            response_model=QuestionAgentOutput,
        )

        db_questions = []
        for i, q in enumerate(output.questions):
            db_q = Question(
                session_id=session.id,
                question_text=q.question_text,
                question_type=q.question_type,
                category=q.category,
                options=[o.model_dump() for o in q.options],
                validation_rules=q.validation_rules.model_dump(),
                is_required=q.is_required,
                display_order=i,
                depends_on=q.depends_on,
                ai_generated=True,
                status="pending",
            )
            self.db.add(db_q)
            db_questions.append(db_q)

        await self.db.flush()
        return db_questions

    async def _validate_answers(self, session: DecisionSession) -> ValidationAgentOutput:
        answers_summary = await self._get_answers_summary(session.id)
        return await self.claude.generate_structured(
            prompt=PromptTemplates.VALIDATION_PROMPT.format(
                domain=session.domain,
                context=json.dumps(session.context),
                answers=json.dumps(answers_summary),
            ),
            system_prompt=PromptTemplates.VALIDATION_SYSTEM,
            response_model=ValidationAgentOutput,
        )

    async def _get_answers_summary(self, session_id: UUID) -> list[dict]:
        result = await self.db.execute(
            select(Answer, Question)
            .join(Question, Answer.question_id == Question.id)
            .where(Answer.session_id == session_id)
        )
        rows = result.all()
        return [
            {
                "question_id": str(a.id),
                "question": q.question_text,
                "category": q.category,
                "answer": a.value,
            }
            for a, q in rows
        ]

    async def _build_options_response(self, session, options) -> DecisionOptionsResponse:
        option_outs = []
        recommended_id = None

        for opt in options:
            result = await self.db.execute(
                select(Score).where(Score.option_id == opt.id)
            )
            scores = result.scalars().all()

            total = sum(float(s.weighted_score) for s in scores) if scores else None

            option_outs.append(DecisionOptionOut(
                id=opt.id,
                title=opt.title,
                description=opt.description,
                option_type=opt.option_type,
                rationale=opt.rationale,
                pros=opt.pros,
                cons=opt.cons,
                constraints=opt.constraints,
                requirements=opt.requirements,
                estimated_cost=opt.estimated_cost,
                estimated_timeline=opt.estimated_timeline,
                ai_confidence=opt.ai_confidence,
                is_recommended=opt.is_recommended,
                scores=[ScoreOut(
                    dimension=s.dimension, weight=s.weight, score=s.score,
                    weighted_score=s.weighted_score, explanation=s.explanation,
                ) for s in scores],
                total_weighted_score=Decimal(str(total)) if total else None,
            ))

            if opt.is_recommended:
                recommended_id = opt.id

        return DecisionOptionsResponse(
            session_id=session.id,
            options=option_outs,
            recommendation=RecommendationOut(
                recommended_option_id=recommended_id or options[0].id,
                confidence=max(o.ai_confidence for o in option_outs),
                reasoning="Based on weighted scoring across all dimensions.",
                caveats=[],
            ),
            scoring_dimensions=list({s.dimension for opt in option_outs for s in opt.scores}),
        )

    def _question_to_schema(self, q: Question) -> QuestionOut:
        return QuestionOut(
            id=q.id,
            question_text=q.question_text,
            question_type=q.question_type,
            category=q.category,
            options=[QuestionOption(**o) for o in (q.options or [])],
            validation_rules=q.validation_rules or {},
            is_required=q.is_required,
            display_order=q.display_order,
            depends_on=q.depends_on,
        )

    def _plan_to_schema(self, plan: ActionPlan, ai_output: ActionAgentOutput) -> ActionPlanOut:
        return ActionPlanOut(
            id=plan.id,
            title=plan.title,
            summary=plan.summary,
            workstreams=[
                WorkstreamOut(
                    name=w.name,
                    description=w.description,
                    tasks=[TaskOut(
                        id=plan.id,  # placeholder; real IDs from DB
                        workstream=w.name,
                        title=t.title,
                        description=t.description,
                        task_type=t.task_type,
                        priority=t.priority,
                        status="pending",
                        assigned_to=None,
                        estimated_hours=t.estimated_hours,
                        due_date=None,
                        dependencies=[],
                    ) for t in w.tasks],
                    estimated_days=w.estimated_days,
                ) for w in ai_output.workstreams
            ],
            total_estimated_days=plan.total_estimated_days,
            total_estimated_cost=plan.total_estimated_cost,
            risk_assessment=plan.risk_assessment,
            dependencies=plan.dependencies,
            status=plan.status,
        )

    def _task_to_schema(self, t: Task) -> TaskOut:
        return TaskOut(
            id=t.id, workstream=t.workstream, title=t.title,
            description=t.description, task_type=t.task_type,
            priority=t.priority, status=t.status,
            assigned_to=t.assigned_to, estimated_hours=t.estimated_hours,
            due_date=str(t.due_date) if t.due_date else None,
            dependencies=t.dependencies,
        )

    def _compute_progress(self, session: DecisionSession) -> dict:
        status_progress = {
            "intake": 10, "questioning": 25, "validating": 40,
            "analyzing": 55, "scoring": 65, "recommending": 75,
            "pending_approval": 80, "approved": 85, "executing": 90,
            "completed": 100, "cancelled": 0,
        }
        return {"percent": status_progress.get(session.status, 0), "stage": session.status}

    def _next_action(self, status: str) -> str:
        actions = {
            "intake": "submit_goal",
            "questioning": "answer_questions",
            "validating": "wait_for_validation",
            "analyzing": "wait_for_options",
            "scoring": "wait_for_scoring",
            "recommending": "review_and_select",
            "pending_approval": "wait_for_approval",
            "approved": "begin_execution",
            "executing": "track_tasks",
            "completed": "done",
        }
        return actions.get(status, "unknown")
