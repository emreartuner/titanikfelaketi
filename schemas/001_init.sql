-- DecisionHub AI - Database Schema
-- PostgreSQL 15+
-- Multi-tenant SaaS architecture

-- Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- =============================================================================
-- TENANT & USER MANAGEMENT
-- =============================================================================

CREATE TABLE orgs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    plan VARCHAR(50) NOT NULL DEFAULT 'free' CHECK (plan IN ('free', 'starter', 'pro', 'enterprise')),
    settings JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    email VARCHAR(255) NOT NULL,
    name VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'member' CHECK (role IN ('owner', 'admin', 'manager', 'member', 'viewer')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_login_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(org_id, email)
);

CREATE INDEX idx_users_org_id ON users(org_id);
CREATE INDEX idx_users_email ON users(email);

-- =============================================================================
-- PROJECT & DECISION SESSIONS
-- =============================================================================

CREATE TABLE projects (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    domain VARCHAR(100) NOT NULL DEFAULT 'general',
    status VARCHAR(50) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived', 'completed')),
    settings JSONB NOT NULL DEFAULT '{}',
    created_by UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_projects_org_id ON projects(org_id);

CREATE TABLE decision_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    title VARCHAR(500) NOT NULL,
    description TEXT,
    domain VARCHAR(100) NOT NULL DEFAULT 'general',
    goal_type VARCHAR(100),
    status VARCHAR(50) NOT NULL DEFAULT 'intake' CHECK (status IN (
        'intake', 'questioning', 'validating', 'analyzing',
        'scoring', 'recommending', 'pending_approval',
        'approved', 'executing', 'completed', 'cancelled'
    )),
    context JSONB NOT NULL DEFAULT '{}',
    intake_data JSONB NOT NULL DEFAULT '{}',
    ai_confidence DECIMAL(5,4),
    started_by UUID NOT NULL REFERENCES users(id),
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_sessions_project_id ON decision_sessions(project_id);
CREATE INDEX idx_sessions_org_id ON decision_sessions(org_id);
CREATE INDEX idx_sessions_status ON decision_sessions(status);

-- =============================================================================
-- QUESTION & ANSWER ENGINE
-- =============================================================================

CREATE TABLE questions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID NOT NULL REFERENCES decision_sessions(id) ON DELETE CASCADE,
    parent_question_id UUID REFERENCES questions(id),
    question_text TEXT NOT NULL,
    question_type VARCHAR(50) NOT NULL CHECK (question_type IN (
        'single_choice', 'multi_choice', 'text', 'number',
        'range', 'boolean', 'date', 'file_upload', 'matrix'
    )),
    category VARCHAR(100) NOT NULL,
    options JSONB DEFAULT '[]',
    validation_rules JSONB DEFAULT '{}',
    is_required BOOLEAN NOT NULL DEFAULT TRUE,
    display_order INTEGER NOT NULL DEFAULT 0,
    depends_on JSONB DEFAULT NULL,
    ai_generated BOOLEAN NOT NULL DEFAULT TRUE,
    status VARCHAR(50) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'answered', 'skipped', 'invalidated')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_questions_session_id ON questions(session_id);
CREATE INDEX idx_questions_status ON questions(status);

CREATE TABLE answers (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    question_id UUID NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    session_id UUID NOT NULL REFERENCES decision_sessions(id) ON DELETE CASCADE,
    answered_by UUID NOT NULL REFERENCES users(id),
    value JSONB NOT NULL,
    raw_text TEXT,
    validated BOOLEAN NOT NULL DEFAULT FALSE,
    validation_result JSONB DEFAULT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_answers_question_id ON answers(question_id);
CREATE INDEX idx_answers_session_id ON answers(session_id);

-- =============================================================================
-- DECISION ENGINE
-- =============================================================================

CREATE TABLE decision_options (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID NOT NULL REFERENCES decision_sessions(id) ON DELETE CASCADE,
    title VARCHAR(500) NOT NULL,
    description TEXT NOT NULL,
    option_type VARCHAR(100),
    rationale TEXT NOT NULL,
    pros JSONB NOT NULL DEFAULT '[]',
    cons JSONB NOT NULL DEFAULT '[]',
    constraints JSONB NOT NULL DEFAULT '[]',
    requirements JSONB NOT NULL DEFAULT '[]',
    estimated_cost JSONB DEFAULT NULL,
    estimated_timeline JSONB DEFAULT NULL,
    ai_confidence DECIMAL(5,4) NOT NULL,
    is_recommended BOOLEAN NOT NULL DEFAULT FALSE,
    display_order INTEGER NOT NULL DEFAULT 0,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_options_session_id ON decision_options(session_id);

CREATE TABLE scores (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    option_id UUID NOT NULL REFERENCES decision_options(id) ON DELETE CASCADE,
    session_id UUID NOT NULL REFERENCES decision_sessions(id) ON DELETE CASCADE,
    dimension VARCHAR(100) NOT NULL,
    weight DECIMAL(5,4) NOT NULL DEFAULT 1.0,
    score DECIMAL(5,2) NOT NULL,
    weighted_score DECIMAL(7,4) NOT NULL,
    explanation TEXT NOT NULL,
    evidence JSONB DEFAULT '[]',
    scored_by VARCHAR(50) NOT NULL DEFAULT 'ai' CHECK (scored_by IN ('ai', 'human', 'rule')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_scores_option_id ON scores(option_id);
CREATE INDEX idx_scores_session_id ON scores(session_id);

-- =============================================================================
-- ACTION & TASK ENGINE
-- =============================================================================

CREATE TABLE action_plans (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID NOT NULL REFERENCES decision_sessions(id) ON DELETE CASCADE,
    option_id UUID NOT NULL REFERENCES decision_options(id) ON DELETE CASCADE,
    title VARCHAR(500) NOT NULL,
    summary TEXT NOT NULL,
    workstreams JSONB NOT NULL DEFAULT '[]',
    total_estimated_days INTEGER,
    total_estimated_cost JSONB DEFAULT NULL,
    risk_assessment JSONB NOT NULL DEFAULT '{}',
    dependencies JSONB NOT NULL DEFAULT '[]',
    status VARCHAR(50) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'pending_approval', 'approved', 'in_progress', 'completed', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_action_plans_session_id ON action_plans(session_id);

CREATE TABLE tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    action_plan_id UUID NOT NULL REFERENCES action_plans(id) ON DELETE CASCADE,
    session_id UUID NOT NULL REFERENCES decision_sessions(id) ON DELETE CASCADE,
    parent_task_id UUID REFERENCES tasks(id),
    workstream VARCHAR(100) NOT NULL,
    title VARCHAR(500) NOT NULL,
    description TEXT NOT NULL,
    task_type VARCHAR(50) NOT NULL DEFAULT 'action' CHECK (task_type IN ('action', 'milestone', 'review', 'approval_gate', 'automated')),
    priority VARCHAR(20) NOT NULL DEFAULT 'medium' CHECK (priority IN ('critical', 'high', 'medium', 'low')),
    status VARCHAR(50) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'in_progress', 'blocked', 'review', 'completed', 'cancelled')),
    assigned_to UUID REFERENCES users(id),
    estimated_hours DECIMAL(7,2),
    actual_hours DECIMAL(7,2),
    due_date DATE,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    dependencies JSONB NOT NULL DEFAULT '[]',
    output JSONB DEFAULT NULL,
    display_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_tasks_action_plan_id ON tasks(action_plan_id);
CREATE INDEX idx_tasks_session_id ON tasks(session_id);
CREATE INDEX idx_tasks_assigned_to ON tasks(assigned_to);
CREATE INDEX idx_tasks_status ON tasks(status);
CREATE INDEX idx_tasks_workstream ON tasks(workstream);

-- =============================================================================
-- APPROVAL ENGINE
-- =============================================================================

CREATE TABLE approvals (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID NOT NULL REFERENCES decision_sessions(id) ON DELETE CASCADE,
    action_plan_id UUID REFERENCES action_plans(id),
    task_id UUID REFERENCES tasks(id),
    approval_type VARCHAR(50) NOT NULL CHECK (approval_type IN ('decision', 'action_plan', 'task', 'budget', 'legal')),
    title VARCHAR(500) NOT NULL,
    description TEXT NOT NULL,
    requested_by UUID NOT NULL REFERENCES users(id),
    assigned_to UUID NOT NULL REFERENCES users(id),
    status VARCHAR(50) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected', 'deferred', 'expired')),
    priority VARCHAR(20) NOT NULL DEFAULT 'medium',
    decision_data JSONB NOT NULL DEFAULT '{}',
    response_note TEXT,
    responded_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_approvals_session_id ON approvals(session_id);
CREATE INDEX idx_approvals_assigned_to ON approvals(assigned_to);
CREATE INDEX idx_approvals_status ON approvals(status);

-- =============================================================================
-- AUDIT & LOGGING
-- =============================================================================

CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    session_id UUID REFERENCES decision_sessions(id),
    user_id UUID REFERENCES users(id),
    action VARCHAR(100) NOT NULL,
    entity_type VARCHAR(100) NOT NULL,
    entity_id UUID,
    before_state JSONB,
    after_state JSONB,
    ai_request JSONB,
    ai_response JSONB,
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_org_id ON audit_logs(org_id);
CREATE INDEX idx_audit_session_id ON audit_logs(session_id);
CREATE INDEX idx_audit_user_id ON audit_logs(user_id);
CREATE INDEX idx_audit_action ON audit_logs(action);
CREATE INDEX idx_audit_created_at ON audit_logs(created_at);

-- =============================================================================
-- RULE ENGINE CONFIGURATION
-- =============================================================================

CREATE TABLE rule_configs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_id UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    domain VARCHAR(100) NOT NULL DEFAULT 'general',
    rule_type VARCHAR(50) NOT NULL CHECK (rule_type IN ('approval_threshold', 'confidence_minimum', 'override', 'validation', 'routing')),
    name VARCHAR(255) NOT NULL,
    condition JSONB NOT NULL,
    action JSONB NOT NULL,
    priority INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_rules_org_domain ON rule_configs(org_id, domain);

-- =============================================================================
-- HELPER: Updated_at trigger
-- =============================================================================

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply trigger to all tables with updated_at
DO $$
DECLARE
    t TEXT;
BEGIN
    FOR t IN
        SELECT table_name FROM information_schema.columns
        WHERE column_name = 'updated_at'
        AND table_schema = 'public'
    LOOP
        EXECUTE format('
            CREATE TRIGGER set_updated_at
            BEFORE UPDATE ON %I
            FOR EACH ROW
            EXECUTE FUNCTION update_updated_at_column()',
            t
        );
    END LOOP;
END;
$$;
