"use client";

import { useEffect, useState } from "react";
import { useDecisionStore } from "@/lib/store";
import { decisionApi } from "@/lib/api";
import type { DecisionOption } from "@/types/decision";

export function OptionsPanel() {
  const store = useDecisionStore();
  const [loading, setLoading] = useState(false);
  const [selecting, setSelecting] = useState(false);

  useEffect(() => {
    if (store.options.length === 0 && store.sessionId) {
      loadOptions();
    }
  }, [store.sessionId]);

  const loadOptions = async () => {
    if (!store.sessionId) return;
    setLoading(true);
    try {
      const { data } = await decisionApi.getOptions(store.sessionId);
      store.setOptions(data.options, data.recommendation);
      store.setProgress(75);
    } catch (err) {
      console.error("Failed to load options:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleSelect = async (optionId: string) => {
    if (!store.sessionId) return;
    setSelecting(true);
    try {
      const { data } = await decisionApi.selectOption(store.sessionId, {
        option_id: optionId,
        override_recommendation: store.recommendation?.recommended_option_id !== optionId,
      });
      store.selectOption(optionId);
      store.setActionPlan(data.action_plan);
      store.setSession(store.sessionId, data.requires_approval ? "pending_approval" : "executing");
      store.setProgress(data.requires_approval ? 80 : 90);
    } catch (err) {
      console.error("Failed to select option:", err);
    } finally {
      setSelecting(false);
    }
  };

  if (loading) {
    return (
      <div className="bg-white rounded-lg shadow-sm p-8 text-center">
        <div className="animate-pulse text-gray-500">AI is generating and scoring decision options...</div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <h3 className="text-lg font-semibold">Decision Options</h3>
      {store.recommendation && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
          <p className="text-sm text-blue-800">
            <strong>AI Recommendation:</strong> {store.recommendation.reasoning}
            <span className="ml-2 text-blue-600">
              (Confidence: {(store.recommendation.confidence * 100).toFixed(0)}%)
            </span>
          </p>
        </div>
      )}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {store.options.map((opt) => (
          <OptionCard
            key={opt.id}
            option={opt}
            isRecommended={opt.is_recommended}
            onSelect={handleSelect}
            selecting={selecting}
          />
        ))}
      </div>
    </div>
  );
}

function OptionCard({
  option,
  isRecommended,
  onSelect,
  selecting,
}: {
  option: DecisionOption;
  isRecommended: boolean;
  onSelect: (id: string) => void;
  selecting: boolean;
}) {
  return (
    <div className={`bg-white rounded-lg shadow-sm p-5 border-2 ${isRecommended ? "border-blue-500" : "border-transparent"}`}>
      {isRecommended && (
        <span className="text-xs bg-blue-600 text-white px-2 py-0.5 rounded-full mb-2 inline-block">
          Recommended
        </span>
      )}
      <h4 className="font-semibold text-base mb-2">{option.title}</h4>
      <p className="text-sm text-gray-600 mb-3 line-clamp-3">{option.description}</p>

      <div className="text-xs text-gray-500 mb-3 space-y-1">
        <div>Confidence: {(option.ai_confidence * 100).toFixed(0)}%</div>
        {option.total_weighted_score != null && (
          <div>Score: {option.total_weighted_score.toFixed(1)}</div>
        )}
      </div>

      <div className="grid grid-cols-2 gap-2 text-xs mb-3">
        <div>
          <strong className="text-green-700">Pros</strong>
          <ul className="list-disc list-inside text-gray-600">
            {option.pros.slice(0, 3).map((p, i) => <li key={i}>{p}</li>)}
          </ul>
        </div>
        <div>
          <strong className="text-red-700">Cons</strong>
          <ul className="list-disc list-inside text-gray-600">
            {option.cons.slice(0, 3).map((c, i) => <li key={i}>{c}</li>)}
          </ul>
        </div>
      </div>

      <button
        onClick={() => onSelect(option.id)}
        disabled={selecting}
        className="w-full bg-gray-900 text-white rounded px-3 py-2 text-sm hover:bg-gray-800 disabled:opacity-50"
      >
        Select This Option
      </button>
    </div>
  );
}
