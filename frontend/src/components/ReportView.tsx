import { useState } from "react";
import { Check, ChevronLeft, ChevronRight, Copy, ExternalLink, FileText, Loader2 } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { MermaidBlock } from "./MermaidBlock";

interface ReportViewProps {
  stepCount: number;
  tokenCount?: string;
  stepsExpanded: boolean;
  onToggleSteps: () => void;
  repoName: string | null;
  repoUrl: string | null;
  markdown: string;
  isRunning: boolean;
  errorMessage: string | null;
}

export function ReportView({
  stepCount,
  tokenCount,
  stepsExpanded,
  onToggleSteps,
  repoName,
  repoUrl,
  markdown,
  isRunning,
  errorMessage,
}: ReportViewProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    if (!markdown) {
      return;
    }
    try {
      await navigator.clipboard.writeText(markdown);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore clipboard permission errors
    }
  };

  return (
    <section className="col-span-8 flex min-h-0 min-w-0 flex-col bg-slate-50 only:col-span-full">
      <div className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-5 py-2.5">
        <div className="flex items-center gap-2 min-w-0">
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            单页研究报告
          </span>
          {repoName && (
            <>
              <span className="text-slate-300">/</span>
              {repoUrl ? (
                <a
                  href={repoUrl.replace(/\.git$/, "")}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 truncate text-xs font-medium text-slate-700 hover:text-slate-950"
                >
                  {repoName}
                  <ExternalLink className="h-3 w-3 shrink-0 text-slate-400" />
                </a>
              ) : (
                <span className="truncate text-xs font-medium text-slate-700">{repoName}</span>
              )}
            </>
          )}
        </div>

        {markdown && !isRunning && (
          <button
            type="button"
            aria-expanded={stepsExpanded}
            onClick={onToggleSteps}
            className="ml-auto inline-flex cursor-pointer items-center gap-2 rounded-md px-2 py-1 text-xs tabular-nums text-slate-500 hover:bg-slate-50"
          >
            <span>已完成 · {stepCount} 步{tokenCount && ` · 消耗 ${Number(tokenCount).toLocaleString("en-US")} tokens`}</span>
            <span className="inline-flex items-center gap-0.5 font-medium text-sky-700">
              {stepsExpanded ? "收起" : "展开"}检索过程
              {stepsExpanded ? <ChevronLeft size={14} /> : <ChevronRight size={14} />}
            </span>
          </button>
        )}
        <button
          type="button"
          onClick={() => {
            void handleCopy();
          }}
          disabled={!markdown}
          className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition ${
            markdown
              ? "border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
              : "border-slate-200 bg-white text-slate-400 cursor-not-allowed"
          }`}
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5 text-emerald-600" />
              <span className="text-emerald-700">已复制 Markdown</span>
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" />
              复制 Markdown
            </>
          )}
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-6 py-6">
        {errorMessage && (
          <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            <span className="font-medium">分析出错：</span>
            {errorMessage}
          </div>
        )}

        {markdown ? (
          <article className="mx-auto max-w-6xl rounded-xl border border-slate-200 bg-white px-8 py-7 shadow-2xs">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                h1: ({ children }) => (
                  <h1 className="mb-5 border-b border-slate-200 pb-3 text-2xl font-bold tracking-tight text-slate-900">
                    {children}
                  </h1>
                ),
                h2: ({ children }) => (
                  <h2 className="mt-8 mb-3 text-lg font-semibold text-slate-900">{children}</h2>
                ),
                h3: ({ children }) => (
                  <h3 className="mt-5 mb-2 text-base font-semibold text-slate-800">{children}</h3>
                ),
                p: ({ children }) => (
                  <p className="my-3 text-sm leading-7 text-slate-700">{children}</p>
                ),
                ul: ({ children }) => (
                  <ul className="my-3 list-disc space-y-1.5 pl-6 text-sm leading-7 text-slate-700">
                    {children}
                  </ul>
                ),
                ol: ({ children }) => (
                  <ol className="my-3 list-decimal space-y-1.5 pl-6 text-sm leading-7 text-slate-700">
                    {children}
                  </ol>
                ),
                blockquote: ({ children }) => (
                  <blockquote className="my-4 border-l-4 border-slate-300 bg-slate-50 py-2 pl-4 pr-3 text-sm text-slate-600">
                    {children}
                  </blockquote>
                ),
                table: ({ children }) => (
                  <div className="my-4 overflow-x-auto rounded-lg border border-slate-200">
                    <table className="w-full border-collapse text-left text-xs [&_tr>:first-child]:min-w-28 [&_tr>:first-child]:whitespace-nowrap">{children}</table>
                  </div>
                ),
                thead: ({ children }) => <thead className="bg-slate-50">{children}</thead>,
                th: ({ children }) => (
                  <th className="border-b border-slate-200 px-3 py-2 font-semibold text-slate-700">
                    {children}
                  </th>
                ),
                td: ({ children }) => (
                  <td className="border-b border-slate-100 px-3 py-2 text-slate-600">{children}</td>
                ),
                a: ({ href, children }) => (
                  <a
                    href={href}
                    target="_blank"
                    rel="noreferrer"
                    className="font-medium text-sky-700 underline decoration-sky-300 underline-offset-2 hover:text-sky-900"
                  >
                    {children}
                  </a>
                ),
                pre: ({ children }) => <>{children}</>,
                code: ({ className, children }) => {
                  const match = /language-([\w-]+)/.exec(className ?? "");
                  const lang = match?.[1]?.toLowerCase();
                  const text = String(children).replace(/\n$/, "");

                  if (lang === "mermaid") {
                    return <MermaidBlock chart={text} />;
                  }

                  const isBlock = Boolean(match) || text.includes("\n");
                  if (isBlock) {
                    return (
                      <pre className="my-4 overflow-x-auto rounded-lg border border-slate-200 bg-slate-900 p-4 text-xs leading-relaxed text-slate-100">
                        <code>{text}</code>
                      </pre>
                    );
                  }

                  return (
                    <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[12px] text-slate-800">
                      {children}
                    </code>
                  );
                },
              }}
            >
              {markdown}
            </ReactMarkdown>
          </article>
        ) : isRunning ? (
          <div className="flex h-full flex-col items-center justify-center text-center text-slate-500">
            <Loader2 className="mb-3 h-7 w-7 animate-spin text-slate-700" />
            <p className="text-sm font-medium text-slate-700">Agent 正在深度精读源码...</p>
            <p className="mt-1 max-w-md text-xs text-slate-500">
              可在左侧实时查看浅克隆、文件树过滤、关键词检索与精读轨迹，完成后此处自动渲染报告与 Mermaid 架构图。
            </p>
          </div>
        ) : (
          <div className="flex h-full flex-col items-center justify-center text-center text-slate-400">
            <FileText className="mb-2 h-8 w-8 stroke-[1.5]" />
            <p className="text-sm font-medium text-slate-600">输入公开 GitHub URL 开始拆解</p>
            <p className="mt-1 max-w-md text-xs leading-relaxed">
              或点击右上角“历史”查看已保存在本地 SQLite 的研究报告。
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
