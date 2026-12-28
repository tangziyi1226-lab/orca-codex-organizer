# Orca Codex Organizer

把本机 Orca 派发的 Codex 对话按项目放进侧边栏，使用任务正文给缺少标题的 Worker 命名。适用于 macOS、Python 3.10+，只使用 Python 标准库。需要已登录的 Codex 和支持会话分区的 Codex CLI。

例如，工作区 ~/orca/workspaces/Atlas/search 中的派工消息以通用 Worker 说明开头，在 === TASK === 后写有「Atlas · 审查 · 搜索结果排序」。整理后，侧边栏的 Atlas 分区会显示这个任务标题。Bot 的默认 Home 会话带上 Bot 名称，定时任务归入 Orca Automations。

## 快速安装

在已登录并有仓库读取权限的 GitHub CLI 中，进入一个空目录后运行以下命令。也可以直接从 [Releases](https://github.com/tangziyi1226-lab/orca-codex-organizer/releases/latest) 下载单个 Python 文件。

~~~sh
gh release download v1.0.0 -R tangziyi1226-lab/orca-codex-organizer -p orca-codex.py
python3 orca-codex.py install --auto --bot-rules
~~~

这条安装命令会立即整理已有会话，并在每次登录后通过用户级 LaunchAgent 每分钟检查一次。新会话有 15 秒的初始化时间。--bot-rules 会为现有 Orca Bot 备份并补充 SOUL.md 的 Worker 命名段落。以后添加 Bot，可再次执行安装命令。

要先查看候选项，单独运行以下两条命令，确认后再启用自动整理。

~~~sh
python3 orca-codex.py install
~/.local/bin/orca-codex preview
~~~

## 日常使用

如果 ~/.local/bin 位于 PATH 中，直接使用 orca-codex。否则使用完整路径 ~/.local/bin/orca-codex。

| 命令 | 行为 |
| --- | --- |
| orca-codex preview | 预览当前账号下待处理的 Orca 会话 |
| orca-codex sync | 立即处理一次，可加 --thread 和会话 ID |
| orca-codex status | 查看服务、累计变更及最近一次后台检查 |
| orca-codex pause | 暂停后台整理 |
| orca-codex resume | 恢复已安装的后台服务的定时处理 |
| orca-codex uninstall | 卸载启动项、命令入口与程序 |

## 规则与数据

程序通过只读 SQLite 查询本地会话索引，匹配来源 orca_desktop，并从 Orca 编排记录或任务正文提取标题。通过 Codex App Server 复核账号与会话后，使用 thread/name/set 和 thread/section/move 写回。已归档、置顶、附属会话与原生子 Agent 会跳过。用户已有的有效标题与分组优先。整理后再手动改名或移动，后续扫描会跳过已处理的会话。桌面侧边栏可能需等下一次刷新才能反映变更。

配置目录为 ~/.local/share/orca-codex-organizer/。rules.json 决定 Bot 显示名、项目和 Bot 到分区的映射，映射的键用小写。下面的例子把同一项目下的 Bot 和 Worker 收到同一个分区。

~~~json
{
  "bot_names": {"atlas-helper": "Atlas"},
  "bot_sections": {"atlas-helper": "Atlas"},
  "project_sections": {"atlas": "Atlas"},
  "default_sections": {"bot": "Orca Bots", "automation": "Orca Automations", "misc": "Orca 工作区"},
  "history": {}
}
~~~

state.json 记录处理前的标题、分区和执行进度。重新安装会复用配置、记录与暂停状态。卸载后会保留已整理的对话、Bot 规则及本地数据。恢复 Bot 原文时可从 backups/bots/ 核对备份。程序在本地处理文本，整理过程无需调用模型。

## 兼容性

已核对 Orca 1.4.318 和 Codex CLI 0.180.0-alpha.5.1 的本地数据格式。默认使用 ~/.codex、~/.orca/bots 及 Orca 的默认工作区目录。若升级后索引结构或 App Server 协议有变，使用 status 查看最近一次错误。
