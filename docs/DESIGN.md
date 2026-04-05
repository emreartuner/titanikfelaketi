# DecisionHub AI - System Design Document

## 1. EXECUTIVE SUMMARY

DecisionHub AI is a B2B decision intelligence platform that transforms unstructured business goals into scored decision options, executable action plans, and tracked tasks. Unlike chatbots, it follows a deterministic lifecycle: AI suggests, human approves (if needed), system executes.

The initial vertical is stock liquidation / excess inventory / auction-based marketplace planning. The architecture is domain-agnostic - the same engine handles any business decision by swapping prompt templates and rule configurations.

The MVP delivers: structured intake, AI-powered question generation, multi-option decision generation with weighted scoring, action plan decomposition into workstreams (technology, legal, sales, marketing, operations), approval workflows, and task tracking. Multi-tenant SaaS from day one.

---

## 2. PRODUCT ARCHITECTURE

### 2.1 End-to-End User Flow

```
User enters goal → AI analyzes intake → AI generates questions →
User answers → AI validates → AI generates 3-5 options →
AI scores across dimensions → AI recommends best →
User selects (or overrides) → AI generates action plan →
System checks approval rules → [Approval if needed] →
Tasks created per workstream → Execution tracked
```

### 2.2 Decision Lifecycle

| Status | Description | Next Action |
|--------|-------------|-------------|
| `intake` | User submits initial goal | AI processes |
| `questioning` | AI asks clarifying questions | User answers |
| `validating` | AI validates answer consistency | Auto |
| `analyzing` | AI generates decision options | Auto |
| `scoring` | AI scores options across dimensions | Auto |
| `recommending` | Options presented with recommendation | User reviews |
| `pending_approval` | Awaiting human approval | Approver acts |
| `approved` | Decision approved | System executes |
| `executing` | Tasks being worked | Track progress |
| `completed` | All tasks done | Archive |

### 2.3 AI Interaction Lifecycle

Each AI call follows:
1. Build prompt from template + context
2. Call Claude API with system prompt enforcing JSON-only output
3. Parse response, extract JSON
4. Validate against Pydantic contract model
5. On parse failure: feed error back to Claude, retry (max 3)
6. On success: persist to DB, advance session state

### 2.4 Approval Lifecycle

```
Action triggers rule check → Rule engine evaluates:
  - AI confidence < 0.85? → Require approval
  - User overriding recommendation? → Require approval
  - Budget > org threshold? → Require approval
  - Domain-specific rules? → Evaluate
→ If approval needed: create Approval record, notify assignee
→ Approver: approve / reject / defer
→ On approve: cascade to ActionPlan.status + Session.status
```

### 2.5 Execution Lifecycle

```
ActionPlan approved → Tasks created per workstream →
Each task: pending → in_progress → review → completed
Blocked tasks tracked with dependencies
Approval gates pause execution until cleared
Progress aggregated at workstream and plan level
```

---

## 3. CORE MODULES

### 3.1 Goal Intake
- **Purpose**: Capture user's business goal and run AI analysis
- **Inputs**: title (string), description (string), domain hint (string)
- **Outputs**: IntakeOutput (domain, goal_type, entities, constraints, ambiguities, context, confidence)
- **Logic**: Claude analyzes free-text input, classifies domain, identifies information gaps

### 3.2 Context Analysis
- **Purpose**: Build and maintain session context as answers accumulate
- **Inputs**: intake_data + all answers so far
- **Outputs**: Enriched context object (JSONB)
- **Logic**: Merges intake analysis with validated answers, tracks coverage per category

### 3.3 Question Engine
- **Purpose**: Generate structured clarifying questions targeting information gaps
- **Inputs**: domain, goal_type, current context, answered questions, known gaps
- **Outputs**: List of Question objects with type, options, validation rules, dependencies
- **Logic**: AI generates 5-10 prioritized questions. Supports conditional questions (depends_on). Tracks coverage across business_model, financials, operations, legal, timeline.

### 3.4 Validation Engine
- **Purpose**: Validate answers for consistency, completeness, feasibility
- **Inputs**: All answers + context
- **Outputs**: Per-answer validations, cross-answer issues, readiness score
- **Logic**: AI checks contradictions (e.g., aggressive timeline + limited budget). Readiness >= 0.8 triggers decision generation.

### 3.5 Decision Engine
- **Purpose**: Generate 3-5 distinct, actionable decision options
- **Inputs**: Full context, all answers, constraints
- **Outputs**: DecisionOptions with pros/cons/costs/timelines per option + recommendation
- **Logic**: AI produces diverse options covering different risk/reward profiles. Each has confidence score.

### 3.6 Scoring Engine
- **Purpose**: Score options across weighted dimensions
- **Inputs**: Options, scoring dimensions with weights, context
- **Outputs**: Per-option dimension scores (0-100), weighted totals, ranking
- **Logic**: AI scores each option on 4-6 dimensions (e.g., revenue_potential, time_to_market, risk, scalability, cost_efficiency). Weights configurable per domain.

### 3.7 Action Engine
- **Purpose**: Convert selected option into executable action plan with workstreams
- **Inputs**: Selected option, full context, constraints, timeline
- **Outputs**: ActionPlan with workstreams, tasks, dependencies, risk assessment
- **Logic**: AI breaks down into 5 workstreams (technology, legal, sales, marketing, operations). Each has ordered tasks with estimates, deliverables, acceptance criteria.

### 3.8 Approval Engine
- **Purpose**: Gate critical decisions behind human approval
- **Inputs**: Decision data, rule evaluation results
- **Outputs**: Approval record with assignee, status, expiry
- **Logic**: Deterministic rules (not AI) decide when approval is needed. Cascades approval status to plan and session.

### 3.9 Task Orchestration
- **Purpose**: Track execution of action plan tasks
- **Inputs**: ActionPlan tasks
- **Outputs**: Task status updates, progress aggregation
- **Logic**: Status transitions: pending → in_progress → review → completed. Blocked by dependencies. Approval gates pause workstream.

### 3.10 Audit & Logging
- **Purpose**: Record every action with before/after state for compliance
- **Inputs**: Action, entity, user, state changes, AI request/response
- **Outputs**: Immutable audit log entries
- **Logic**: Every DB mutation creates an audit_log entry. AI calls logged with full request/response. Queryable per session, user, org.

### 3.11 Admin Config
- **Purpose**: Org-level configuration for rules, thresholds, domains
- **Inputs**: Admin settings
- **Outputs**: rule_configs table entries
- **Logic**: Configurable approval thresholds, confidence minimums, domain-specific rules, scoring dimension weights.

---

## 4. AI AGENT ARCHITECTURE

### 4.1 Intake Agent
- **Role**: Analyze free-text business goal, classify domain and context
- **Input JSON**: `{"user_input": "string", "domain": "string"}`
- **Output JSON**: `IntakeOutput` - domain, goal_type, entities, constraints, ambiguities, initial_context, confidence
- **Failure cases**: Vague input → low confidence, request more info. Unrecognized domain → default to "general". Parse failure → retry with error feedback.

### 4.2 Question Agent
- **Role**: Generate targeted clarifying questions based on information gaps
- **Input JSON**: `{"domain": "str", "goal_type": "str", "context": {}, "answered_summary": [], "gaps": []}`
- **Output JSON**: `QuestionAgentOutput` - questions[], coverage_assessment, sufficient_for_decision
- **Failure cases**: Duplicate questions → deduplicate against answered. Irrelevant questions → coverage assessment flags low relevance. Too many questions → cap at 10.

### 4.3 Validation Agent
- **Role**: Validate answer consistency and completeness
- **Input JSON**: `{"domain": "str", "context": {}, "answers": []}`
- **Output JSON**: `ValidationAgentOutput` - validations[], cross_answer_issues[], overall_valid, readiness_for_decision
- **Failure cases**: Contradictory answers → flag with severity "error". Incomplete coverage → readiness stays below 0.8.

### 4.4 Decision Agent
- **Role**: Generate diverse decision options with trade-offs
- **Input JSON**: `{"domain": "str", "goal": "str", "context": {}, "answers": [], "constraints": []}`
- **Output JSON**: `DecisionAgentOutput` - options[], scoring_dimensions[], recommendation
- **Failure cases**: All options similar → AI instructed to maximize diversity. Unrealistic estimates → rule engine validates ranges. < 2 options → retry.

### 4.5 Scoring Agent
- **Role**: Score each option across weighted dimensions
- **Input JSON**: `{"options": [], "dimensions": [], "context": {}}`
- **Output JSON**: `ScoringAgentOutput` - scores[], ranking[], confidence
- **Failure cases**: Inconsistent weights (don't sum to 1) → normalize. Scores out of range → clamp 0-100. Missing dimensions → retry.

### 4.6 Action Agent
- **Role**: Convert selected option into workstreams and tasks
- **Input JSON**: `{"option": {}, "context": {}, "constraints": [], "timeline": {}}`
- **Output JSON**: `ActionAgentOutput` - title, summary, workstreams[], total_estimated_days, risk_assessment, dependencies[], approval_gates[]
- **Failure cases**: Missing workstreams → AI required to cover all 5 (tech, legal, sales, marketing, ops). Circular dependencies → validation rejects. Empty tasks → retry.

---

## 5. TECH STACK

| Layer | Technology | Justification |
|-------|-----------|---------------|
| Frontend | Next.js 14 + React 18 | SSR, app router, React Server Components, ecosystem |
| State | Zustand | Lightweight, no boilerplate, TypeScript-native |
| Styling | TailwindCSS 3 | Utility-first, rapid prototyping, small bundle |
| Backend | FastAPI | Async-native, auto OpenAPI docs, Pydantic integration |
| ORM | SQLAlchemy 2.0 async | Mature, full PostgreSQL support, async sessions |
| Validation | Pydantic v2 | Fast, used by FastAPI natively, JSON schema generation |
| Database | PostgreSQL 16 | JSONB for flexible schemas, mature, reliable |
| Cache/Queue | Redis 7 | Session cache, rate limiting, future pub/sub |
| AI | Claude API (Anthropic SDK) | Best structured output, large context window, reliable |
| Auth | PyJWT + bcrypt | Simple JWT tokens, proven password hashing |
| Infra | Docker Compose | Single-command dev setup, prod-ready containers |
| HTTP Client | httpx | Async HTTP for frontend API calls |

---

## 6. SYSTEM DESIGN

### 6.1 Services Architecture

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   Next.js    │────▶│   FastAPI    │────▶│  PostgreSQL  │
│   Frontend   │     │   Backend    │     │              │
└──────────────┘     └──────┬───────┘     └──────────────┘
                            │
                     ┌──────┴───────┐
                     │    Redis     │
                     │  (cache/q)   │
                     └──────────────┘
                            │
                     ┌──────┴───────┐
                     │  Claude API  │
                     │  (Anthropic) │
                     └──────────────┘
```

### 6.2 API Design Patterns
- RESTful with consistent `/api/v1/` prefix
- JWT Bearer auth on all protected endpoints
- Pydantic request/response models for validation
- Async DB sessions with auto-commit/rollback
- Dependency injection via FastAPI Depends()

### 6.3 Async Flows
- All DB operations via SQLAlchemy AsyncSession
- Claude API calls are synchronous (Anthropic SDK) wrapped in service layer
- Future: move AI calls to background tasks via Redis queue

### 6.4 Event System (Future)
- Redis pub/sub for real-time status updates
- WebSocket endpoint for frontend live updates
- Event types: session_status_changed, questions_generated, options_ready, approval_needed

### 6.5 Logging Architecture
- Python logging with structured format
- Request/response logging via FastAPI middleware
- AI call logging: full prompt + response stored in audit_logs
- Log levels: DEBUG (dev), INFO (prod), ERROR (always)

### 6.6 Audit Design
- Every state mutation → audit_logs entry
- Fields: org_id, session_id, user_id, action, entity_type, entity_id, before_state, after_state, ai_request, ai_response, ip_address, timestamp
- Immutable (INSERT only, no UPDATE/DELETE)
- Indexed by org, session, user, action, time

---

## 7. DATABASE SCHEMA

Full SQL in `schemas/001_init.sql`. 13 tables:

### Entity Relationship Summary

```
orgs 1──* users
orgs 1──* projects
orgs 1──* rule_configs
orgs 1──* audit_logs

projects 1──* decision_sessions

decision_sessions 1──* questions
decision_sessions 1──* answers
decision_sessions 1──* decision_options
decision_sessions 1──* action_plans
decision_sessions 1──* approvals

questions 1──* answers
questions 1──? questions (parent_question_id)

decision_options 1──* scores
decision_options 1──* action_plans

action_plans 1──* tasks

tasks 1──? tasks (parent_task_id)
```

### Key Design Decisions
- **UUID primary keys**: Globally unique, no sequential ID leakage
- **JSONB columns**: Flexible schema for AI outputs, context, options, rules
- **org_id on sessions**: Multi-tenant isolation at query level
- **Soft state via status enums**: No soft deletes, explicit status machines
- **updated_at triggers**: Automatic timestamp on every UPDATE

---

## 8. API DESIGN

Base URL: `/api/v1`

### 8.1 POST /auth/register
```json
// Request
{"org_name": "Acme Corp", "org_slug": "acme", "email": "admin@acme.com", "name": "Admin", "password": "secure123"}
// Response 201
{"id": "uuid", "org_id": "uuid", "email": "admin@acme.com", "name": "Admin", "role": "owner", "is_active": true}
```

### 8.2 POST /auth/login
```json
// Request
{"email": "admin@acme.com", "password": "secure123"}
// Response 200
{"access_token": "eyJ...", "token_type": "bearer", "user_id": "uuid", "org_id": "uuid", "role": "owner"}
```

### 8.3 POST /decision/start
```json
// Request
{
  "project_id": "uuid",
  "title": "Design stock liquidation model",
  "description": "Need to liquidate $1.5M excess electronics inventory",
  "domain": "general",
  "initial_context": {}
}
// Response 201
{
  "session_id": "uuid",
  "status": "questioning",
  "initial_questions": [
    {
      "id": "uuid",
      "question_text": "What is your target business model?",
      "question_type": "single_choice",
      "category": "business_model",
      "options": [
        {"value": "b2b", "label": "B2B", "description": "Sell to businesses"},
        {"value": "b2c", "label": "B2C", "description": "Sell to consumers"},
        {"value": "hybrid", "label": "Hybrid", "description": "Both B2B and B2C"}
      ],
      "validation_rules": {},
      "is_required": true,
      "display_order": 0
    }
  ],
  "message": "Session started. 7 questions generated for domain: inventory_liquidation"
}
```

### 8.4 GET /decision/{session_id}/status
```json
// Response 200
{
  "session_id": "uuid",
  "status": "questioning",
  "progress": {"percent": 25, "stage": "questioning"},
  "ai_confidence": 0.65,
  "next_action": "answer_questions"
}
```

### 8.5 POST /questions/{session_id}/submit
```json
// Request
{
  "answers": [
    {"question_id": "uuid-1", "value": {"value": "b2b"}, "raw_text": "B2B"},
    {"question_id": "uuid-2", "value": {"value": "hybrid"}, "raw_text": "Hybrid auction and fixed"},
    {"question_id": "uuid-3", "value": {"value": 1500000}, "raw_text": "1.5 million"}
  ]
}
// Response 200
{
  "accepted": ["uuid-1", "uuid-2", "uuid-3"],
  "rejected": [],
  "follow_up_questions": [],
  "session_status": "analyzing",
  "validation_summary": {
    "overall_valid": true,
    "readiness": 0.92,
    "issues": []
  }
}
```

### 8.6 GET /decision/{session_id}/options
```json
// Response 200
{
  "session_id": "uuid",
  "options": [
    {
      "id": "uuid",
      "title": "Online Auction Marketplace",
      "description": "Build a dedicated auction platform...",
      "option_type": "marketplace",
      "rationale": "Maximizes recovery value through competitive bidding...",
      "pros": ["Higher revenue potential", "Market-driven pricing", "Buyer competition"],
      "cons": ["Longer setup time", "Requires critical mass of buyers", "Technology investment"],
      "ai_confidence": 0.82,
      "is_recommended": false,
      "scores": [
        {"dimension": "revenue_potential", "weight": 0.25, "score": 85, "weighted_score": 21.25, "explanation": "..."}
      ],
      "total_weighted_score": 78.5
    }
  ],
  "recommendation": {
    "recommended_option_id": "uuid",
    "confidence": 0.87,
    "reasoning": "Hybrid approach balances revenue optimization with speed...",
    "caveats": ["Requires dual infrastructure", "More complex operations"]
  },
  "scoring_dimensions": ["revenue_potential", "time_to_market", "operational_risk", "scalability", "cost_efficiency"]
}
```

### 8.7 POST /decision/{session_id}/select
```json
// Request
{"option_id": "uuid", "user_notes": "Agreed with hybrid approach", "override_recommendation": false}
// Response 200
{
  "session_id": "uuid",
  "selected_option_id": "uuid",
  "action_plan": {
    "id": "uuid",
    "title": "Hybrid Marketplace Implementation Plan",
    "summary": "...",
    "workstreams": [...],
    "total_estimated_days": 75,
    "status": "approved"
  },
  "requires_approval": false,
  "approval_id": null
}
```

### 8.8 POST /approval/request
```json
// Request
{
  "session_id": "uuid",
  "action_plan_id": "uuid",
  "approval_type": "decision",
  "title": "Approve Hybrid Marketplace Plan",
  "description": "AI confidence: 0.87. Estimated cost: $120K-180K.",
  "assigned_to": "uuid"
}
// Response 201
{
  "id": "uuid",
  "approval_type": "decision",
  "title": "Approve Hybrid Marketplace Plan",
  "status": "pending",
  "requested_by": "uuid",
  "assigned_to": "uuid",
  "decision_data": {},
  "created_at": "2026-04-05T10:00:00Z"
}
```

### 8.9 POST /approval/{approval_id}/respond
```json
// Request
{"status": "approved", "response_note": "Looks good. Proceed with Phase 1."}
// Response 200
{"id": "uuid", "status": "approved", "responded_at": "2026-04-05T12:00:00Z", ...}
```

### 8.10 GET /tasks/{session_id}/plan
Returns full `ActionPlanOut` with nested workstreams and tasks.

### 8.11 POST /tasks/create
```json
// Request
{"action_plan_id": "uuid", "workstream": "technology", "title": "Set up CI/CD pipeline", "description": "...", "priority": "high"}
// Response 201
{"id": "uuid", "workstream": "technology", "title": "Set up CI/CD pipeline", "status": "pending", ...}
```

### 8.12 PATCH /tasks/{task_id}/status
Query param: `?new_status=in_progress`

---

## 9. AI OUTPUT JSON CONTRACTS

All contracts defined in `backend/app/services/ai/contracts.py` and `schemas/ai_contracts.json`.

### 9.1 IntakeOutput
```json
{
  "domain": "inventory_liquidation",
  "goal_type": "operational_design",
  "entities": ["excess inventory", "electronics", "B2B buyers"],
  "constraints_detected": ["$1.5M inventory value", "3-month timeline"],
  "ambiguities": ["pricing model unclear", "geographic scope unknown"],
  "initial_context": {"industry": "electronics", "scale": "mid-market", "urgency": "high", "complexity": "medium"},
  "confidence": 0.72
}
```

### 9.2 QuestionAgentOutput
```json
{
  "questions": [{"question_text": "...", "question_type": "single_choice", "category": "business_model", "options": [...], "validation_rules": {}, "is_required": true, "priority": 1, "rationale": "..."}],
  "coverage_assessment": {"business_model": 0.0, "financials": 0.3, "operations": 0.0, "legal": 0.0, "timeline": 0.5, "overall": 0.16},
  "sufficient_for_decision": false
}
```

### 9.3 ValidationAgentOutput
```json
{
  "validations": [{"question_id": "uuid", "is_valid": true, "issues": [], "suggestion": null, "confidence": 0.95}],
  "cross_answer_issues": [{"question_ids": ["uuid-1", "uuid-3"], "issue": "3-month timeline may be tight for $1.5M inventory", "severity": "warning"}],
  "overall_valid": true,
  "readiness_for_decision": 0.92
}
```

### 9.4 DecisionAgentOutput
```json
{
  "options": [{"title": "...", "description": "...", "option_type": "...", "rationale": "...", "pros": [], "cons": [], "constraints": [], "requirements": [], "estimated_cost": {"min_amount": 80000, "max_amount": 120000, "currency": "USD", "breakdown": {}}, "estimated_timeline": {"min_days": 60, "max_days": 90, "phases": []}, "confidence": 0.82}],
  "scoring_dimensions": [{"name": "revenue_potential", "weight": 0.25, "description": "..."}],
  "recommendation": {"recommended_index": 2, "confidence": 0.87, "reasoning": "...", "caveats": []}
}
```

### 9.5 ScoringAgentOutput
```json
{
  "scores": [{"option_index": 0, "dimension_scores": [{"dimension": "revenue_potential", "score": 85, "weight": 0.25, "weighted_score": 21.25, "explanation": "...", "evidence": ["..."]}], "total_weighted_score": 78.5}],
  "ranking": [2, 0, 1],
  "confidence": 0.85
}
```

### 9.6 ActionAgentOutput
```json
{
  "title": "Hybrid Marketplace Implementation Plan",
  "summary": "...",
  "workstreams": [{"name": "technology", "description": "...", "estimated_days": 45, "tasks": [{"title": "...", "description": "...", "task_type": "action", "priority": "high", "estimated_hours": 40, "dependencies": [], "deliverables": [], "acceptance_criteria": []}]}],
  "total_estimated_days": 75,
  "risk_assessment": {"risks": [{"description": "...", "severity": "medium", "mitigation": "..."}], "overall_risk": "medium"},
  "dependencies": [{"from_task": "Platform MVP", "to_task": "Sales outreach", "type": "finish_to_start"}],
  "approval_gates": [{"name": "Budget approval", "trigger": "Before development starts", "approver_role": "admin"}]
}
```

---

## 10. RULE ENGINE DESIGN

Implementation: `backend/app/services/engines/rule_engine.py`

### 10.1 When Rules Override AI
| Rule | Condition | Action |
|------|-----------|--------|
| Low confidence gate | `ai_confidence < 0.7` | Block decision, request more info |
| Approval threshold | `ai_confidence < 0.85` | Require human approval |
| Budget gate | `estimated_cost > org.max_auto_approve` | Require admin approval |
| Override protection | User selects non-recommended option | Require approval |
| Domain-specific | Configurable per org via `rule_configs` table | Custom actions |

### 10.2 Confidence Thresholds
- **< 0.7**: AI output considered unreliable. System requests more information. Decision generation blocked.
- **0.7 - 0.85**: AI output acceptable but requires human approval before execution.
- **> 0.85**: Auto-approved (unless budget or override rules trigger).

### 10.3 Approval Triggers
1. AI confidence below `AI_APPROVAL_REQUIRED_BELOW` (default 0.85)
2. User overrides AI recommendation
3. Estimated cost exceeds org auto-approval budget
4. Domain-specific rules in `rule_configs` table
5. Task type is `approval_gate`

### 10.4 Invalid Output Handling
1. Claude response fails JSON parse → retry with parse error as context (max 3)
2. Claude response fails Pydantic validation → retry with schema + validation error
3. All retries fail → raise ValueError, session stays in current state
4. Scores out of range → clamp 0-100
5. Missing required fields → retry with explicit schema reminder

---

## 11. SECURITY

### 11.1 RBAC
| Role | Permissions |
|------|------------|
| `owner` | Full access, manage org, manage users, manage rules |
| `admin` | Manage users, approve decisions, configure rules |
| `manager` | Start decisions, approve assigned, manage tasks |
| `member` | Start decisions, answer questions, view results |
| `viewer` | Read-only access to decisions and plans |

Hierarchy: owner(5) > admin(4) > manager(3) > member(2) > viewer(1)

### 11.2 Audit Trail
- Every API mutation logged to `audit_logs`
- Fields: before_state, after_state (full JSONB snapshots)
- AI interactions: full prompt and response logged
- Immutable: no UPDATE or DELETE on audit_logs
- Retention: configurable per org (default: indefinite)

### 11.3 Data Protection
- Passwords: bcrypt hashed (passlib)
- Tokens: JWT with configurable expiry (default 60 min)
- API key: Anthropic key stored in env, never in DB
- CORS: restricted to frontend origin
- SQL injection: prevented by SQLAlchemy parameterized queries
- XSS: React auto-escapes, no dangerouslySetInnerHTML

### 11.4 Document Isolation (Multi-Tenant)
- Every query includes `org_id` filter
- Sessions, questions, options, plans, tasks — all have org_id or session.org_id
- No cross-org data access possible through API
- API extracts org_id from JWT — user cannot specify a different org

---

## 12. MVP SCOPE

### INCLUDED
- User auth (register, login, JWT)
- Single decision flow (intake → questions → options → action plan)
- AI question generation (5-10 per round)
- AI decision generation (3-5 options)
- Weighted multi-dimension scoring
- AI recommendation with confidence
- Action plan generation with 5 workstreams
- Task creation and status tracking
- Basic approval workflow
- Rule engine (confidence threshold, budget gate, override protection)
- Audit logging
- Single org (multi-tenant ready)
- Docker Compose dev environment
- PostgreSQL + Redis

### EXCLUDED (Post-MVP)
- Real-time collaboration / WebSockets
- External integrations (Jira, Slack, email notifications)
- Custom AI model fine-tuning
- Advanced analytics / dashboards
- Multi-language support
- Mobile app
- File upload processing (documents, spreadsheets)
- SSO / OAuth providers
- Billing / subscription management
- Version history / decision comparison
- Template library for common decisions

---

## 13. DELIVERY PLAN

### Phase 1: Foundation (Weeks 1-2)
- Database schema, migrations
- FastAPI app structure, auth endpoints
- Core models and DB session management
- Docker Compose environment
- Basic health check and API docs

### Phase 2: AI Core (Weeks 3-4)
- Claude service wrapper with structured output
- All 6 prompt templates
- Pydantic AI contracts
- Decision service (full lifecycle)
- Rule engine
- Question, validation, decision, scoring, action agents

### Phase 3: Frontend + Workflows (Weeks 5-6)
- Next.js app with TailwindCSS
- Goal intake UI
- Question panel (all question types)
- Options panel with scoring visualization
- Action plan panel with task management
- Approval workflow UI
- Progress tracking

### Phase 4: Polish + Deploy (Weeks 7-8)
- Error handling and edge cases
- Audit logging integration
- Seed data and demo mode
- API documentation
- Integration tests
- Deployment config (production Docker, env management)
- Security review

---

## 14. SPRINT PLAN

| Week | Focus | Deliverables |
|------|-------|-------------|
| 1 | DB + Auth | Schema deployed, user registration/login working, JWT auth |
| 2 | Core API | Decision, question, task, approval endpoints scaffolded |
| 3 | AI Integration | Claude service, intake + question agents working end-to-end |
| 4 | Decision Flow | Decision + scoring + action agents, full lifecycle in API |
| 5 | Frontend Core | Next.js app, intake form, question panel, options display |
| 6 | Frontend Complete | Action plan UI, approval UI, progress tracking, state management |
| 7 | Integration | End-to-end flow working, audit logging, rule engine tuned |
| 8 | Ship | Bug fixes, security review, demo data, documentation, deploy |

---

## 15. CODEBASE STRUCTURE

```
decisionhub/
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .env.example
│   ├── agents/
│   │   ├── __init__.py
│   │   └── orchestrator.py          # 6 AI agents + orchestrator
│   └── app/
│       ├── __init__.py
│       ├── main.py                   # FastAPI app entrypoint
│       ├── api/
│       │   └── v1/
│       │       ├── deps.py           # Auth + service dependencies
│       │       ├── router.py         # Combined API router
│       │       └── endpoints/
│       │           ├── auth.py       # Register, login
│       │           ├── decisions.py  # Start, status, options, select
│       │           ├── questions.py  # Get, generate, submit answers
│       │           ├── tasks.py      # Action plan, create/update tasks
│       │           └── approvals.py  # Request, pending, respond
│       ├── core/
│       │   ├── config.py             # Pydantic Settings (env-based)
│       │   └── security.py           # JWT, bcrypt, RBAC
│       ├── db/
│       │   └── session.py            # AsyncSession factory
│       ├── models/
│       │   ├── __init__.py           # All model exports
│       │   ├── base.py               # Base, UUID mixin, timestamp mixin
│       │   ├── user.py               # Org, User
│       │   └── decision.py           # All decision domain models
│       ├── schemas/
│       │   ├── auth.py               # Login/register schemas
│       │   └── decision.py           # All API request/response schemas
│       └── services/
│           ├── decision_service.py   # Core orchestration logic
│           ├── approval_service.py   # Approval workflow logic
│           ├── audit_service.py      # Audit trail logging
│           ├── ai/
│           │   ├── claude_service.py  # Claude API wrapper
│           │   ├── contracts.py       # AI input/output Pydantic models
│           │   └── prompts.py         # All prompt templates
│           └── engines/
│               └── rule_engine.py     # Deterministic rule evaluation
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   ├── postcss.config.js
│   ├── next.config.js
│   └── src/
│       ├── app/
│       │   ├── globals.css
│       │   ├── layout.tsx            # Root layout with header
│       │   └── page.tsx              # Main decision flow page
│       ├── components/
│       │   ├── ProgressBar.tsx       # Session progress indicator
│       │   ├── QuestionPanel.tsx     # Dynamic question form
│       │   ├── OptionsPanel.tsx      # Decision options with scores
│       │   └── ActionPlanPanel.tsx   # Workstream/task management
│       ├── lib/
│       │   ├── api.ts               # Axios API client
│       │   └── store.ts             # Zustand state management
│       └── types/
│           └── decision.ts          # TypeScript type definitions
├── schemas/
│   ├── 001_init.sql                 # Full PostgreSQL schema
│   └── ai_contracts.json            # JSON Schema for AI outputs
├── scripts/
│   └── seed_demo.py                 # Demo data seeder
├── docs/
│   ├── DESIGN.md                    # This document
│   └── sample_flow.json             # Complete example flow
├── docker-compose.yml               # Full dev environment
└── .gitignore
```

---

## 16. BACKEND CODE

### Architecture Flow
```
HTTP Request → FastAPI Router → Endpoint Function
  → Depends(get_current_user)  [JWT validation]
  → Depends(get_decision_service)  [DB + Claude injection]
  → DecisionService method  [business logic]
    → ClaudeService.generate_structured()  [AI call]
      → PromptTemplates  [prompt selection]
      → Pydantic Contract Model  [output validation]
    → RuleEngine  [deterministic rules]
    → SQLAlchemy AsyncSession  [DB operations]
  → Pydantic Response Schema  [serialization]
→ HTTP Response
```

### Key Files

**`backend/app/main.py`**: FastAPI app with CORS, router mounting, health check.

**`backend/app/core/config.py`**: All config via env vars with Pydantic Settings. Includes AI thresholds, DB pool sizes, JWT expiry.

**`backend/app/services/decision_service.py`**: Core orchestration. 400+ lines. Methods: `start_session`, `submit_answers`, `get_or_generate_options`, `select_option`. Coordinates AI agents, DB persistence, rule evaluation, status transitions.

**`backend/app/services/ai/claude_service.py`**: Claude API wrapper. `generate_structured()` calls Claude, extracts JSON, validates against Pydantic model, retries on failure with error context. `_extract_json()` handles markdown code blocks.

**`backend/agents/orchestrator.py`**: 6 agent classes + AgentOrchestrator. Each agent wraps a prompt template + contract model. Orchestrator provides high-level methods for each lifecycle stage.

---

## 17. AI ORCHESTRATION LAYER

### 17.1 ClaudeService
Located at `backend/app/services/ai/claude_service.py`.

```python
async def generate_structured(self, prompt, system_prompt, response_model, context=None) -> T:
    # 1. Build messages
    # 2. Call Claude API
    # 3. Extract JSON from response (handles ```json blocks)
    # 4. Validate with response_model.model_validate_json()
    # 5. On failure: append error to messages, retry
    # 6. Max 3 retries, then raise ValueError
```

### 17.2 Prompt Templates
Located at `backend/app/services/ai/prompts.py`. 6 templates:

- `INTAKE_PROMPT` → IntakeOutput
- `QUESTION_PROMPT` → QuestionAgentOutput
- `VALIDATION_PROMPT` → ValidationAgentOutput
- `DECISION_PROMPT` → DecisionAgentOutput
- `SCORING_PROMPT` → ScoringAgentOutput
- `ACTION_PROMPT` → ActionAgentOutput

All templates enforce: "Respond ONLY in valid JSON matching this schema."

### 17.3 Structured Output Enforcement
1. System prompt mandates JSON-only response
2. User prompt includes exact schema
3. Response parsed with `_extract_json()` (strips markdown)
4. Validated with Pydantic `model_validate_json()`
5. On ValidationError: error message + schema fed back to Claude
6. On JSONDecodeError: same retry mechanism

### 17.4 Retry Logic
```
Attempt 1: prompt → Claude → parse → validate → success ✓
Attempt 1 fail: error → append to messages
Attempt 2: original + error + "fix your output" → Claude → parse → validate
...up to 3 attempts
Final fail: ValueError raised, session state unchanged
```

---

## 18. SAMPLE FLOW

User enters: **"Design stock liquidation model"**

### Step 1: Intake Analysis
AI classifies domain, identifies gaps. See `docs/sample_flow.json` for full JSON.

### Step 2: Question Generation
AI generates 7 questions covering business model, pricing, inventory value, payment, timeline, legal, product categories.

### Step 3: User Answers
User selects B2B, hybrid pricing, $1.5M inventory, escrow+deposit, 3 months, US/EU, electronics+industrial.

### Step 4: Validation
All answers valid. One warning: "3-month timeline may be tight for $1.5M inventory." Readiness: 0.92.

### Step 5: Decision Options
3 options generated:
1. **Online Auction Marketplace** - Higher revenue (est. 70-85% recovery), longer setup (90 days)
2. **Fixed-Price Bulk Liquidation** - Faster (30 days), lower recovery (40-55%)
3. **Hybrid Marketplace** - Auction for high-value items, fixed for bulk. Best balance. (75 days)

### Step 6: Scoring
Dimensions: revenue_potential (0.25), time_to_market (0.20), operational_risk (0.20), scalability (0.20), cost_efficiency (0.15)

| Option | Revenue | Speed | Risk | Scale | Cost | Total |
|--------|---------|-------|------|-------|------|-------|
| Auction | 85 | 45 | 60 | 80 | 55 | 66.75 |
| Fixed | 40 | 90 | 85 | 50 | 80 | 67.50 |
| Hybrid | 78 | 65 | 65 | 85 | 60 | **71.45** |

### Step 7: Recommendation
Hybrid recommended (confidence: 0.87). Caveats: dual infrastructure needed, more complex ops, requires both buyer types.

### Step 8: Action Plan (5 workstreams, 75 days)
- **Technology** (45 days): Platform architecture, auction engine, payment integration, testing
- **Legal** (30 days): Terms of service, escrow agreements, regulatory compliance
- **Sales** (40 days): Buyer outreach, seller onboarding, partnership development
- **Marketing** (35 days): Brand positioning, channel strategy, launch campaign
- **Operations** (50 days): Warehouse logistics, quality assurance, customer support setup

---

## 19. RISKS

### Technical Risks
| Risk | Severity | Mitigation |
|------|----------|------------|
| AI output inconsistency | High | Pydantic contracts + retry logic + schema enforcement |
| Claude API latency (2-5s per call) | Medium | Show progress indicators, async where possible |
| Schema drift between AI contracts and DB | Medium | Single source of truth (Pydantic models), integration tests |
| Database performance with JSONB queries | Low | Indexes on key fields, avoid deep JSONB queries |

### AI Risks
| Risk | Severity | Mitigation |
|------|----------|------------|
| Hallucinated options/numbers | High | Rule engine validates ranges, human approval gate |
| Confidence miscalibration | Medium | Track actual outcomes vs confidence, tune thresholds |
| Prompt injection via user input | Medium | System prompt hardcoded, user input in user message only |
| Inconsistent scoring across calls | Medium | Fixed dimensions and weights, explicit rubric in prompt |

### Product Risks
| Risk | Severity | Mitigation |
|------|----------|------------|
| User trust in AI decisions | High | Transparent scoring, show reasoning, always allow override |
| Decision quality for niche domains | Medium | Domain-specific prompt templates, configurable rules |
| Adoption friction (too many questions) | Medium | AI minimizes questions, shows coverage progress |
| Over-reliance on AI recommendations | Low | Approval gates, audit trail, human always in the loop |

---

## 20. FINAL RECOMMENDATION

### Start Vertical, Then Generalize
Launch with **stock liquidation / excess inventory** as the wedge vertical. It has clear decision structures, quantifiable outcomes, and measurable success metrics (recovery rate, time-to-liquidate). Once proven, expand to procurement, pricing strategy, market entry — the engine is domain-agnostic by design.

### Model Strategy
Use **Claude Sonnet** for all agents in MVP. It's fast (1-3s), cheap, and accurate enough for structured output. Reserve **Claude Opus** for complex decision generation when confidence matters most. The `CLAUDE_MODEL` config makes switching trivial.

### Ship in 4 Weeks
Weeks 1-2: Backend + AI core. Weeks 3-4: Frontend + integration. This is achievable because:
- Database schema is complete
- All API endpoints are scaffolded
- AI prompts and contracts are defined
- Frontend components are functional

### Non-Negotiables
1. **Human approval gate** — AI never executes without human sign-off on critical paths
2. **Structured output only** — No free-text AI responses anywhere in the system
3. **Audit everything** — Every decision, every AI call, every state change logged
4. **Multi-tenant from day one** — org_id isolation on every query, no shortcuts

### What Matters Most
The value is not in the AI — it's in the **decision structure**. Questions, options, scores, trade-offs, action plans. If Claude disappeared tomorrow, the structured decision framework would still be valuable with manual input. The AI accelerates, but the architecture captures and executes.

Build the structure right. The AI will keep getting better.
