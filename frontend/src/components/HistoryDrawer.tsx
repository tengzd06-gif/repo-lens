import { CheckCircle2, Clock, Loader2, Trash2, X, XCircle } from "lucide-react";
import type { ReportSummary } from "../types/report";

interface HistoryDrawerProps {
  open: boolean;
  reports: ReportSummary[];
  activeReportId: string | null;
  loading: boolean;
  onClose: () => void;
  onSelect: (reportId: string) => void;
  onDelete: (reportId: string) => void;
}

function StatusBadge({ status }: { status: string }) {
  if (status === "done") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 border border-emerald-200">
        <CheckCircle2 className="h-3 w-3" />
        已完成
      </span>
    );
  }
  if (status === "failed") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700 border border-rose-200">
        <XCircle className="h-3 w-3" />
        失败
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700 border border-amber-200">
      <Loader2 className="h-3 w-3 animate-spin" />
      运行中
    </span>
  );
}

function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return iso;
  }
  return date.toLocaleString("zh-CN", { hour12: false });
}

export function HistoryDrawer({
  open,
  reports,
  activeReportId,
  loading,
  onClose,
  onSelect,
  onDelete,
}: HistoryDrawerProps) {
  if (!open) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/30"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="drawer flex h-full w-full max-w-md flex-col bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">此浏览器的历史报告</h2>
            <p className="text-xs text-slate-500">报告保存在服务器，清除 Cookie 后将无法找回。</p>
          </div>
          <button
            type="button"
            aria-label="关闭历史"
            onClick={onClose}
            className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto p-4">
          {loading ? (
            <div className="flex h-32 items-center justify-center text-xs text-slate-400">
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              加载历史记录中...
            </div>
          ) : reports.length === 0 ? (
            <div className="flex h-32 items-center justify-center text-xs text-slate-400">
              暂无历史报告
            </div>
          ) : (
            <ul className="space-y-2.5">
              {reports.map((item) => {
                const isActive = item.id === activeReportId;
                return (
                  <li
                    key={item.id}
                    className={`rounded-lg border p-3 transition ${
                      isActive
                        ? "border-slate-900 bg-slate-50"
                        : "border-slate-200 bg-white hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => onSelect(item.id)}
                        className="flex-1 text-left min-w-0"
                      >
                        <div className="flex items-center gap-2">
                          <span className="truncate text-sm font-semibold text-slate-900">
                            {item.repo_name}
                          </span>
                          <StatusBadge status={item.status} />
                        </div>
                        <div className="mt-1.5 flex items-center gap-3 text-[11px] text-slate-500">
                          <span className="inline-flex items-center gap-1">
                            <Clock className="h-3 w-3" />
                            {formatDate(item.created_at)}
                          </span>
                          <span>{item.step_count} 步</span>
                        </div>
                      </button>

                      <button
                        type="button"
                        title="删除报告"
                        onClick={() => onDelete(item.id)}
                        className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
