import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BrainCircuit, Info } from "lucide-react";
import api from "../api/client";
import { AlertBanner, LoadingState } from "../components/LoadingState";
import { HealthBandBadge } from "../components/StatusBadge";

export default function PredictionsPage() {
  const [predictions, setPredictions] = useState([]);
  const [modelInfo, setModelInfo] = useState(null);
  const [selectedPred, setSelectedPred] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const [pRes, mRes] = await Promise.all([
          api.get("/api/predictions", { params: { latest_only: true } }),
          api.get("/api/predictions/model-info"),
        ]);
        setPredictions(pRes.data);
        setModelInfo(mRes.data);
        if (pRes.data.length > 0) setSelectedPred(pRes.data[0]);
      } catch (err) {
        setError(err.response?.data?.detail || "Failed to load ML predictions.");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  if (loading) return <LoadingState message="Loading ML failure predictions and SHAP explanations..." />;

  const evalRep = modelInfo?.evaluation_report || {};
  const cls = evalRep.classifier_metrics || {};
  const rul = evalRep.rul_regressor_metrics || {};
  const cm = cls.confusion_matrix?.matrix || [[0, 0], [0, 0]];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">AI Failure Predictions & Explainability</h1>
        <p className="text-sm text-slate-500">
          24-hour Random Forest risk estimates, RUL intervals, and individual SHAP feature contributions.
        </p>
      </div>

      <AlertBanner type="error" message={error} onDismiss={() => setError("")} />

      <div className="bg-blue-50 border border-blue-200 rounded-lg p-3.5 text-xs text-blue-900 flex items-start gap-2.5">
        <Info className="w-4 h-4 mt-0.5 shrink-0 text-blue-700" />
        <span>
          {evalRep.probability_disclaimer || "Failure probabilities are statistical model estimates trained on synthetic telemetry, not guaranteed real-world probabilities."}
        </span>
      </div>

      {/* Fleet Predictions + Individual SHAP Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card overflow-hidden lg:col-span-2">
          <div className="px-5 py-3.5 border-b border-slate-200">
            <h2 className="text-sm font-semibold text-slate-900">Latest Asset Assessments</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-2.5">Asset</th>
                  <th className="px-4 py-2.5">Health</th>
                  <th className="px-4 py-2.5">Status / Result</th>
                  <th className="px-4 py-2.5">Est. Risk</th>
                  <th className="px-4 py-2.5">Est. RUL</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {predictions.map((p) => (
                  <tr
                    key={p.id}
                    onClick={() => setSelectedPred(p)}
                    className={`cursor-pointer hover:bg-slate-50 ${selectedPred?.id === p.id ? "bg-slate-100/80" : ""}`}
                  >
                    <td className="px-4 py-3 font-semibold text-slate-900">
                      <Link to={`/assets/${p.asset_id}`} className="hover:underline" onClick={(e) => e.stopPropagation()}>
                        {p.asset_id}
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1.5">
                        <span className="tabular-nums font-medium">{p.health_score ?? "—"}</span>
                        <HealthBandBadge band={p.health_band} />
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`font-medium ${p.status !== "ok" ? "text-amber-700" : p.prediction_result === "High Risk" ? "text-red-700" : "text-slate-800"}`}>
                        {p.prediction_result}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-semibold tabular-nums">
                      {p.failure_probability !== null ? `${(p.failure_probability * 100).toFixed(1)}%` : "N/A"}
                    </td>
                    <td className="px-4 py-3 tabular-nums">
                      {p.rul_hours !== null ? `${p.rul_hours} hrs` : "Unavailable"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card p-5 space-y-3">
          <div className="flex items-center gap-2">
            <BrainCircuit className="w-4 h-4 text-slate-700" />
            <h2 className="text-sm font-semibold text-slate-900">
              {selectedPred ? `SHAP Explanation: ${selectedPred.asset_id}` : "Select a Prediction"}
            </h2>
          </div>

          {selectedPred ? (
            selectedPred.status !== "ok" ? (
              <div className="p-3 bg-amber-50 border border-amber-200 rounded text-xs text-amber-800">
                <p className="font-semibold">{selectedPred.prediction_result}</p>
                <p className="mt-1">{selectedPred.status_message}</p>
              </div>
            ) : (
              <div className="space-y-2.5 text-xs">
                <p className="text-slate-500">
                  Method: {selectedPred.explanation?.explanation_method}
                </p>
                <div className="p-2.5 bg-slate-50 border border-slate-200 rounded">
                  <div className="font-semibold text-slate-800">
                    RUL: {selectedPred.rul_hours} hrs ({selectedPred.rul_lower_hours}–{selectedPred.rul_upper_hours} hrs)
                  </div>
                  <div className="text-[11px] text-slate-500 mt-0.5">{selectedPred.rul_uncertainty_note}</div>
                </div>
                {(selectedPred.explanation?.top_contributors || []).slice(0, 5).map((c) => (
                  <div key={c.feature} className="p-2 border border-slate-100 rounded bg-white">
                    <div className="flex justify-between font-medium">
                      <span>{c.display_name}</span>
                      <span className={c.direction === "increases_risk" ? "text-red-600" : "text-emerald-600"}>
                        {c.contribution >= 0 ? `+${c.contribution}` : c.contribution}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-500 flex justify-between mt-0.5">
                      <span>Curr: {c.current_value}</span>
                      <span>Norm: {c.normal_range}</span>
                    </div>
                  </div>
                ))}
              </div>
            )
          ) : null}
        </div>
      </div>

      {/* Model Card & Evaluation Metrics */}
      <div className="card p-5 space-y-4">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">
            Model Evaluation Report ({evalRep.model_version})
          </h2>
          <p className="text-xs text-slate-500">
            Split: {evalRep.split_strategy} · Train samples: {cls.train_samples} ({cls.train_assets} assets) · Test samples: {cls.test_samples} ({cls.test_assets} unseen assets)
          </p>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-center">
          <div className="p-3 bg-slate-50 rounded border border-slate-200">
            <div className="text-[11px] text-slate-500 uppercase">Accuracy</div>
            <div className="text-lg font-semibold text-slate-900">{((cls.accuracy || 0) * 100).toFixed(1)}%</div>
          </div>
          <div className="p-3 bg-slate-50 rounded border border-slate-200">
            <div className="text-[11px] text-slate-500 uppercase">Precision</div>
            <div className="text-lg font-semibold text-slate-900">{((cls.precision || 0) * 100).toFixed(1)}%</div>
          </div>
          <div className="p-3 bg-slate-50 rounded border border-slate-200">
            <div className="text-[11px] text-slate-500 uppercase">Recall</div>
            <div className="text-lg font-semibold text-slate-900">{((cls.recall || 0) * 100).toFixed(1)}%</div>
          </div>
          <div className="p-3 bg-slate-50 rounded border border-slate-200">
            <div className="text-[11px] text-slate-500 uppercase">F1-Score</div>
            <div className="text-lg font-semibold text-slate-900">{((cls.f1_score || 0) * 100).toFixed(1)}%</div>
          </div>
          <div className="p-3 bg-slate-50 rounded border border-slate-200">
            <div className="text-[11px] text-slate-500 uppercase">RUL MAE</div>
            <div className="text-lg font-semibold text-slate-900">{rul.mae_hours ?? "—"} hrs</div>
          </div>
          <div className="p-3 bg-slate-50 rounded border border-slate-200">
            <div className="text-[11px] text-slate-500 uppercase">RUL R²</div>
            <div className="text-lg font-semibold text-slate-900">{rul.r2_score ?? "—"}</div>
          </div>
        </div>

        <div className="text-xs text-slate-600">
          <span className="font-semibold">Confusion Matrix (Test Set): </span>
          TN={cm[0]?.[0]}, FP={cm[0]?.[1]}, FN={cm[1]?.[0]}, TP={cm[1]?.[1]}
        </div>
      </div>
    </div>
  );
}
