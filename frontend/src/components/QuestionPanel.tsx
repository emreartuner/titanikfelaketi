"use client";

import { useState } from "react";
import { useDecisionStore } from "@/lib/store";
import { questionApi, decisionApi } from "@/lib/api";
import type { Question } from "@/types/decision";

export function QuestionPanel() {
  const store = useDecisionStore();
  const [submitting, setSubmitting] = useState(false);

  const handleAnswer = (questionId: string, value: unknown) => {
    store.setAnswer(questionId, value);
  };

  const submitAnswers = async () => {
    if (!store.sessionId) return;
    setSubmitting(true);
    try {
      const answers = Object.entries(store.answers).map(([qId, ans]) => ({
        question_id: qId,
        value: typeof ans.value === "object" ? ans.value as Record<string, unknown> : { value: ans.value },
        raw_text: ans.raw_text,
      }));

      const { data } = await questionApi.submitAnswers(store.sessionId, { answers });

      if (data.follow_up_questions.length > 0) {
        store.setQuestions(data.follow_up_questions);
      } else {
        // Ready for options
        store.setSession(store.sessionId, data.session_status);
        store.setProgress(55);
      }
    } catch (err) {
      console.error("Failed to submit answers:", err);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-sm p-6">
      <h3 className="text-lg font-semibold mb-4">
        Answer these questions ({store.questions.length})
      </h3>
      <div className="space-y-6">
        {store.questions.map((q) => (
          <QuestionField key={q.id} question={q} onAnswer={handleAnswer} />
        ))}
      </div>
      <div className="mt-6">
        <button
          onClick={submitAnswers}
          disabled={submitting}
          className="bg-blue-600 text-white rounded-lg px-6 py-2 font-medium hover:bg-blue-700 disabled:opacity-50"
        >
          {submitting ? "Submitting..." : "Submit Answers"}
        </button>
      </div>
    </div>
  );
}

function QuestionField({
  question,
  onAnswer,
}: {
  question: Question;
  onAnswer: (id: string, value: unknown) => void;
}) {
  const { answers } = useDecisionStore();
  const current = answers[question.id]?.value;

  return (
    <div className="border-b pb-4">
      <label className="block text-sm font-medium mb-2">
        {question.question_text}
        {question.is_required && <span className="text-red-500 ml-1">*</span>}
      </label>
      <span className="text-xs text-gray-400 mb-2 block">{question.category}</span>

      {question.question_type === "single_choice" && (
        <div className="space-y-2">
          {question.options.map((opt) => (
            <label key={opt.value} className="flex items-center gap-2 cursor-pointer">
              <input
                type="radio"
                name={question.id}
                checked={current === opt.value}
                onChange={() => onAnswer(question.id, opt.value)}
              />
              <span>{opt.label}</span>
              {opt.description && (
                <span className="text-xs text-gray-400">- {opt.description}</span>
              )}
            </label>
          ))}
        </div>
      )}

      {question.question_type === "multi_choice" && (
        <div className="space-y-2">
          {question.options.map((opt) => (
            <label key={opt.value} className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                onChange={(e) => {
                  const arr = Array.isArray(current) ? [...(current as string[])] : [];
                  if (e.target.checked) arr.push(opt.value);
                  else {
                    const idx = arr.indexOf(opt.value);
                    if (idx > -1) arr.splice(idx, 1);
                  }
                  onAnswer(question.id, arr);
                }}
              />
              <span>{opt.label}</span>
            </label>
          ))}
        </div>
      )}

      {question.question_type === "text" && (
        <textarea
          className="w-full border rounded-lg px-3 py-2"
          rows={3}
          value={(current as string) || ""}
          onChange={(e) => onAnswer(question.id, e.target.value)}
        />
      )}

      {question.question_type === "number" && (
        <input
          type="number"
          className="border rounded-lg px-3 py-2"
          value={(current as number) ?? ""}
          onChange={(e) => onAnswer(question.id, Number(e.target.value))}
        />
      )}

      {question.question_type === "boolean" && (
        <div className="flex gap-4">
          <label className="flex items-center gap-2">
            <input type="radio" name={question.id} onChange={() => onAnswer(question.id, true)} />
            Yes
          </label>
          <label className="flex items-center gap-2">
            <input type="radio" name={question.id} onChange={() => onAnswer(question.id, false)} />
            No
          </label>
        </div>
      )}
    </div>
  );
}
