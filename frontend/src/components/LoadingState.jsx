import { AlertCircle, CheckCircle2, Inbox, Loader2 } from "lucide-react";

export function LoadingState({ message = "Loading data..." }) {
  return (
    <div className="card p-10 flex flex-col items-center justify-center text-slate-500 gap-2">
      <Loader2 className="w-6 h-6 animate-spin text-slate-700" />
      <p className="text-sm font-medium">{message}</p>
    </div>
  );
}

export function EmptyState({ title = "No records found", description }) {
  return (
    <div className="card p-10 flex flex-col items-center justify-center text-center text-slate-500 gap-2">
      <Inbox className="w-8 h-8 text-slate-400" />
      <p className="text-sm font-semibold text-slate-700">{title}</p>
      {description && <p className="text-xs text-slate-500 max-w-md">{description}</p>}
    </div>
  );
}

export function AlertBanner({ type = "error", message, onDismiss }) {
  if (!message) return null;
  const isError = type === "error";
  return (
    <div
      className={`flex items-start justify-between gap-3 px-4 py-3 rounded-md border text-sm ${
        isError
          ? "bg-red-50 border-red-200 text-red-800"
          : "bg-emerald-50 border-emerald-200 text-emerald-800"
      }`}
    >
      <div className="flex items-start gap-2">
        {isError ? (
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
        ) : (
          <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0" />
        )}
        <span>{message}</span>
      </div>
      {onDismiss && (
        <button onClick={onDismiss} className="text-xs font-medium underline shrink-0">
          Dismiss
        </button>
      )}
    </div>
  );
}
