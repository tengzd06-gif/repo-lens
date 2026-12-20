import { useEffect, useId, useState } from "react";
import mermaid from "mermaid";

let mermaidInitialized = false;

function ensureMermaidInit() {
  if (mermaidInitialized) {
    return;
  }
  mermaid.initialize({
    startOnLoad: false,
    theme: "neutral",
    securityLevel: "strict",
    fontFamily: "ui-sans-serif, system-ui, -apple-system, sans-serif",
  });
  mermaidInitialized = true;
}

interface MermaidBlockProps {
  chart: string;
}

export function MermaidBlock({ chart }: MermaidBlockProps) {
  const reactId = useId().replace(/:/g, "");
  const [svg, setSvg] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    ensureMermaidInit();

    const renderId = `repolens-mermaid-${reactId}-${Date.now()}`;
    mermaid
      .render(renderId, chart.trim())
      .then((result) => {
        if (!cancelled) {
          setSvg(result.svg);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setSvg("");
          setError(err instanceof Error ? err.message : "Mermaid 图表渲染失败");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [chart, reactId]);

  if (error) {
    return (
      <div className="my-4 rounded-lg border border-amber-200 bg-amber-50 p-4">
        <p className="mb-2 text-xs font-medium text-amber-800">
          Mermaid 图表语法解析失败（已降级展示源码）：{error}
        </p>
        <pre className="overflow-x-auto rounded bg-white p-3 text-xs text-slate-700 border border-amber-100">
          <code>{chart}</code>
        </pre>
      </div>
    );
  }

  if (!svg) {
    return (
      <div className="my-4 flex h-28 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-xs text-slate-400">
        正在渲染 Mermaid 架构图...
      </div>
    );
  }

  return (
    <div className="my-4 overflow-x-auto rounded-lg border border-slate-200 bg-white p-4 shadow-2xs">
      <div
        className="flex justify-center [&>svg]:max-w-full [&>svg]:h-auto"
        dangerouslySetInnerHTML={{ __html: svg }}
      />
    </div>
  );
}
