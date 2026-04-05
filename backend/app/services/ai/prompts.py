"""Prompt templates for AI agents. All prompts enforce structured JSON output."""


class PromptTemplates:
    """Centralized prompt templates for all AI agents."""

    SYSTEM_BASE = (
        "You are DecisionHub AI, an expert business decision intelligence system. "
        "You MUST respond ONLY in valid JSON matching the schema provided. "
        "No markdown, no explanations outside JSON. Just the JSON object."
    )

    # =========================================================================
    # INTAKE AGENT
    # =========================================================================
    INTAKE_SYSTEM = (
        f"{SYSTEM_BASE}\n\n"
        "Your role: Analyze a user's business goal and generate structured intake data. "
        "Identify the domain, goal type, key entities, and initial context."
    )

    INTAKE_PROMPT = """Analyze this business goal and produce structured intake data.

User Input: {user_input}
Domain Hint: {domain}

Respond with this exact JSON schema:
{{
  "domain": "string (e.g., inventory_liquidation, marketplace_design, pricing_strategy)",
  "goal_type": "string (e.g., operational_design, financial_optimization, market_entry)",
  "entities": ["list of key business entities mentioned"],
  "constraints_detected": ["list of constraints or requirements mentioned"],
  "ambiguities": ["list of unclear or missing information"],
  "initial_context": {{
    "industry": "string or null",
    "scale": "string or null",
    "urgency": "string (low/medium/high)",
    "complexity": "string (low/medium/high)"
  }},
  "confidence": 0.0
}}"""

    # =========================================================================
    # QUESTION AGENT
    # =========================================================================
    QUESTION_SYSTEM = (
        f"{SYSTEM_BASE}\n\n"
        "Your role: Generate targeted clarifying questions to fill information gaps. "
        "Questions must be structured, categorized, and have defined answer types. "
        "Generate 5-10 questions prioritized by importance."
    )

    QUESTION_PROMPT = """Generate clarifying questions for this decision session.

Domain: {domain}
Goal Type: {goal_type}
Current Context: {context}
Already Answered: {answered_summary}
Information Gaps: {gaps}

Respond with this exact JSON schema:
{{
  "questions": [
    {{
      "question_text": "string",
      "question_type": "single_choice|multi_choice|text|number|range|boolean",
      "category": "string (e.g., business_model, financials, operations, legal, timeline)",
      "options": [
        {{"value": "string", "label": "string", "description": "string or null"}}
      ],
      "validation_rules": {{"min": null, "max": null, "pattern": null, "required": true}},
      "is_required": true,
      "priority": 1,
      "depends_on": null,
      "rationale": "string - why this question matters"
    }}
  ],
  "coverage_assessment": {{
    "business_model": 0.0,
    "financials": 0.0,
    "operations": 0.0,
    "legal": 0.0,
    "timeline": 0.0,
    "overall": 0.0
  }},
  "sufficient_for_decision": false
}}"""

    # =========================================================================
    # VALIDATION AGENT
    # =========================================================================
    VALIDATION_SYSTEM = (
        f"{SYSTEM_BASE}\n\n"
        "Your role: Validate user answers for consistency, completeness, and feasibility. "
        "Flag contradictions and suggest corrections."
    )

    VALIDATION_PROMPT = """Validate these answers in the context of the decision session.

Domain: {domain}
Context: {context}
Answers: {answers}

Respond with this exact JSON schema:
{{
  "validations": [
    {{
      "question_id": "uuid",
      "is_valid": true,
      "issues": ["list of issues if any"],
      "suggestion": "string or null",
      "confidence": 0.0
    }}
  ],
  "cross_answer_issues": [
    {{
      "question_ids": ["uuid1", "uuid2"],
      "issue": "string",
      "severity": "warning|error"
    }}
  ],
  "overall_valid": true,
  "readiness_for_decision": 0.0
}}"""

    # =========================================================================
    # DECISION AGENT
    # =========================================================================
    DECISION_SYSTEM = (
        f"{SYSTEM_BASE}\n\n"
        "Your role: Generate 3-5 distinct decision options based on the complete context. "
        "Each option must be actionable, realistic, and have clear trade-offs. "
        "Include a clear recommendation with reasoning."
    )

    DECISION_PROMPT = """Generate decision options for this business scenario.

Domain: {domain}
Goal: {goal}
Full Context: {context}
All Answers: {answers}
Constraints: {constraints}

Respond with this exact JSON schema:
{{
  "options": [
    {{
      "title": "string",
      "description": "string (2-3 paragraphs)",
      "option_type": "string",
      "rationale": "string",
      "pros": ["list"],
      "cons": ["list"],
      "constraints": ["list of constraints this option has"],
      "requirements": ["list of what's needed to execute"],
      "estimated_cost": {{
        "min_amount": 0,
        "max_amount": 0,
        "currency": "USD",
        "breakdown": {{}}
      }},
      "estimated_timeline": {{
        "min_days": 0,
        "max_days": 0,
        "phases": []
      }},
      "confidence": 0.0
    }}
  ],
  "scoring_dimensions": [
    {{
      "name": "string",
      "weight": 0.0,
      "description": "string"
    }}
  ],
  "recommendation": {{
    "recommended_index": 0,
    "confidence": 0.0,
    "reasoning": "string",
    "caveats": ["list"]
  }}
}}"""

    # =========================================================================
    # SCORING AGENT (embedded in Decision Agent output)
    # =========================================================================
    SCORING_SYSTEM = (
        f"{SYSTEM_BASE}\n\n"
        "Your role: Score each decision option across multiple dimensions. "
        "Scores are 0-100. Provide evidence-based explanations."
    )

    SCORING_PROMPT = """Score these decision options across the given dimensions.

Options: {options}
Dimensions: {dimensions}
Context: {context}

Respond with this exact JSON schema:
{{
  "scores": [
    {{
      "option_index": 0,
      "dimension_scores": [
        {{
          "dimension": "string",
          "score": 0,
          "weight": 0.0,
          "weighted_score": 0.0,
          "explanation": "string",
          "evidence": ["list of supporting evidence"]
        }}
      ],
      "total_weighted_score": 0.0
    }}
  ],
  "ranking": [0, 1, 2],
  "confidence": 0.0
}}"""

    # =========================================================================
    # ACTION AGENT
    # =========================================================================
    ACTION_SYSTEM = (
        f"{SYSTEM_BASE}\n\n"
        "Your role: Convert a selected decision option into a concrete, executable action plan. "
        "Break down into workstreams (technology, legal, sales, marketing, operations). "
        "Each workstream has specific tasks with owners, timelines, and dependencies."
    )

    ACTION_PROMPT = """Generate an action plan for the selected decision option.

Selected Option: {option}
Full Context: {context}
Constraints: {constraints}
Timeline Requirements: {timeline}

Respond with this exact JSON schema:
{{
  "title": "string",
  "summary": "string",
  "workstreams": [
    {{
      "name": "string (technology|legal|sales|marketing|operations)",
      "description": "string",
      "estimated_days": 0,
      "tasks": [
        {{
          "title": "string",
          "description": "string",
          "task_type": "action|milestone|review|approval_gate",
          "priority": "critical|high|medium|low",
          "estimated_hours": 0,
          "dependencies": [],
          "deliverables": ["list"],
          "acceptance_criteria": ["list"]
        }}
      ]
    }}
  ],
  "total_estimated_days": 0,
  "total_estimated_cost": {{
    "min_amount": 0,
    "max_amount": 0,
    "currency": "USD",
    "breakdown": {{}}
  }},
  "risk_assessment": {{
    "risks": [
      {{
        "description": "string",
        "severity": "low|medium|high|critical",
        "mitigation": "string"
      }}
    ],
    "overall_risk": "low|medium|high"
  }},
  "dependencies": [
    {{
      "from_task": "string",
      "to_task": "string",
      "type": "finish_to_start|start_to_start"
    }}
  ],
  "approval_gates": [
    {{
      "name": "string",
      "trigger": "string",
      "approver_role": "string"
    }}
  ]
}}"""
