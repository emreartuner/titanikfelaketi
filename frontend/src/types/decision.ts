/**
 * TypeScript types matching backend Pydantic schemas.
 */

export type SessionStatus =
  | "intake" | "questioning" | "validating" | "analyzing"
  | "scoring" | "recommending" | "pending_approval"
  | "approved" | "executing" | "completed" | "cancelled";

export type QuestionType =
  | "single_choice" | "multi_choice" | "text" | "number"
  | "range" | "boolean" | "date" | "file_upload" | "matrix";

export type TaskPriority = "critical" | "high" | "medium" | "low";

export interface QuestionOption {
  value: string;
  label: string;
  description?: string;
}

export interface Question {
  id: string;
  question_text: string;
  question_type: QuestionType;
  category: string;
  options: QuestionOption[];
  validation_rules: Record<string, unknown>;
  is_required: boolean;
  display_order: number;
  depends_on?: Record<string, unknown>;
}

export interface DecisionOption {
  id: string;
  title: string;
  description: string;
  option_type?: string;
  rationale: string;
  pros: string[];
  cons: string[];
  constraints: string[];
  requirements: string[];
  estimated_cost?: {
    min_amount: number;
    max_amount: number;
    currency: string;
    breakdown: Record<string, unknown>;
  };
  estimated_timeline?: {
    min_days: number;
    max_days: number;
    phases: Record<string, unknown>[];
  };
  ai_confidence: number;
  is_recommended: boolean;
  scores: Score[];
  total_weighted_score?: number;
}

export interface Score {
  dimension: string;
  weight: number;
  score: number;
  weighted_score: number;
  explanation: string;
}

export interface Recommendation {
  recommended_option_id: string;
  confidence: number;
  reasoning: string;
  caveats: string[];
}

export interface Task {
  id: string;
  workstream: string;
  title: string;
  description: string;
  task_type: string;
  priority: TaskPriority;
  status: string;
  assigned_to?: string;
  estimated_hours?: number;
  due_date?: string;
  dependencies: Record<string, unknown>[];
}

export interface Workstream {
  name: string;
  description: string;
  tasks: Task[];
  estimated_days: number;
}

export interface ActionPlan {
  id: string;
  title: string;
  summary: string;
  workstreams: Workstream[];
  total_estimated_days?: number;
  total_estimated_cost?: Record<string, unknown>;
  risk_assessment: Record<string, unknown>;
  dependencies: Record<string, unknown>[];
  status: string;
}

export interface Approval {
  id: string;
  approval_type: string;
  title: string;
  description: string;
  status: string;
  requested_by: string;
  assigned_to: string;
  decision_data: Record<string, unknown>;
  created_at: string;
  responded_at?: string;
}
