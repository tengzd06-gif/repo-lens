<p align="center">
  <a href="https://repolens.go.altare.global/">
    <img src="docs/images/banner.png" alt="RepoLens · 把陌生的 GitHub 仓库变成带架构图和源码行号的中文阅读指南 · 在线体验 · 免注册免登录 · 自备 API Key" width="100%">
  </a>
</p>

<p align="center">
  <a href="https://repolens.go.altare.global/"><img alt="在线体验 RepoLens" src="https://img.shields.io/badge/%E5%9C%A8%E7%BA%BF%E4%BD%93%E9%AA%8C-%E2%86%97-B64720?style=flat&amp;labelColor=352E27"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/Python-3.12%2B-855033?style=flat&amp;labelColor=352E27">
  <img alt="React 19" src="https://img.shields.io/badge/React-19-855033?style=flat&amp;labelColor=352E27">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-476757?style=flat">
</p>

<h1 align="center">RepoLens</h1>

<p align="center">
  <strong>把陌生的 GitHub 仓库变成一份带架构图和源码行号的中文阅读指南。</strong>
</p>

<p align="center">
  <strong><a href="https://repolens.go.altare.global/">在线体验 RepoLens ↗</a></strong> ·
  <a href="#配置模型">配置模型</a> ·
  <a href="#第一次拆解">第一次拆解</a><br>
  <a href="#使用限制">使用限制</a> ·
  <a href="#安装与启动">本地安装</a> ·
  <a href="#常见问题">常见问题</a>
</p>

打开一个开源项目，第一步该读哪个文件？在 RepoLens 里粘贴仓库地址，模型会查看目录、搜索关键词、阅读关键代码，再用具体例子解释项目做什么、程序从哪里开始运行，以及数据如何在模块之间传递。

<p align="center">
  <img src="docs/images/fox-home.png" alt="RepoLens 暖纸阅读首页，右侧是戴眼镜读书的小狐狸，顶部可填写 GitHub 仓库地址" width="100%">
</p>

## 在线体验

打开 [repolens.go.altare.global](https://repolens.go.altare.global/) 即可使用，**免注册、免登录，无需安装**。

1. 点击右上角 **API 设置**，填写模型服务商提供的 Base URL、你自己的 API Key 和模型 ID，点击 **保存配置**。
2. 将 `https://github.com/pallets/itsdangerous` 粘贴到顶部输入框，点击 **开始拆解**。
3. 报告生成后，用底部导航切换章节。点击 **历史** 可以重新打开报告，无需再次调用模型。

**每位访客自备 API Key**，网站不提供公共密钥。模型调用可能产生费用，由你的模型服务商计费。开始拆解时，密钥会经 RepoLens 后端发送给你选择的模型服务。想在自己的电脑上运行后端，可以选择[本地安装](#安装与启动)。

### 历史报告如何隔离

报告保存在服务器上。RepoLens 用浏览器的 Cookie 识别访客，查看和删除报告时都会核对归属。

- **同一浏览器配置**下的标签页共享历史和 API 设置。多人共用一台电脑时，请分别使用独立的浏览器配置。
- **换浏览器、换设备或打开无痕窗口**，通常会看到独立的历史。在线版和本地版的历史也不互通。
- **清除本站 Cookie 或凭证到期**后，原来的报告将无法从浏览器找回。访客凭证有效期为 1 年，重要报告请提前点击 **复制 Markdown** 另存。

### 使用限制

每次分析一个公开 GitHub 仓库，过滤后的核心源码文件须少于 200 个。在线版同时运行 **1 个分析任务**。扫描和拆解共用以下额度，任意一项达到上限都需要等待。

| 统计范围 | 每 10 分钟最多 |
| --- | ---: |
| 单个浏览器配置 | 3 次 |
| 同一公网 IP | 10 次 |
| 全站 | 30 次 |

同一办公网络下的访客可能共用 IP 额度。参数填写错误的请求也可能计次。看到 **HTTP 429** 或任务繁忙提示时，请按页面提示稍后重试。

## 核心功能

| 你想知道什么 | RepoLens 如何帮你 |
| --- | --- |
| 这个项目能解决什么问题？ | 从实际场景讲起，解释输入、处理过程和预期结果。 |
| 哪些文件值得先读？ | 过滤依赖和构建产物，按需搜索、精读源码，实时展示检索步骤。 |
| 模块之间怎么配合？ | 用架构图展示调用关系，配合文字解释数据的流向。 |
| 怎么核对模型的说法？ | 在报告中提供文件路径和行号，方便回到源码验证。 |
| 下次还能接着看吗？ | 从此浏览器的历史重新打开报告，或一键复制 Markdown 原文保存到笔记。 |

### 界面截图

下图用 `pallets/itsdangerous` 的示例内容展示小狐狸阅读界面。点击底部的 **架构图** 或 **调用链路** 可直接跳到对应章节。要核对模型读过哪些文件，点击报告上方的 **检索过程**。

<p align="center">
  <img src="docs/images/fox-report.png" alt="小狐狸陪读界面，项目概览以邮箱确认链接为例，底部可切换报告章节" width="100%">
</p>

## 安装与启动

使用在线版可以直接跳到[配置模型](#配置模型)。本地运行需要两个终端窗口，分别启动后端和前端。以下以 Windows PowerShell 为例。

### 1. 准备工具

| 工具 | 用途 |
| --- | --- |
| [Git](https://git-scm.com/downloads) | 下载 RepoLens 和待分析的公开仓库 |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | 管理 Python 和后端依赖。项目需要 Python 3.12 或更高版本 |
| [Node.js](https://nodejs.org/zh-cn/download) | 运行前端，建议使用 24.x，安装时保留自带的 npm |

安装后重新打开 PowerShell，逐行运行以下命令。每条都能显示版本号，就可以继续。

```powershell
git --version
uv --version
node --version
npm.cmd --version
```

### 2. 下载项目

在你希望存放项目的文件夹中打开 PowerShell，运行以下命令。已有项目的用户直接进入 `repo-lens` 文件夹即可。

```powershell
git clone https://github.com/tengzd06-gif/repo-lens.git
cd repo-lens
```

### 3. 启动后端

在刚才的窗口中继续运行。首次安装时，uv 会准备独立的 Python 环境并安装依赖。

```powershell
cd backend
uv sync --locked
uv run uvicorn app.main:app --reload --reload-dir app --port 8001
```

保持窗口打开。访问 [后端健康检查](http://127.0.0.1:8001/api/health)，看到 `"status":"ok"` 和 `"db_ready":true`，说明后端和数据库已就绪。

### 4. 启动前端

在文件资源管理器中打开 **`repo-lens` 根目录**，确认能同时看到 `backend` 和 `frontend`。在地址栏输入 `powershell` 并回车，打开第二个窗口。

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

浏览器打开 **[http://localhost:5173](http://localhost:5173)**。两个窗口都要保持运行。

下次启动时，如果依赖没有变化，只需在各自目录执行最后一条启动命令。要关闭工作台，在两个窗口中分别按 `Ctrl+C`。

## 配置模型

点击右上角 **API 设置**。准备好模型服务商提供的三个值，填写后点击 **保存配置**。

| 字段 | 填什么 | 示例或说明 |
| --- | --- | --- |
| Base URL | 模型服务的接口基础地址 | 默认值为 `https://api.openai.com/v1`，无需再拼接 `/chat/completions` |
| API Key | 在模型服务商控制台创建的调用密钥 | 在 **API 设置** 中填写自己的密钥，无需 GitHub 令牌 |
| Model | 该服务商提供、你的账号有权调用的模型 ID | 界面默认值为 `gpt-4o-mini`，使用其他服务商时按其模型列表填写 |

模型需要支持 **OpenAI 兼容的 Chat Completions 接口和工具调用（Function Calling）**。工具调用让模型能主动请求搜索关键词或读取某几行代码。仅支持实时音视频接口的模型不适用。

> **数据与隐私**
>
> API 配置保存在当前浏览器的本地存储中。请避免在公用电脑上保存密钥。分析时，后端会将文件树、检索结果和选中的源码片段发送给所选模型服务。一次拆解可能调用模型多次。

## 第一次拆解

1. 把下面的仓库地址粘贴到顶部输入框，点击 **开始拆解**。

   ```text
   https://github.com/pallets/itsdangerous
   ```

2. 左栏会依次显示下载、筛选和精读进度。这里的“浅克隆”指只下载当前版本所需的内容，省去完整的提交历史。
3. 先读项目概览，再看架构图。以这个仓库为例，可以带着一个问题读下去：网站把数据交给浏览器后，收回来时怎样发现它被改过？
4. 在“源码依据”中找到感兴趣的文件。比如 `src/itsdangerous/serializer.py:309-320` 表示该文件的第 309 至 320 行。模型可能理解有误，仓库更新也会改变行号，重要结论请对照源码核实。
5. 点击 **复制 Markdown** 保存全文，或通过 **历史** 重新打开报告。查看已有报告无需再次调用模型。

## 常见问题

**开始拆解按钮是灰色的，怎么办？**

先填写仓库地址，再到 **API 设置** 查看后端连接状态。如果健康检查打不开，检查第一个终端是否仍在运行、端口是否为 `8001`。后端启动后刷新网页。

**为什么浅克隆失败？**

先确认浏览器能打开公开仓库首页，地址形如 `https://github.com/作者/仓库名`，不要粘贴单个文件或分支的页面链接。在终端运行 `git --version` 确认 Git 已安装。若提示 `Permission denied` 或 `unable to update refs`，检查本地临时目录的写入权限及文件占用情况。

**为什么扫描成功后，第一轮分析却失败了？**

检查 Base URL、密钥和模型 ID 是否来自同一服务，账号是否有可用额度，模型是否支持工具调用。如果服务返回 500，先查看服务商状态，再决定是否重试。

**为什么提示 Base URL 未获允许？**

后端仅允许 [可信地址列表](backend/app/main.py) 中的模型服务。管理员可通过 `REPOLENS_EXTRA_BASE_URLS` 补充可信的 HTTPS 地址，多个地址用英文逗号分隔。不要在地址中填写密钥。

**本地部署时，报告和临时文件放在哪里？**

报告、任务状态和检索步骤保存在 `backend/data/repolens.db`。分析时的仓库副本位于 `backend/data/clones/`，任务结束后会尝试自动清理。删除数据库会丢失本地历史，请先保存需要的报告。

**从旧版升级后，怎么找回本地报告？**

升级前请先备份数据库。旧记录默认隐藏。在自己电脑上启动前后端后，进入 `backend` 运行 `uv run python -m app.claim_history`。默认浏览器会打开本地页面，确认是自己的常用浏览器后再点确定。链接仅限使用一次，10 分钟内有效，请勿分享。

## 技术栈

| 模块 | 技术 |
| --- | --- |
| 浏览器工作台 | React 19、TypeScript、Vite 6、Tailwind CSS 4 |
| 报告与架构图 | react-markdown、remark-gfm、Mermaid |
| 本地后端 | Python 3.12+、FastAPI、Uvicorn |
| 源码检索与分析 | Git 浅克隆、OpenAI Python SDK、`read_file` 和 `search_files` 工具 |
| 实时进度与历史记录 | SSE（服务器向网页推送事件）、SQLite |
