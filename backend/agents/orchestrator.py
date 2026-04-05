"""Agent orchestrator for the DecisionHub AI decision lifecycle.

Coordinates six AI agents that together transform a raw user goal into
a scored set of decision options and an executable action plan.
"""

import json
import logging
from typing import Any

from backend.app.services.ai.claude_service import ClaudeService
from backend.app.services.ai.contracts import (
    ActionAgentOutput,
    DecisionAgentOutput,
    IntakeOutput,
    QuestionAgentOutput,
    ScoringAgentOutput,
    ValidationAgentOutput,
)
from backend.app.services.ai.prompts import PromptTemplates

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Individual agent classes
# ---------------------------------------------------------------------------


class IntakeAgent:
    """Analyzes the user's goal and identifies domain, entities, and gaps."""

    def __init__(self, claude: ClaudeService) -> None:
        self.claude = claude

    async def run(self, input_data: dict) -> IntakeOutput:
        """Run intake analysis on user input.

        Args:
            input_data: Must contain ``user_input`` (str) and ``domain`` (str).

        Returns:
            Parsed ``IntakeOutput`` with domain, entities, and confidence.
        """
        prompt = PromptTemplates.INTAKE_PROMPT.format(
            user_input=input_data["user_input"],
            domain=input_data["domain"],
        )
        return await self.claude.generate_structured(
            prompt=prompt,
            system_prompt=PromptTemplates.INTAKE_SYSTEM,
            response_model=IntakeOutput,
        )


class QuestionAgent:
    """Generates structured clarifying questions to fill information gaps."""

    def __init__(self, claude: ClaudeService) -> None:
        self.claude = claude

    async def run(self, input_data: dict) -> QuestionAgentOutput:
        """Generate clarifying questions for the session.

        Args:
            input_data: Must contain ``domain``, ``goal_type``, ``context``,
                ``answered_summary``, and ``gaps``.

        Returns:
            Parsed ``QuestionAgentOutput`` with questions and coverage.
        """
        prompt = PromptTemplates.QUESTION_PROMPT.format(
            domain=input_data["domain"],
            goal_type=input_data["goal_type"],
            context=json.dumps(input_data.get("context", {})),
            answered_summary=json.dumps(input_data.get("answered_summary", [])),
            gaps=json.dumps(input_data.get("gaps", [])),
        )
        return await self.claude.generate_structured(
            prompt=prompt,
            system_prompt=PromptTemplates.QUESTION_SYSTEM,
            response_model=QuestionAgentOutput,
        )


class ValidationAgent:
    """Validates answer consistency and completeness."""

    def __init__(self, claude: ClaudeService) -> None:
        self.claude = claude

    async def run(self, input_data: dict) -> ValidationAgentOutput:
        """Validate a set of user answers against the session context.

        Args:
            input_data: Must contain ``domain``, ``context``, and ``answers``.

        Returns:
            Parsed ``ValidationAgentOutput`` with per-answer and cross-answer results.
        """
        prompt = PromptTemplates.VALIDATION_PROMPT.format(
            domain=input_data["domain"],
            context=json.dumps(input_data.get("context", {})),
            answers=json.dumps(input_data["answers"]),
        )
        return await self.claude.generate_structured(
            prompt=prompt,
            system_prompt=PromptTemplates.VALIDATION_SYSTEM,
            response_model=ValidationAgentOutput,
        )


class DecisionAgent:
    """Generates 3-5 decision options with pros, cons, and a recommendation."""

    def __init__(self, claude: ClaudeService) -> None:
        self.claude = claude

    async def run(self, input_data: dict) -> DecisionAgentOutput:
        """Generate decision options for the session.

        Args:
            input_data: Must contain ``domain``, ``goal``, ``context``,
                ``answers``, and ``constraints``.

        Returns:
            Parsed ``DecisionAgentOutput`` with options and recommendation.
        """
        prompt = PromptTemplates.DECISION_PROMPT.format(
            domain=input_data["domain"],
            goal=input_data["goal"],
            context=json.dumps(input_data.get("context", {})),
            answers=json.dumps(input_data.get("answers", [])),
            constraints=json.dumps(input_data.get("constraints", [])),
        )
        return await self.claude.generate_structured(
            prompt=prompt,
            system_prompt=PromptTemplates.DECISION_SYSTEM,
            response_model=DecisionAgentOutput,
        )


class ScoringAgent:
    """Scores decision options across weighted dimensions."""

    def __init__(self, claude: ClaudeService) -> None:
        self.claude = claude

    async def run(self, input_data: dict) -> ScoringAgentOutput:
        """Score options across the provided dimensions.

        Args:
            input_data: Must contain ``options``, ``dimensions``, and ``context``.

        Returns:
            Parsed ``ScoringAgentOutput`` with scores and ranking.
        """
        prompt = PromptTemplates.SCORING_PROMPT.format(
            options=json.dumps(input_data["options"]),
            dimensions=json.dumps(input_data["dimensions"]),
            context=json.dumps(input_data.get("context", {})),
        )
        return await self.claude.generate_structured(
            prompt=prompt,
            system_prompt=PromptTemplates.SCORING_SYSTEM,
            response_model=ScoringAgentOutput,
        )


class ActionAgent:
    """Converts a selected option into executable workstreams and tasks."""

    def __init__(self, claude: ClaudeService) -> None:
        self.claude = claude

    async def run(self, input_data: dict) -> ActionAgentOutput:
        """Build an action plan for the selected decision option.

        Args:
            input_data: Must contain ``option``, ``context``, ``constraints``,
                and ``timeline``.

        Returns:
            Parsed ``ActionAgentOutput`` with workstreams, risks, and gates.
        """
        prompt = PromptTemplates.ACTION_PROMPT.format(
            option=json.dumps(input_data["option"]),
            context=json.dumps(input_data.get("context", {})),
            constraints=json.dumps(input_data.get("constraints", [])),
            timeline=json.dumps(input_data.get("timeline", {})),
        )
        return await self.claude.generate_structured(
            prompt=prompt,
            system_prompt=PromptTemplates.ACTION_SYSTEM,
            response_model=ActionAgentOutput,
        )


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------


class AgentOrchestrator:
    """Coordinates the full DecisionHub AI decision lifecycle.

    Manages six sequential agent stages:

    1. **Intake** -- parse the user's goal into structured context.
    2. **Questions** -- generate clarifying questions.
    3. **Validation** -- validate user answers for consistency.
    4. **Decision** -- produce 3-5 scored decision options.
    5. **Scoring** -- score options across weighted dimensions.
    6. **Action Plan** -- convert the chosen option into tasks.

    Usage::

        orchestrator = AgentOrchestrator()
        intake = await orchestrator.run_intake("I want to ...", domain="retail")
    """

    def __init__(self, claude_service: ClaudeService | None = None) -> None:
        self.claude = claude_service or ClaudeService()
        self.intake_agent = IntakeAgent(self.claude)
        self.question_agent = QuestionAgent(self.claude)
        self.validation_agent = ValidationAgent(self.claude)
        self.decision_agent = DecisionAgent(self.claude)
        self.scoring_agent = ScoringAgent(self.claude)
        self.action_agent = ActionAgent(self.claude)

    # ----- Stage 1: Intake ---------------------------------------------------

    async def run_intake(self, user_input: str, domain: str) -> IntakeOutput:
        """Analyze user goal and produce structured intake data.

        Args:
            user_input: The raw goal description from the user.
            domain: Domain hint (e.g. ``"inventory_liquidation"``).

        Returns:
            ``IntakeOutput`` containing domain, entities, gaps, and confidence.

        Raises:
            ValueError: If Claude fails to produce valid structured output.
        """
        logger.info("Running intake agent", extra={"domain": domain})
        try:
            result = await self.intake_agent.run(
                {"user_input": user_input, "domain": domain}
            )
            logger.info(
                "Intake complete",
                extra={"domain": result.domain, "confidence": float(result.confidence)},
            )
            return result
        except Exception:
            logger.exception("Intake agent failed")
            raise

    # ----- Stage 2: Questions -------------------------------------------------

    async def run_questions(self, session_context: dict) -> QuestionAgentOutput:
        """Generate clarifying questions based on current session context.

        Args:
            session_context: Dict with ``domain``, ``goal_type``, ``context``,
                ``answered_summary``, and ``gaps``.

        Returns:
            ``QuestionAgentOutput`` with questions and coverage assessment.

        Raises:
            ValueError: If Claude fails to produce valid structured output.
        """
        logger.info("Running question agent", extra={"domain": session_context.get("domain")})
        try:
            result = await self.question_agent.run(session_context)
            logger.info(
                "Questions generated",
                extra={"count": len(result.questions), "sufficient": result.sufficient_for_decision},
            )
            return result
        except Exception:
            logger.exception("Question agent failed")
            raise

    # ----- Stage 3: Validation ------------------------------------------------

    async def run_validation(
        self, session_context: dict, answers: list[dict[str, Any]]
    ) -> ValidationAgentOutput:
        """Validate user answers for consistency and completeness.

        Args:
            session_context: Dict with ``domain`` and ``context``.
            answers: List of answer dicts to validate.

        Returns:
            ``ValidationAgentOutput`` with per-answer validations and readiness.

        Raises:
            ValueError: If Claude fails to produce valid structured output.
        """
        logger.info("Running validation agent", extra={"answer_count": len(answers)})
        try:
            input_data = {
                "domain": session_context.get("domain", ""),
                "context": session_context.get("context", {}),
                "answers": answers,
            }
            result = await self.validation_agent.run(input_data)
            logger.info(
                "Validation complete",
                extra={
                    "overall_valid": result.overall_valid,
                    "readiness": float(result.readiness_for_decision),
                },
            )
            return result
        except Exception:
            logger.exception("Validation agent failed")
            raise

    # ----- Stage 4: Decision --------------------------------------------------

    async def run_decision(self, session_context: dict) -> DecisionAgentOutput:
        """Generate 3-5 decision options with pros, cons, and recommendation.

        Args:
            session_context: Dict with ``domain``, ``goal``, ``context``,
                ``answers``, and ``constraints``.

        Returns:
            ``DecisionAgentOutput`` with options, dimensions, and recommendation.

        Raises:
            ValueError: If Claude fails to produce valid structured output.
        """
        logger.info("Running decision agent", extra={"domain": session_context.get("domain")})
        try:
            result = await self.decision_agent.run(session_context)
            logger.info(
                "Decision options generated",
                extra={
                    "option_count": len(result.options),
                    "recommended": result.recommendation.recommended_index,
                },
            )
            return result
        except Exception:
            logger.exception("Decision agent failed")
            raise

    # ----- Stage 5: Scoring ---------------------------------------------------

    async def run_scoring(
        self,
        options: list[dict[str, Any]],
        dimensions: list[dict[str, Any]],
        context: dict,
    ) -> ScoringAgentOutput:
        """Score decision options across weighted dimensions.

        Args:
            options: Serialized decision options to score.
            dimensions: Scoring dimensions with weights.
            context: Additional session context.

        Returns:
            ``ScoringAgentOutput`` with scores, ranking, and confidence.

        Raises:
            ValueError: If Claude fails to produce valid structured output.
        """
        logger.info(
            "Running scoring agent",
            extra={"option_count": len(options), "dimension_count": len(dimensions)},
        )
        try:
            result = await self.scoring_agent.run(
                {"options": options, "dimensions": dimensions, "context": context}
            )
            logger.info(
                "Scoring complete",
                extra={"ranking": result.ranking, "confidence": float(result.confidence)},
            )
            return result
        except Exception:
            logger.exception("Scoring agent failed")
            raise

    # ----- Stage 6: Action Plan -----------------------------------------------

    async def run_action_plan(
        self, option: dict[str, Any], context: dict
    ) -> ActionAgentOutput:
        """Convert a selected option into an executable action plan.

        Args:
            option: The chosen decision option (serialized).
            context: Full session context including constraints and timeline.

        Returns:
            ``ActionAgentOutput`` with workstreams, tasks, risks, and gates.

        Raises:
            ValueError: If Claude fails to produce valid structured output.
        """
        logger.info("Running action agent", extra={"option_title": option.get("title")})
        try:
            input_data = {
                "option": option,
                "context": context,
                "constraints": context.get("constraints", []),
                "timeline": context.get("timeline", {}),
            }
            result = await self.action_agent.run(input_data)
            logger.info(
                "Action plan generated",
                extra={
                    "workstream_count": len(result.workstreams),
                    "total_days": result.total_estimated_days,
                },
            )
            return result
        except Exception:
            logger.exception("Action agent failed")
            raise
