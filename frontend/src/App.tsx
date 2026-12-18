import { useEffect, useState } from "react";
import {
  Activity,
  Copy,
  FileCode2,
  GitBranch,
  History,
  Settings,
  Sparkles,
  X,
} from "lucide-react";
import {
  DEFAULT_LLM_SETTINGS,
  loadLlmSettings,
  saveLlmSettings,
  type LlmSettings,
} from "./types/settings";

interface HealthResponse {
  status: string;
  service: string;
  db_ready: boolean;
  max_core_source_files: number;
}

export default function App() {
  const [repoUrl, setRepoUrl] = useState("");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settings, setSettings] = useState<LlmSettings>(() => loadLlmSettings());
  const [savedNotice, setSavedNotice] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/api/health")
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return (await res.json()) as HealthResponse;
      })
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

    return () => {
      active = false;
    };
  }, []);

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
            e.preventDefault();
          }}
        >
          <input
            type="url"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
            placeholder="输入公开 GitHub 仓库 URL，例如 https://github.com/owner/repo"
            className="h-9 flex-1 rounded-md border border-slate-300 bg-slate-50 px-3 text-sm outline-none transition focus:border-slate-900 focus:bg-white"
          />
          <button
            type="submit"
            disabled
            title="拆解流水线将在下一步接入"
            className="inline-flex h-9 items-center gap-1.5 rounded-md bg-slate-900 px-4 text-sm font-medium text-white opacity-60 cursor-not-allowed"
          >
            <Sparkles className="h-4 w-4" />
            开始拆解
          </button>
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
            disabled
            title="历史报告面板将在后续步骤接入"
            className="inline-flex h-9 items-center gap-1.5 rounded-md border border-slate-200 bg-white px-3 text-sm text-slate-500 opacity-60 cursor-not-allowed"
          >
            <History className="h-4 w-4" />
            历史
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
        {/* Left Panel: Agent Steps Stream */}
        <section className="col-span-4 flex min-h-0 flex-col border-r border-slate-200 bg-white">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Agent 检索与思考步骤
            </span>
            <span className="text-xs text-slate-400">待接入 SSE 流</span>
          </div>
          <div className="flex flex-1 flex-col items-center justify-center p-6 text-center text-slate-400">
            <FileCode2 className="mb-2 h-8 w-8 stroke-[1.5]" />
            <p className="text-sm font-medium text-slate-600">暂无运行中的拆解任务</p>
            <p className="mt-1 max-w-xs text-xs leading-relaxed">
              后续接入分析引擎后，这里将实时展示浅克隆、文件树过滤、核心源码精读与推理轨迹。
            </p>
          </div>
        </section>

        {/* Right Panel: Single-Page Research Report */}
        <section className="col-span-8 flex min-h-0 flex-col bg-slate-50">
          <div className="flex items-center justify-between border-b border-slate-200 bg-white px-5 py-2.5">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              单页研究报告
            </span>
            <button
              type="button"
              disabled
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-400 cursor-not-allowed"
            >
              <Copy className="h-3.5 w-3.5" />
              复制 Markdown
            </button>
          </div>
          <div className="flex flex-1 flex-col items-center justify-center p-8 text-center text-slate-400">
            <p className="text-sm font-medium text-slate-600">报告视图骨架已就绪</p>
            <p className="mt-1 max-w-md text-xs leading-relaxed">
              这里将渲染带架构概览、Mermaid 架构图及精确文件路径与行号引用的单页 Markdown 报告。
            </p>
          </div>
        </section>
      </main>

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
