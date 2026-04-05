"use client";

import { useState } from "react";
import { useDecisionStore } from "@/lib/store";
import { decisionApi, questionApi } from "@/lib/api";
import { QuestionPanel } from "@/components/QuestionPanel";
import { OptionsPanel } from "@/components/OptionsPanel";
import { ActionPlanPanel } from "@/components/ActionPlanPanel";
import { ProgressBar } from "@/components/ProgressBar";

export default function HomePage() {
  const store = useDecisionStore();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [loading, setLoading] = useState(false);

  const startSession = async () => {
    if (!title.trim()) return;
    setLoading(true);
    try {
      const { data } = await decisionApi.start({
        project_id: "00000000-0000-0000-0000-000000000001", // demo project
        title,
        description,
        domain: "general",
      });
      store.setSession(data.session_id, data.status);
      store.setQuestions(data.initial_questions);
      store.setProgress(25);
    } catch (err) {
      console.error("Failed to start session:", err);
    } finally {
      setLoading(false);
    }
  };

  // Render based on session status
  if (!store.sessionId) {
    return (
      <div className="max-w-2xl mx-auto">
        <div className="bg-white rounded-lg shadow-sm p-8">
          <h2 className="text-2xl font-bold mb-2">Start a Decision</h2>
          <p className="text-gray-500 mb-6">
            Describe your business goal. The AI will ask clarifying questions,
            generate options, score them, and produce an action plan.
          </p>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-1">Decision Title</label>
              <input
                type="text"
                className="w-full border rounded-lg px-4 py-2"
                placeholder="e.g., Design stock liquidation model"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Description (optional)</label>
              <textarea
                className="w-full border rounded-lg px-4 py-2 h-24"
                placeholder="Add more context about your goal..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
            <button
              onClick={startSession}
              disabled={loading || !title.trim()}
              className="w-full bg-blue-600 text-white rounded-lg px-4 py-3 font-medium hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? "Starting..." : "Start Decision Session"}
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <ProgressBar percent={store.progress} status={store.status!} />

      {(store.status === "questioning" || store.status === "validating") && (
        <QuestionPanel />
      )}

      {(store.status === "analyzing" || store.status === "scoring" || store.status === "recommending") && (
        <OptionsPanel />
      )}

      {(store.status === "approved" || store.status === "executing" || store.status === "completed") && (
        <ActionPlanPanel />
      )}

      {store.status === "pending_approval" && (
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-6 text-center">
          <h3 className="text-lg font-semibold text-yellow-800">Pending Approval</h3>
          <p className="text-yellow-600 mt-2">
            This decision requires human approval before execution can begin.
          </p>
        </div>
      )}
    </div>
  );
}
