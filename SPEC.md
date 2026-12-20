# SPEC - RepoLens

> 所有模型与工具在修改代码前先读本文件。需求变更先改这里，再写代码。

## 1. 给谁用
- 目标用户：独立开发者及免登录访客，每人使用自己的模型 API Key。
- 使用场景：拿到一个陌生公开 GitHub 仓库（中小型，核心源码文件 < 200 个）时，快速吃透其整体架构、项目入口、核心调用链路与关键模块实现。

## 2. 第一版核心功能（只做这 1 个闭环）
- 核心流程：
  1. 用户输入公开 GitHub 仓库 URL，点击开始拆解（需已配置自己的 LLM API Key）。
  2. 后端浅克隆仓库至本地临时目录并提取文件树，由 Agent 自主筛选并按需精读核心源码文件，同时向前端实时流式推送检索与思考步骤。
  3. 拆解完成后，生成并保存单页研究报告：包含架构概览、Mermaid 架构图、核心链路解析，以及带精确文件路径与行号引用的关键源码说明。
  4. 支持在页面一键复制报告 Markdown 原文，以及从本地历史记录重新打开已生成的报告。

## 3. 第一版明确不做（以后再说）
- 其他代码托管平台链接解析（如 GitLab、Gitee、本地压缩包上传）
- 私有仓库支持与 GitHub Token 鉴权
- 用户账号系统、登录与云端同步
- 重型向量数据库（RAG/Embedding）与复杂 AST 图数据库
- 超大型仓库（核心源码文件 >= 200 个）全量分析
- 报告生成后的多轮对话追问
- 多仓库横向对比
- PDF 等复杂格式导出（仅保留一键复制 Markdown）

## 4. 界面与交互形态
- 页面/视图：极简本地 Web 单页工作台
  - 顶部栏：公开 GitHub URL 输入框、开始分析按钮、历史报告切换入口、API Key 设置抽屉入口。
  - 左侧栏：实时流式展示 Agent 的检索、选文件、精读与思考步骤。
  - 右侧主区：渲染单页研究报告（Markdown 正文 + Mermaid 架构图 + 精确文件路径与行号引用）及“复制 Markdown”按钮。
- 风格参考：干净、低干扰的开发者工具工作台（类似技术文档阅读器 + 轻量 Agent 执行面板）。

## 5. 数据存哪
- 存储方案：
  - 报告与任务状态保存在服务端 SQLite。通过 HttpOnly Cookie 区分浏览器，按 owner_id 限制所有读写，清除 Cookie 后无法自动找回。升级前的记录默认封存，仅凭管理员在本机生成的一次性凭证绑定。
  - 单进程限制浏览器、来源 IP 和整体请求频率，拆解与扫描共享并发上限。模型地址使用可信 HTTPS 列表。上线前网关需支持 HTTPS、透传 Cookie 和 Set-Cookie、替换不可信的转发头并传入真实 IP。
  - LLM API Key 等个人配置：浏览器 `localStorage`（或本地配置文件），仅在请求时使用，不硬编码进仓库。
  - 浅克隆源码：本地临时工作目录（支持任务结束后或手动一键清理）。
- 核心数据结构：
  - `reports`：`id`、`owner_id`、`repo_url`、`repo_name`、`status`（running / done / failed）、`steps_json`（Agent 检索思考步骤）、`markdown_content`、`created_at`。

## 6. 技术栈与运行方式
- 技术栈：
  - 前端：Vite + React + TypeScript + Tailwind CSS（后续接入 Markdown + Mermaid 渲染）
  - 后端：Python (`uv`) + FastAPI + Uvicorn + SQLite（标准库 `sqlite3`）+ OpenAI 兼容协议（支持自定义 Base URL / API Key / Model）
  - 目录结构：`frontend/`（前端单页工作台）、`backend/`（FastAPI 服务、SQLite 存储与 Agent 引擎）、`backend/data/`（本地 SQLite 数据库与临时浅克隆目录，均不入 Git）
- 启动命令：
  - 后端：`cd backend && uv run uvicorn app.main:app --reload --reload-dir app --port 8001`
  - 前端：`cd frontend && npm run dev`
- 检查命令（类型 / Lint / 测试）：
  - 后端：`cd backend && uv run ruff check .` 与 `uv run pytest`
  - 前端：`cd frontend && npm run typecheck` 与 `npm run build`
