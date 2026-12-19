import { useEffect, useRef } from "react";
import {
  AlertCircle,
  Brain,
  CheckCircle2,
  FileCode2,
  FolderSearch,
  GitFork,
  Loader2,
  SearchCode,
  X,
} from "lucide-react";
import type { AgentStep } from "../types/report";

interface StepsTimelineProps {
  steps: AgentStep[];
  isRunning: boolean;
  onClose?: () => void;
}

function StepIcon({ type }: { type: string }) {
  switch (type) {
    case "clone":
      return <GitFork className="h-3.5 w-3.5 text-sky-600" />;
    case "scan":
      return <FolderSearch className="h-3.5 w-3.5 text-indigo-600" />;
    case "think":
      return <Brain className="h-3.5 w-3.5 text-violet-600" />;
    case "tool_call":
      return <SearchCode className="h-3.5 w-3.5 text-amber-600" />;
    case "report":
      return <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />;
    case "error":
      return <AlertCircle className="h-3.5 w-3.5 text-rose-600" />;
    default:
      return <FileCode2 className="h-3.5 w-3.5 text-slate-500" />;
  }
}

function formatTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return date.toLocaleTimeString("zh-CN", {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function StepsTimeline({ steps, isRunning, onClose }: StepsTimelineProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (isRunning) {
      bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [steps.length, isRunning]);

  return (
    <section className={`timeline flex min-h-0 flex-col border-r border-slate-200 ${onClose ? "drawer" : ""}`}>
      <div className="flex shrink-0 items-center justify-between border-b border-slate-100 px-4 py-2.5">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          检索过程
        </span>
        <span className="inline-flex items-center gap-1.5 text-xs text-slate-400">
          {isRunning && <Loader2 className="h-3 w-3 animate-spin text-slate-600" />}
          {steps.length > 0 ? `共 ${steps.length} 步` : "等待启动"}
          {onClose && <button type="button" aria-label="关闭检索过程" onClick={onClose} className="p-2"><X size={16} /></button>}
        </span>
      </div>

      {steps.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center p-6 text-center text-slate-400">
          <FileCode2 className="mb-2 h-8 w-8 stroke-[1.5]" />
          <p className="text-sm font-medium text-slate-600">暂无运行中的拆解任务</p>
          <p className="mt-1 max-w-xs text-xs leading-relaxed">
            开始分析后，这里会实时流式展示浅克隆、文件树过滤、Agent 推理思路与源码精读轨迹。
          </p>
        </div>
      ) : (
        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-3">
          <ol className="space-y-2.5">
            {steps.map((step, index) => (
              <li
                key={`${step.timestamp}-${index}`}
                className={`rounded-lg border px-3 py-2.5 text-xs ${
                  step.type === "error"
                    ? "border-rose-200 bg-rose-50/70"
                    : step.type === "report"
                      ? "border-emerald-200 bg-emerald-50/60"
                      : "border-slate-200/80 bg-slate-50/70"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-start gap-2 min-w-0">
                    <span className="mt-0.5 shrink-0">
                      <StepIcon type={step.type} />
                    </span>
                    <span className="font-medium text-slate-800 break-words">{step.title}</span>
                  </div>
                  <span className="shrink-0 font-mono text-[10px] text-slate-400">
                    {formatTime(step.timestamp)}
                  </span>
                </div>
                {step.detail && (
                  <p className="mt-1.5 whitespace-pre-wrap break-words pl-5 leading-relaxed text-slate-600">
                    {step.detail}
                  </p>
                )}
              </li>
            ))}
          </ol>
          <div ref={bottomRef} />
        </div>
      )}
    </section>
  );
}
