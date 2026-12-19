import { memo, useLayoutEffect, useRef, useState } from "react";
import { Check, ChevronDown, Copy, ExternalLink } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { AgentStep } from "../types/report";
import { Bookshelf, Fox } from "./BookArt";
import { Chapters, wrapReport } from "./Chapters";
import { MermaidBlock } from "./MermaidBlock";

const ReportBody = memo(function ReportBody({ markdown }: { markdown: string }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      rehypePlugins={[wrapReport]}
      components={{
        section: Chapters,
        table: ({ children }) => <div className="table-scroll"><table>{children}</table></div>,
        a: ({ href, children }) => <a href={href} target="_blank" rel="noreferrer">{children}</a>,
        pre: ({ node, children }) => {
          const code = node?.children[0];
          if (code?.type === "element" && code.tagName === "code"
              && String(code.properties.className).includes("language-mermaid")
              && code.children[0]?.type === "text") {
            return <MermaidBlock chart={code.children[0].value.trim()} />;
          }
          return <pre>{children}</pre>;
        },
      }}
    >
      {markdown}
    </ReactMarkdown>
  );
});

interface ReportViewProps {
  reportId: string | null;
  steps: AgentStep[];
  tokenCount?: string;
  onToggleSteps: () => void;
  repoName: string | null;
  repoUrl: string | null;
  markdown: string;
  isRunning: boolean;
  errorMessage: string | null;
}

export function ReportView({
  reportId, steps, tokenCount, onToggleSteps, repoName, repoUrl, markdown, isRunning, errorMessage,
}: ReportViewProps) {
  const reader = useRef<HTMLElement>(null);
  const [copied, setCopied] = useState(false);
  const [manualCopy, setManualCopy] = useState(false);
  const name = repoName?.split("/").at(-1) || "RepoLens";
  const scan = steps.find((step) => step.type === "scan");
  const files = scan?.title.match(/(\d+)\s*个核心/)?.[1];

  useLayoutEffect(() => {
    reader.current?.scrollTo({ top: 0 });
    setCopied(false);
    setManualCopy(false);
  }, [reportId, markdown]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(markdown);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setManualCopy(true);
    }
  }

  return (
    <section ref={reader} className="reader" aria-label="仓库阅读报告">
      {markdown && (
        <div className="report-meta">
          <button type="button" onClick={onToggleSteps}>
            <span className="dot" />已完成 · {steps.length} 步
            {tokenCount && <span className="usage"> · {Number(tokenCount).toLocaleString("en-US")} tokens</span>}
            <span>· 检索过程</span><ChevronDown size={14} />
          </button>
          <button type="button" onClick={copy} aria-label="复制 Markdown">
            {copied ? <Check size={15} /> : <Copy size={15} />}
            {copied ? "已复制" : "复制"}<span>Markdown</span>
          </button>
        </div>
      )}
      {manualCopy && (
        <div className="manual-copy">
          <button onClick={() => setManualCopy(false)}>关闭</button>
          <textarea aria-label="手动复制 Markdown" autoFocus onFocus={(e) => e.target.select()} readOnly value={markdown} />
        </div>
      )}
      <div className="mast">
        <Bookshelf />
        <div className="mast-title">
          <span>开源阅读手记</span>
          <h1>{name}</h1>
          {repoName && repoUrl ? (
            <a href={repoUrl.replace(/\.git$/, "")} target="_blank" rel="noreferrer">
              {repoName}<ExternalLink size={12} />{files && ` · ${files} 个核心文件`}
            </a>
          ) : <small>从一个公开仓库开始</small>}
        </div>
        <Fox busy={isRunning} finished={Boolean(markdown) && !isRunning} />
      </div>
      {errorMessage && <p role="alert" className="error-note">{errorMessage}</p>}
      {markdown ? <ReportBody key={reportId} markdown={markdown} /> : (
        <div className="waiting" role="status">
          {isRunning ? <>
            <h2>{steps.at(-1)?.title ?? "正在准备拆解"}</h2>
            <div className="reading-progress" />
            <p>已记录 {steps.length} 步 · 完成后将在这里展示报告</p>
          </> : !errorMessage && <>
            <h2>今天想读懂哪个项目？</h2>
            <p>在顶部粘贴公开 GitHub 仓库地址，点击「开始拆解」。</p>
            <p>首次使用，请先在「API 设置」中填写模型信息。</p>
          </>}
        </div>
      )}
    </section>
  );
}
