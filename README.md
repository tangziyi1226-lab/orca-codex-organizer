# Orca Codex Organizer

Orca 同时派出几个 Worker 后，你能在 Codex 侧栏直接看出它们属于哪个项目、各自负责什么、哪些需要你处理。切到 Orca 的 **Agent Tree**，可以展开主 Bot，沿着派工关系找到下一级 Worker。

![模拟的 Codex 会话列表、整理后双分区和 Orca 派工树](docs/sidebars.png)

上图用虚构项目 Atlas 和 Notes 演示 320 px 侧栏。两个项目共用了五次相似的 Worker 开场白。选中的那行来自 Atlas 的空结果提示审查，正在等待确认。另一项键盘导航测试失败，所以主会话显示「需处理 2」。

## 为什么侧栏里总是同一句话

Orca 交给 Worker 的首条消息包含角色说明、任务 ID、工作区约束和实际任务。自动派工时，Codex 会话可能还没有设置名称，侧栏只能取消息开头做预览。主 Bot 可能都叫 `Home`。同一 Item 下如果省略 `--task-title`，多个任务还可能继承同一个总目标。

~~~text
You are working inside Orca, a multi-agent IDE. You are a dispatched worker.
Your task ID is: task_demo_search
…通用协作说明…
=== TASK ===
Atlas · 审查 · 空结果提示
检查关键词没有命中时的提示文案和键盘操作。
~~~

整理器读取现有线程的首条消息及 Orca 派工记录。在这个例子中，它取 `=== TASK ===` 后第一行作为标题，把同一条 Codex 会话放入 `Orca` 分区。打开状态后，标题变成 `? Atlas · 审查 · 空结果提示`，完成时变成 `✓ Atlas · 审查 · 空结果提示`。原会话 ID、消息和工作区仍可直接访问。

## 两个入口

| 使用位置 | 能看到什么 | 操作 |
| --- | --- | --- |
| Codex 原生侧栏 | `Orca` 和 `Automations` 两个默认分区。项目、任务、状态和主 Bot 进度都在标题里 | 点击原会话继续工作 |
| Codex 插件 | 这版 Codex 的自定义侧栏能力限于分区和标题。完整层级在对话中按需展示 | 输入 `$agent-tree:tree`，可补充「只看 Atlas」或「只看需处理」 |
| Orca 侧栏 | 项目选择、主 Bot、直接及嵌套 Worker、状态和最近快照时间 | 展开分支，选主 Bot 看目标，选任务看工作区。点「需处理」筛选待确认和失败项 |

![模拟的 Orca 侧栏，左侧显示完整项目，右侧保留需处理项和上级任务](docs/attention.png)

状态前缀为 `✓` 已完成、`▶` 运行中、`?` 待确认、`!` 失败、`–` 已停止、`·` 未知。主会话优先提示需处理数，其余时间显示成功数和总派工数。Orca 面板按项目和运行分别计数。一个主会话有多轮派工时，Codex 标题合计该主会话关联的派工。复用一个 Worker 时，标题显示该线程最近一次派工的状态。

## 安装

适用于 macOS、Python 3.10+ 和已登录且支持会话分区的 Codex。整理器只依赖 Python 标准库。双端插件还需要 `codex`、`orca` 命令。核对过的版本为 Orca 1.4.318 和 Codex CLI 0.180.0-alpha.5.1。

[下载 v1.1.0](https://github.com/tangziyi1226-lab/orca-codex-organizer/releases/tag/v1.1.0) 里的 `orca-codex-organizer-v1.1.0.zip`，解压到常用位置并进入解压后的目录。也可以只下载 `orca-codex.py` 使用整理器和终端派工树。

### 先预览，再启用

~~~sh
python3 -I orca-codex.py install
~/.local/bin/orca-codex preview
~~~

首次安装会创建命令入口和默认配置。预览会列出符合条件的会话、建议名称和分区。确认后执行下面三行。

~~~sh
~/.local/bin/orca-codex sync
~/.local/bin/orca-codex sidebar-on
~/.local/bin/orca-codex install --auto --bot-rules
~~~

- `sync` 整理当前账号下未完成基础整理的会话。新线程有 15 秒初始化时间。
- `sidebar-on` 立即生成本机快照，并给工具命名过的主会话和 Worker 加上进度或状态。
- `--auto` 注册用户级 LaunchAgent，加载时检查一次，此后约每 60 秒检查。桌面端在刷新会话列表后显示变化。
- `--bot-rules` 先备份现有 Bot 的 `SOUL.md`，再补充命名约定。建议为每个 Worker 指定独立的 `--task-title '项目名 · 阶段 · 核心目标'`，并把相同名称放在 `--spec` 第一行。以后新增 Bot 可重跑最后一行。两个开关都可单独省略。

### 在 Codex 调用 Agent Tree

从完整安装包根目录运行，保留该目录作为本地插件来源。Codex 将从 `.agents/plugins/marketplace.json` 读取插件信息。

~~~sh
codex plugin marketplace add "$PWD"
codex plugin add agent-tree@orca-organizer
codex plugin list --marketplace orca-organizer
~~~

在新对话中输入 `$agent-tree:tree 按项目列出 Worker`。技能调用 `~/.local/bin/orca-codex tree`，让 Codex 根据命令输出展示主从关系和原会话链接。需要只在本机查看时，可以直接在终端运行该命令。

### 在 Orca 启用 Agent Tree

~~~sh
orca plugin inspect ./orca-plugin --json
orca plugin install ./orca-plugin --json
~~~

Orca 会显示本地插件来源、访问范围和本次文件对应的审批指纹。此面板使用 `trusted-worker`，Orca 在宿主机以当前用户的权限启动独立 Node.js 进程。随包的 [worker.mjs](orca-plugin/src/worker.mjs) 读取并监听整理器的 `tree.json`，清单声明的额外 Orca API 权限列表为空。核对后用安装结果中 `error.data.command` 给出的完整命令批准，随后在侧栏打开 **Agent Tree**。指纹随文件或版本变化。

刷新图标会重新读取已有快照。需要立刻查询最新派工时，先执行一次 `~/.local/bin/orca-codex sync`。面板展示的是最近一次成功生成的本机快照，暂停自动同步后可通过时间判断新鲜度。

## 工作原理与范围

1. **找线程。** 只读查询 `~/.codex/state_*.sqlite`，筛选 `originator = orca_desktop`。跳过置顶、归档、附属、临时会话和 Codex 原生子 Agent。通过 App Server 的当前账号视图复核 ID。
2. **提取主题。** 三段式任务首行优先。其次使用 `orchestration.db` 里同一轮内可区分的任务标题，再回退到任务首句或工作区名。普通会话按首句和目录处理，主 Bot 的默认 Home 采用 Bot 显示名。
3. **写入侧栏。** 使用 `thread/name/set`、`threadSection/create` 和 `thread/section/move`。有标题的线程保留原名，已分区或已有项目的线程保留原位置。基础整理完成后只跟踪工具起过名、当前值仍与工具上次写入值一致的状态标题。
4. **还原派工。** 将 `dispatch_contexts`、`runs`、`tasks`、`worker_dispatches` 和 `question_threads` 联合查询，通过 `agent-session-domain.db` 中的会话句柄关联 Codex 线程。以 `creator_dispatch_id` 还原层级，优先采用明确的终态，再看未答问题和最近一轮活动。只展示能关联到当前账号已整理线程的派工。未关联的普通对话仍在原分区中。

## 配置、升级与撤销

数据目录为 `~/.local/share/orca-codex-organizer/`。`rules.json` 存规则，`state.json` 记原始名称、分区与各步骤进度，`tree.json` 含项目、简短目标、任务名、工作区简称、关联标识和状态，`last-run.json` 记录上次定时检查结果。Bot 的备份在 `backups/bots/`。这些文件留在本机。只有运行 Codex 对话技能时，树命令的输出才会作为该次对话的上下文提供给 Codex。

~~~json
{
  "bot_names": {"atlas-helper": "Atlas"},
  "sections": {"orca": "Orca", "automation": "Automations"},
  "history": {}
}
~~~

从 v1.0.0 升级时安装程序沿用现有配置与处理记录。使用 `project_sections`、`bot_sections` 和 `default_sections` 的配置可以继续按项目分区。若希望新会话采用双分区，在现有规则中加入示例的 `sections`。已有会话可直接在 Codex 侧栏手动移动。

| 命令 | 作用 |
| --- | --- |
| `orca-codex preview --thread ID` | 预览指定的新会话。将 preview 换成 sync 可执行单条整理 |
| `orca-codex status` | 查看累计数量、自动检查、侧栏开关和最近错误 |
| `orca-codex pause` / `orca-codex resume` | 暂停或恢复后台扫描，手动命令仍可使用 |
| `orca-codex tree` | 只读查看当前派工树及 Codex 会话链接 |
| `orca-codex sidebar-off` | 将当前可核验的状态标题恢复成基础名，删除快照并关闭进度刷新 |
| `orca-codex uninstall` | 关闭已开启的状态展示，移除用户级服务、程序和命令入口。保留整理过的名称、分区、规则与备份 |

如果终端找不到 `orca-codex`，使用完整路径 `~/.local/bin/orca-codex`。同步中断时重新运行 `sync`，程序先核对各步骤已写入的值。手动还原基础整理可参照 `state.json` 的 `before` 字段，在 Codex 中调整。需要删除 Bot 约定时，请对照备份移除新增段落。

两个插件可独立卸载。移除本地市场前先卸载其中的插件。

~~~sh
codex plugin remove agent-tree@orca-organizer
codex plugin marketplace remove orca-organizer
orca plugin uninstall local.agent-tree
~~~

## 源码逐行读

按原文件行号对照代码与中文说明。发行包中的 `Code-Guide.html` 可以离线按行号、函数名或中文关键词搜索。

- 想知道名称从哪来，先看第 317 行的 `suggest`。第 344 行寻找任务分隔符，第 436 行提交改名，第 452 行移动分区。[v1.1.0 整理器](docs/organizer.md) · [v1.0.0 整理器](docs/v1.0.0.md)
- 想知道状态和分支怎样展示，先看第 489 行的 `task_state`、第 531 行的 `build_tree`，再看插件的读取和渲染。[Orca 快照读取](docs/worker.md) · [Orca 树面板](docs/panel.md) · [Codex 技能](docs/codex.md)

在源码目录可运行以下检查。测试使用虚构项目和临时目录。

~~~sh
python3 -I -B -m unittest discover -s tests
orca plugin test ./orca-plugin
orca plugin types ./orca-plugin
tsc -p ./orca-plugin --noEmit
~~~
