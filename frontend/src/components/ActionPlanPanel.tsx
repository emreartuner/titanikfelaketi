"use client";

import { useDecisionStore } from "@/lib/store";
import { taskApi } from "@/lib/api";

export function ActionPlanPanel() {
  const { actionPlan } = useDecisionStore();

  if (!actionPlan) {
    return <div className="text-gray-500">No action plan generated yet.</div>;
  }

  const handleStatusChange = async (taskId: string, newStatus: string) => {
    try {
      await taskApi.updateStatus(taskId, newStatus);
    } catch (err) {
      console.error("Failed to update task:", err);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow-sm p-6">
        <h3 className="text-xl font-bold mb-2">{actionPlan.title}</h3>
        <p className="text-gray-600 mb-4">{actionPlan.summary}</p>
        <div className="flex gap-6 text-sm text-gray-500">
          {actionPlan.total_estimated_days && (
            <span>Timeline: ~{actionPlan.total_estimated_days} days</span>
          )}
          <span>Status: {actionPlan.status}</span>
          <span>Workstreams: {actionPlan.workstreams.length}</span>
        </div>
      </div>

      {actionPlan.workstreams.map((ws) => (
        <div key={ws.name} className="bg-white rounded-lg shadow-sm p-6">
          <h4 className="font-semibold text-lg mb-1 capitalize">{ws.name}</h4>
          <p className="text-sm text-gray-500 mb-4">{ws.description}</p>
          <div className="space-y-3">
            {ws.tasks.map((task) => (
              <div
                key={task.id}
                className="flex items-start justify-between border rounded-lg p-3"
              >
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <span className={`text-xs px-2 py-0.5 rounded-full ${
                      task.priority === "critical" ? "bg-red-100 text-red-700" :
                      task.priority === "high" ? "bg-orange-100 text-orange-700" :
                      task.priority === "medium" ? "bg-yellow-100 text-yellow-700" :
                      "bg-gray-100 text-gray-600"
                    }`}>
                      {task.priority}
                    </span>
                    <span className="text-xs text-gray-400">{task.task_type}</span>
                  </div>
                  <p className="font-medium text-sm mt-1">{task.title}</p>
                  <p className="text-xs text-gray-500 mt-0.5">{task.description}</p>
                  {task.estimated_hours && (
                    <span className="text-xs text-gray-400 mt-1 block">
                      Est: {task.estimated_hours}h
                    </span>
                  )}
                </div>
                <select
                  className="text-xs border rounded px-2 py-1 ml-4"
                  defaultValue={task.status}
                  onChange={(e) => handleStatusChange(task.id, e.target.value)}
                >
                  <option value="pending">Pending</option>
                  <option value="in_progress">In Progress</option>
                  <option value="review">Review</option>
                  <option value="completed">Completed</option>
                  <option value="blocked">Blocked</option>
                </select>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
