"use client";

import type { SessionStatus } from "@/types/decision";

const STATUS_LABELS: Record<string, string> = {
  intake: "Goal Intake",
  questioning: "Gathering Information",
  validating: "Validating Answers",
  analyzing: "Generating Options",
  scoring: "Scoring Options",
  recommending: "Reviewing Recommendation",
  pending_approval: "Pending Approval",
  approved: "Approved",
  executing: "Executing Plan",
  completed: "Completed",
};

export function ProgressBar({ percent, status }: { percent: number; status: SessionStatus }) {
  return (
    <div className="bg-white rounded-lg shadow-sm p-4">
      <div className="flex justify-between text-sm mb-2">
        <span className="font-medium">{STATUS_LABELS[status] || status}</span>
        <span className="text-gray-500">{percent}%</span>
      </div>
      <div className="w-full bg-gray-200 rounded-full h-2">
        <div
          className="bg-blue-600 h-2 rounded-full transition-all duration-500"
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  );
}
