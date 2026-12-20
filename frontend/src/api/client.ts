import type {
  AnalyzeErrorPayload,
  AnalyzeInitPayload,
  AnalyzeReportPayload,
  AnalyzeStepPayload,
  HealthResponse,
  ReportDetail,
  ReportSummary,
} from "../types/report";
import type { LlmSettings } from "../types/settings";

let startup: Promise<HealthResponse> | undefined;

export function initializeVisitor(): Promise<HealthResponse> {
  if (!startup) {
    // Serialize first visits across tabs so they keep the same HttpOnly cookie.
    startup = navigator.locks
      ? navigator.locks.request("repolens-visitor", fetchHealth).then(data => data)
      : fetchHealth();
  }
  return startup;
}

const claimCode = new URLSearchParams(location.hash.slice(1)).get("claim");
if (claimCode) history.replaceState(null, "", location.pathname + location.search);

async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch("/api/health");
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  if (claimCode && window.confirm("将升级前的旧报告绑定到当前浏览器？请只在自己的常用浏览器中确认。")) {
    const result = await fetch("/api/history/claim", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code: claimCode }),
    });
    if (!result.ok) throw new Error((await result.json()).detail || "旧报告绑定失败");
  }
  return (await res.json()) as HealthResponse;
}

export async function fetchReports(limit = 50): Promise<ReportSummary[]> {
  const res = await fetch(`/api/reports?limit=${limit}`);
  if (!res.ok) {
    throw new Error(`获取历史报告失败（HTTP ${res.status}）`);
  }
  return (await res.json()) as ReportSummary[];
}

export async function fetchReportDetail(reportId: string): Promise<ReportDetail> {
  const res = await fetch(`/api/reports/${encodeURIComponent(reportId)}`);
  if (!res.ok) {
    throw new Error(`加载报告失败（HTTP ${res.status}）`);
  }
  return (await res.json()) as ReportDetail;
}

export async function deleteReportById(reportId: string): Promise<void> {
  const res = await fetch(`/api/reports/${encodeURIComponent(reportId)}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    throw new Error(`删除报告失败（HTTP ${res.status}）`);
  }
}

export interface AnalyzeStreamCallbacks {
  onInit?: (payload: AnalyzeInitPayload) => void;
  onStep?: (payload: AnalyzeStepPayload) => void;
  onReport?: (payload: AnalyzeReportPayload) => void;
  onError?: (payload: AnalyzeErrorPayload) => void;
}

function parseSseBlock(block: string): { event: string; data: string } | null {
  const lines = block.split(/\r?\n/);
  let event = "message";
  const dataLines: string[] = [];

  for (const line of lines) {
    if (!line || line.startsWith(":")) {
      continue;
    }
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }

  if (dataLines.length === 0) {
    return null;
  }
  return { event, data: dataLines.join("\n") };
}

export async function streamAnalyzeRepository(
  repoUrl: string,
  settings: LlmSettings,
  callbacks: AnalyzeStreamCallbacks,
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch("/api/analyze/stream", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      repo_url: repoUrl,
      base_url: settings.baseUrl,
      api_key: settings.apiKey,
      model: settings.model,
    }),
    signal,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errJson = (await res.json()) as { detail?: string };
      if (errJson.detail) {
        detail = errJson.detail;
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }

  if (!res.body) {
    throw new Error("浏览器未收到流式响应体。");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const dispatchBlock = (rawBlock: string) => {
    const parsed = parseSseBlock(rawBlock);
    if (!parsed) {
      return;
    }
    let json: unknown;
    try {
      json = JSON.parse(parsed.data);
    } catch {
      return;
    }

    switch (parsed.event) {
      case "init":
        callbacks.onInit?.(json as AnalyzeInitPayload);
        break;
      case "step":
        callbacks.onStep?.(json as AnalyzeStepPayload);
        break;
      case "report":
        callbacks.onReport?.(json as AnalyzeReportPayload);
        break;
      case "error":
        callbacks.onError?.(json as AnalyzeErrorPayload);
        break;
      default:
        break;
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split(/\r?\n\r?\n/);
    buffer = parts.pop() ?? "";
    for (const part of parts) {
      if (part.trim()) {
        dispatchBlock(part);
      }
    }
  }

  if (buffer.trim()) {
    dispatchBlock(buffer);
  }
}
