/**
 * Global state management with Zustand.
 */

import { create } from "zustand";
import type {
  SessionStatus,
  Question,
  DecisionOption,
  ActionPlan,
  Recommendation,
} from "@/types/decision";

interface DecisionState {
  // Session
  sessionId: string | null;
  status: SessionStatus | null;
  progress: number;

  // Questions
  questions: Question[];
  answers: Record<string, { value: unknown; raw_text?: string }>;

  // Options
  options: DecisionOption[];
  recommendation: Recommendation | null;
  selectedOptionId: string | null;

  // Action Plan
  actionPlan: ActionPlan | null;

  // Actions
  setSession: (id: string, status: SessionStatus) => void;
  setQuestions: (questions: Question[]) => void;
  setAnswer: (questionId: string, value: unknown, rawText?: string) => void;
  setOptions: (options: DecisionOption[], recommendation: Recommendation) => void;
  selectOption: (optionId: string) => void;
  setActionPlan: (plan: ActionPlan) => void;
  setProgress: (percent: number) => void;
  reset: () => void;
}

export const useDecisionStore = create<DecisionState>((set) => ({
  sessionId: null,
  status: null,
  progress: 0,
  questions: [],
  answers: {},
  options: [],
  recommendation: null,
  selectedOptionId: null,
  actionPlan: null,

  setSession: (id, status) => set({ sessionId: id, status }),
  setQuestions: (questions) => set({ questions }),
  setAnswer: (questionId, value, rawText) =>
    set((state) => ({
      answers: { ...state.answers, [questionId]: { value, raw_text: rawText } },
    })),
  setOptions: (options, recommendation) => set({ options, recommendation }),
  selectOption: (optionId) => set({ selectedOptionId: optionId }),
  setActionPlan: (plan) => set({ actionPlan: plan }),
  setProgress: (percent) => set({ progress: percent }),
  reset: () =>
    set({
      sessionId: null, status: null, progress: 0,
      questions: [], answers: {}, options: [],
      recommendation: null, selectedOptionId: null, actionPlan: null,
    }),
}));
