/**
 * API client for DecisionHub backend.
 */

import axios from "axios";

const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1",
  headers: { "Content-Type": "application/json" },
});

// Attach auth token
api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// --- Decision APIs ---

export const decisionApi = {
  start: (data: {
    project_id: string;
    title: string;
    description?: string;
    domain?: string;
    initial_context?: Record<string, unknown>;
  }) => api.post("/decision/start", data),

  getStatus: (sessionId: string) =>
    api.get(`/decision/${sessionId}/status`),

  getOptions: (sessionId: string) =>
    api.get(`/decision/${sessionId}/options`),

  selectOption: (sessionId: string, data: {
    option_id: string;
    user_notes?: string;
    override_recommendation?: boolean;
  }) => api.post(`/decision/${sessionId}/select`, data),
};

// --- Question APIs ---

export const questionApi = {
  getPending: (sessionId: string) =>
    api.get(`/questions/${sessionId}`),

  generate: (sessionId: string) =>
    api.post(`/questions/${sessionId}/generate`),

  submitAnswers: (sessionId: string, data: {
    answers: Array<{
      question_id: string;
      value: Record<string, unknown>;
      raw_text?: string;
    }>;
  }) => api.post(`/questions/${sessionId}/submit`, data),
};

// --- Task APIs ---

export const taskApi = {
  getActionPlan: (sessionId: string) =>
    api.get(`/tasks/${sessionId}/plan`),

  create: (data: {
    action_plan_id: string;
    workstream: string;
    title: string;
    description: string;
    priority?: string;
  }) => api.post("/tasks/create", data),

  updateStatus: (taskId: string, status: string) =>
    api.patch(`/tasks/${taskId}/status`, null, { params: { new_status: status } }),
};

// --- Approval APIs ---

export const approvalApi = {
  request: (data: {
    session_id: string;
    action_plan_id?: string;
    approval_type: string;
    title: string;
    description: string;
    assigned_to: string;
  }) => api.post("/approval/request", data),

  getPending: () => api.get("/approval/pending"),

  respond: (approvalId: string, data: {
    status: "approved" | "rejected" | "deferred";
    response_note?: string;
  }) => api.post(`/approval/${approvalId}/respond`, data),
};

export default api;
