import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  GitBranch,
  History,
  Settings,
  Sparkles,
  Square,
  X,
} from "lucide-react";
import {
  deleteReportById,
  fetchHealth,
  fetchReportDetail,
  fetchReports,
  streamAnalyzeRepository,
} from "./api/client";
import { HistoryDrawer } from "./components/HistoryDrawer";
import { ReportView } from "./components/ReportView";
import { StepsTimeline } from "./components/StepsTimeline";
import type { AgentStep, HealthResponse, ReportSummary } from "./types/report";
import {
  DEFAULT_LLM_SETTINGS,
  loadLlmSettings,
  saveLlmSettings,
  type LlmSettings,
} from "./types/settings";

export default function App() {
  const [repoUrl, setRepoUrl] = useState("");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [settings, setSettings] = useState<LlmSettings>(() => loadLlmSettings());
  const [savedNotice, setSavedNotice] = useState(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  const [activeReportId, setActiveReportId] = useState<string | null>(null);
  const [activeRepoName, setActiveRepoName] = useState<string | null>(null);
  const [activeRepoUrl, setActiveRepoUrl] = useState<string | null>(null);
  const [steps, setSteps] = useState<AgentStep[]>([]);
  const [markdown, setMarkdown] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  const loadReportIntoView = useCallback(async (reportId: string) => {
    try {
      const detail = await fetchReportDetail(reportId);
      setActiveReportId(detail.id);
      setActiveRepoName(detail.repo_name);
      setActiveRepoUrl(detail.repo_url);
      setRepoUrl(detail.repo_url.replace(/\.git$/, ""));
      setSteps(detail.steps);
      setMarkdown(detail.markdown_content);
      setErrorMessage(
        detail.status === "failed" && !detail.markdown_content
          ? "该次历史任务未能完成，可在左侧查看失败步骤。"
          : null
      );
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : "加载历史报告失败");
    }
  }, []);

  const refreshHistory = useCallback(async (autoOpenLatest = false) => {
    setHistoryLoading(true);
    try {
      const items = await fetchReports();
      setReports(items);
      if (autoOpenLatest && items.length > 0) {
        const latestDone = items.find((item) => item.status === "done") ?? items[0];
        await loadReportIntoView(latestDone.id);
      }
    } catch {
      // backend might not be started yet
    } finally {
      setHistoryLoading(false);
    }
  }, [loadReportIntoView]);

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((data) => {
        if (active) {
          setHealth(data);
          setHealthError(null);
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setHealth(null);
          setHealthError(err instanceof Error ? err.message : "无法连接后端");
        }
      });

    void refreshHistory(true);

    return () => {
      active = false;
      abortRef.current?.abort();
    };
  }, [refreshHistory]);

  const handleSaveSettings = (event: React.FormEvent) => {
    event.preventDefault();
    saveLlmSettings(settings);
    setSavedNotice(true);
    window.setTimeout(() => setSavedNotice(false), 1800);
  };

  const handleResetSettings = () => {
    setSettings(DEFAULT_LLM_SETTINGS);
    saveLlmSettings(DEFAULT_LLM_SETTINGS);
  };

  const handleStopAnalysis = (event: React.MouseEvent<HTMLButtonElement>) => {
    // Abort may restore the submit button before the click's default action.
    event.preventDefault();
    abortRef.current?.abort();
  };

  const handleStartAnalysis = async (event: React.FormEvent) => {
    event.preventDefault();
    const trimmedUrl = repoUrl.trim();
    if (!trimmedUrl || isRunning) {
      return;
    }

    if (!settings.apiKey.trim()) {
      setErrorMessage("请先在右侧“API 设置”中填写有效的 LLM API Key。");
      setSettingsOpen(true);
      return;
    }

    const controller = new AbortController();
    abortRef.current = controller;

    setIsRunning(true);
    setErrorMessage(null);
    setSteps([]);
    setMarkdown("");
    setActiveReportId(null);
    setActiveRepoName(null);
    setActiveRepoUrl(trimmedUrl);

    try {
      await streamAnalyzeRepository(
        trimmedUrl,
        settings,
        {
          onInit: (payload) => {
            setActiveReportId(payload.report_id);
            setActiveRepoName(payload.repo_name);
            setActiveRepoUrl(payload.repo_url);
          },
          onStep: (payload) => {
            setSteps((prev) => [...prev, payload.step]);
          },
          onReport: (payload) => {
            setActiveReportId(payload.report_id);
            setActiveRepoName(payload.repo_name);
            setActiveRepoUrl(payload.repo_url);
            setMarkdown(payload.markdown_content);
          },
          onError: (payload) => {
            setErrorMessage(payload.message);
          },
        },
        controller.signal
      );
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === "AbortError") {
        setErrorMessage("已手动中止本次拆解任务。");
      } else {
        setErrorMessage(err instanceof Error ? err.message : "请求失败");
      }
    } finally {
      abortRef.current = null;
      setIsRunning(false);
      void refreshHistory(false);
    }
  };

  const handleSelectHistory = (reportId: string) => {
    if (isRunning) {
      return;
    }
    setHistoryOpen(false);
    void loadReportIntoView(reportId);
  };

  const handleDeleteHistory = async (reportId: string) => {
    try {
      await deleteReportById(reportId);
      setReports((prev) => prev.filter((item) => item.id !== reportId));
      if (activeReportId === reportId) {
        setActiveReportId(null);
        setActiveRepoName(null);
        setActiveRepoUrl(null);
        setSteps([]);
        setMarkdown("");
      }
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : "删除失败");
    }
  };

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-slate-50 text-slate-900">
      {/* Top Bar */}
      <header className="flex shrink-0 items-center gap-3 border-b border-slate-200 bg-white px-4 py-3">
        <div className="flex items-center gap-2 pr-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white">
            <GitBranch className="h-4 w-4" />
          </div>
          <div>
            <h1 className="text-sm font-semibold leading-tight">RepoLens</h1>
            <p className="text-[11px] text-slate-500">本地 GitHub 仓库深度拆解器</p>
          </div>
        </div>

        <form
          className="flex flex-1 items-center gap-2"
          onSubmit={(e) => {
            void handleStartAnalysis(e);
          }}
        >
          <input
            type="url"
            value={repoUrl}
            disabled={isRunning}
            onChange={(e) => setRepoUrl(e.target.value)}
            placeholder="输入公开 GitHub 仓库 URL，例如 https://github.com/owner/repo"
            className="h-9 flex-1 rounded-md border border-slate-300 bg-slate-50 px-3 text-sm outline-none transition focus:border-slate-900 focus:bg-white disabled:opacity-60"
          />
          {isRunning ? (
            <button
              type="button"
              onClick={handleStopAnalysis}
              className="inline-flex h-9 items-center gap-1.5 rounded-md bg-rose-600 px-4 text-sm font-medium text-white transition hover:bg-rose-700"
            >
              <Square className="h-3.5 w-3.5 fill-current" />
              停止
            </button>
          ) : (
            <button
              type="submit"
              disabled={!repoUrl.trim() || !health}
              title={!health ? "请先启动本地后端服务" : "开始拆解仓库"}
              className="inline-flex h-9 items-center gap-1.5 rounded-md bg-slate-900 px-4 text-sm font-medium text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Sparkles className="h-4 w-4" />
              开始拆解
            </button>
          )}
        </form>

        <div className="flex items-center gap-2">
          <div
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${
              health
                ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                : "bg-amber-50 text-amber-700 border border-amber-200"
            }`}
            title={
              health
                ? `SQLite 已就绪 · 上限 ${health.max_core_source_files} 个核心文件`
                : healthError ?? "检查后端中"
            }
          >
            <Activity className="h-3.5 w-3.5" />
            {health ? "后端已连接" : "后端未连接"}
          </div>

          <button
            type="button"
            disabled={isRunning}
            onClick={() => {
              setHistoryOpen(true);
              void refreshHistory(false);
            }}
            className="inline-flex h-9 items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 text-sm font-medium text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <History className="h-4 w-4" />
            历史
            {reports.length > 0 && (
              <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600">
                {reports.length}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setSettingsOpen(true)}
            className="inline-flex h-9 items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 text-sm font-medium text-slate-700 transition hover:bg-slate-100"
          >
            <Settings className="h-4 w-4" />
            API 设置
            {!settings.apiKey && (
              <span className="h-2 w-2 rounded-full bg-amber-500" title="尚未填写 API Key" />
            )}
          </button>
        </div>
      </header>

      {/* Main Split Workbench */}
      <main className="grid min-h-0 flex-1 grid-cols-12">
        <StepsTimeline steps={steps} isRunning={isRunning} />
        <ReportView
          repoName={activeRepoName}
          repoUrl={activeRepoUrl}
          markdown={markdown}
          isRunning={isRunning}
          errorMessage={errorMessage}
        />
      </main>

      {/* History Drawer */}
      <HistoryDrawer
        open={historyOpen}
        reports={reports}
        activeReportId={activeReportId}
        loading={historyLoading}
        onClose={() => setHistoryOpen(false)}
        onSelect={handleSelectHistory}
        onDelete={(id) => {
          void handleDeleteHistory(id);
        }}
      />

      {/* Settings Drawer */}
      {settingsOpen && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/30">
          <div className="flex h-full w-full max-w-md flex-col bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">LLM API 配置（OpenAI 兼容）</h2>
                <p className="text-xs text-slate-500">仅保存在本地浏览器 localStorage，不写入代码库</p>
              </div>
              <button
                type="button"
                onClick={() => setSettingsOpen(false)}
                className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSaveSettings} className="flex flex-1 flex-col gap-4 p-5">
              <label className="flex flex-col gap-1.5">
                <span className="text-xs font-medium text-slate-700">Base URL</span>
                <input
                  type="url"
                  required
                  value={settings.baseUrl}
                  onChange={(e) => setSettings({ ...settings, baseUrl: e.target.value })}
                  placeholder="https://api.openai.com/v1"
                  className="h-9 rounded-md border border-slate-300 px-3 text-sm outline-none focus:border-slate-900"
                />
              </label>

              <label className="flex flex-col gap-1.5">
                <span className="text-xs font-medium text-slate-700">API Key</span>
                <input
                  type="password"
                  value={settings.apiKey}
                  onChange={(e) => setSettings({ ...settings, apiKey: e.target.value })}
                  placeholder="sk-..."
                  className="h-9 rounded-md border border-slate-300 px-3 text-sm outline-none focus:border-slate-900"
                />
              </label>

              <label className="flex flex-col gap-1.5">
                <span className="text-xs font-medium text-slate-700">Model</span>
                <input
                  type="text"
                  required
                  value={settings.model}
                  onChange={(e) => setSettings({ ...settings, model: e.target.value })}
                  placeholder="gpt-4o-mini / deepseek-chat / ..."
                  className="h-9 rounded-md border border-slate-300 px-3 text-sm outline-none focus:border-slate-900"
                />
              </label>

              <div className="mt-auto flex items-center justify-between border-t border-slate-100 pt-4">
                <button
                  type="button"
                  onClick={handleResetSettings}
                  className="text-xs text-slate-500 hover:text-slate-800"
                >
                  恢复默认
                </button>
                <div className="flex items-center gap-2">
                  {savedNotice && <span className="text-xs text-emerald-600">已保存</span>}
                  <button
                    type="submit"
                    className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
                  >
                    保存配置
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
