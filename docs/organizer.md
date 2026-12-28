# v1.1.0 · orca-codex.py 逐行讲解

原文件 731 行，逐行解释其中 646 个非空行。保留原始行号，空白行用于排版。示例中的项目及路径由本机数据决定。

[依赖与路径](#L1) · [配置与命名约定](#L34) · [文件和 Bot 备份](#L48) · [登录服务](#L89) · [安装与卸载](#L124) · [会话筛选](#L160) · [服务握手与通信](#L195) · [标题提取](#L265) · [生成整理建议](#L317) · [复核与分区匹配](#L373) · [写入与中断恢复](#L406) · [批量同步](#L463) · [派工状态](#L483) · [关联主从会话](#L522) · [输出树和进度](#L564) · [刷新与撤销状态](#L609) · [运行报告](#L653) · [命令行入口](#L666)


<a id="L1"></a>

## 依赖与路径

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 1 | <code>#!/usr/bin/env python3</code> | 从 PATH 找到 python3，允许直接运行可执行脚本。 |
| 2 | <code>"""Organize Orca chats and show dispatch progress via Codex App Server on macOS."""</code> | 模块说明，标出平台和与 Codex 交互的方式。 |
| 3 | <code>import argparse</code> | 解析命令和开关，例如 sync --thread。 |
| 4 | <code>import contextlib</code> | 为数据库和子进程提供有退出清理的上下文。 |
| 5 | <code>from datetime import datetime</code> | 生成检查时间及无主题会话的日期。 |
| 6 | <code>import fcntl</code> | 用 macOS 文件锁串行化手动和定时处理。 |
| 7 | <code>import json</code> | 读写配置、快照及 App Server 的消息。 |
| 8 | <code>import os</code> | 使用文件替换、权限、用户 ID 等系统能力。 |
| 9 | <code>import plistlib</code> | 编解码 LaunchAgent 的 plist 配置。 |
| 10 | <code>from pathlib import Path</code> | 用路径对象定位用户目录、索引和脚本。 |
| 11 | <code>import re</code> | 识别派工头、任务分隔行和标题前缀。 |
| 12 | <code>import shutil</code> | 查找 PATH 里的 codex。 |
| 13 | <code>import signal</code> | 为每次远程过程调用设置超时。 |
| 14 | <code>import sqlite3</code> | 通过标准库只读查询本机 SQLite 索引。 |
| 15 | <code>import subprocess</code> | 启动 Codex 服务及执行 launchctl。 |
| 16 | <code>import sys</code> | 访问平台、解释器路径、标准错误和退出码。 |
| 17 | <code>import tempfile</code> | 创建同目录的临时文件以便原子替换。 |
| 18 | <code>import time</code> | 计算新会话年龄，给备份分配纳秒时间戳。 |
| 20 | <code>HOME = Path.home()</code> | 取当前用户主目录。 |
| 21 | <code>DATA = HOME / '.local/share/orca-codex-organizer'</code> | 集中存放程序、规则、快照、备份与处理记录。 |
| 22 | <code>STATE = DATA / 'state.json'</code> | 逐会话保存改名前的内容和执行进度。 |
| 23 | <code>PAUSED = DATA / 'paused'</code> | 文件存在即暂停自动检查。 |
| 24 | <code>CODEX = HOME / '.codex'</code> | 定位 Codex 的默认数据根目录。 |
| 25 | <code>ORCA_TASKS = HOME / 'Library/Application Support/orca/orchestration.db'</code> | 定位 Orca 的编排数据库，按任务 ID 查询。 |
| 26 | <code>BUNDLED = Path('/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex')</code> | 优先尝试桌面应用内置的 Codex CLI。 |
| 27 | <code>LABEL = 'local.orca.codex-organizer'</code> | 给当前用户的后台服务指定唯一标签。 |
| 29 | <code>VERSION = '1.1.0'</code> | 提供命令输出和服务握手的版本号。 |
| 30 | <code>ENTRY = DATA / 'orca-codex.py'</code> | 安装后 Python 脚本的固定位置。 |
| 31 | <code>LINK = HOME / '.local/bin/orca-codex'</code> | 命令行入口指向安装副本。 |
| 32 | <code>AGENT = HOME / 'Library/LaunchAgents' / (LABEL + '.plist')</code> | 把服务标签映射为用户登录启动项文件。 |
| 33 | <code>RULES = DATA / 'rules.json'</code> | 定位用户可编辑的命名和分组规则。 |

<a id="L34"></a>

## 配置与命名约定

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 34 | <code>DEFAULT_RULES = {</code> | 开始定义首次安装使用的默认规则。 |
| 35 | <code>'bot_names': {}, 'sections': {'orca': 'Orca', 'automation': 'Automations'}, 'history': {},</code> | 配置普通与自动任务两个分区，预留 Bot 别名和逐条覆盖。 |
| 36 | <code>}</code> | 结束默认规则，已有规则文件会优先使用。 |
| 37 | <code>BOT_HEADING = '## Worker 命名与会话组织规范'</code> | 以这一节标题检查 Bot 是否已经加过规则。 |
| 38 | <code>BOT_TEXT = '''## Worker 命名与会话组织规范</code> | 开始定义写入 SOUL.md 的完整 Markdown 段落。 |
| 40 | <code>- 每次新建任务都显式指定 --task-title '项目名 · 任务阶段 · 核心目标'，标题在 30 个字以内。同一个 Item 下的各个 Worker 用不同标题。例：Demo · 审查 · 登录页键盘操作。</code> | 要求 Bot 给同一 Item 的不同 Worker 起独立的三段式短名。 |
| 41 | <code>- 用 orca orchestration worker-start 派工时，把同一标题单独放在 --spec 或 --spec-file 第一行，随后写目标、约束和交付要求。若先用 task-create，在创建时设置标题，派工时用 --task 引用它。</code> | 要求派工正文第一行重复标题，已有任务则引用任务 ID。 |
| 42 | <code>- 关联 Item 时保留 --item，新建 worktree 时用 --name 指定简短且有含义的英文名。跟进同一任务时优先复用 Worker，用 --subject 说明具体目标。</code> | 保留 Item 关联，指定工作区短名，跟进时复用 Worker。 |
| 43 | <code>- worker_done 的主题概括实际结果。汇总时列出 Worker 标题、工作区、任务 ID 和结果。</code> | 要求 Worker 完工和主 Bot 汇总时描述实际结果。 |
| 45 | <code>'''</code> | 结束内嵌的 Bot 提示词，保留段后空行。 |

<a id="L48"></a>

## 文件和 Bot 备份

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 48 | <code>def now():</code> | 统一生成带本地时区的时间字符串。 |
| 49 | <code>return datetime.now().astimezone().isoformat(timespec='seconds')</code> | 将当前时间序列化到秒，便于比对两次同步。 |
| 52 | <code>def save(path, data):</code> | 把 Python 数据结构保存为 JSON 文件。 |
| 53 | <code>replace_file(path, json.dumps(data, ensure_ascii=False, indent=2).encode('utf-8'))</code> | 保留中文并缩进，编码成 UTF-8 交给安全替换函数。 |
| 56 | <code>def replace_file(path, content, mode=0o600):</code> | 写二进制文件，默认仅文件所有者可读写。 |
| 57 | <code>path.parent.mkdir(parents=True, exist_ok=True)</code> | 准备目标的上级目录。 |
| 58 | <code>with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:</code> | 在同一文件系统创建临时文件，关闭后保留供替换。 |
| 59 | <code>handle.write(content)</code> | 写入全部字节。 |
| 60 | <code>handle.flush()</code> | 把 Python 缓冲交给操作系统。 |
| 61 | <code>os.fchmod(handle.fileno(), mode)</code> | 按目标用途设置权限，如脚本可执行。 |
| 62 | <code>os.fsync(handle.fileno())</code> | 请求系统把文件内容刷到磁盘。 |
| 63 | <code>os.replace(handle.name, path)</code> | 用写好的临时文件原子替换目标，避免读到半份 JSON。 |
| 66 | <code>def add_bot_rules():</code> | 向现有本地 Bot 安装派工命名约定。 |
| 67 | <code>for path in sorted((HOME / '.orca/bots').glob('*/SOUL.md')):</code> | 按目录名遍历各 Bot 的 SOUL.md。 |
| 68 | <code>if path.is_symlink() or path.parent.is_symlink() or not path.with_name('bot.json').is_file():</code> | 识别符号链接及缺少 bot.json 的目录。 |
| 69 | <code>continue</code> | 跳过这些非标准目标。 |
| 70 | <code>source = path.read_bytes()</code> | 保留原始字节，供备份和并发校验使用。 |
| 71 | <code>text = source.decode('utf-8')</code> | 按 UTF-8 解码 Bot 的原文。 |
| 72 | <code>if BOT_HEADING in text:</code> | 检查命名段落是否已存在。 |
| 73 | <code>continue</code> | 重复安装时跳过已处理的文件。 |
| 74 | <code>newline = '&#92;r&#92;n' if '&#92;r&#92;n' in text else '&#92;n'</code> | 检测 CRLF 与 LF 两种换行风格。 |
| 75 | <code>insert = BOT_TEXT.replace('&#92;n', newline)</code> | 让新增段落沿用原文件的换行。 |
| 76 | <code>marker = re.search(r'^## Never&#92;s*$', text, re.M)</code> | 定位独立的二级标题 Never。 |
| 77 | <code>if marker:</code> | 若找到了行为边界章节，选择在它前面插入。 |
| 78 | <code>updated = text[:marker.start()] + insert + text[marker.start():]</code> | 拼接原文前半段、命名规范和包含 Never 的后半段。 |
| 79 | <code>else:</code> | 处理没有 Never 标题的文件。 |
| 80 | <code>updated = text + newline * 2 + insert</code> | 另起一段追加到末尾。 |
| 81 | <code>backup = DATA / 'backups/bots' / path.parent.name / f'{time.time_ns()}.md'</code> | 按 Bot 目录与当前时间生成唯一备份路径。 |
| 82 | <code>replace_file(backup, source)</code> | 先原样保存旧版 SOUL.md。 |
| 83 | <code>if path.read_bytes() != source:</code> | 重读源文件，检查备份期间是否有编辑。 |
| 84 | <code>raise RuntimeError(f'{path} 刚被其他程序修改，请重试')</code> | 遇到变化就中断，提示稍后重试。 |
| 85 | <code>replace_file(path, updated.encode('utf-8'), path.stat().st_mode &amp; 0o777)</code> | 把新内容写回并沿用原文件的读写执行位。 |
| 86 | <code>print(f'已更新 {path.parent.name}，原始文件备份在 {backup}')</code> | 输出更新的 Bot 名称和可用于恢复的路径。 |

<a id="L89"></a>

## 登录服务

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 89 | <code>def launch_spec():</code> | 构造 macOS 登录后运行的后台任务。 |
| 90 | <code>cli = shutil.which('codex')</code> | 查找命令行 Codex 安装位置。 |
| 91 | <code>path = ['/usr/bin', '/bin', '/usr/sbin', '/sbin', str(LINK.parent)]</code> | 准备 launchd 进程的基础 PATH。 |
| 92 | <code>if cli:</code> | 如果 shell 能定位 Codex，补充其目录。 |
| 93 | <code>path.insert(0, str(Path(cli).parent))</code> | 将 CLI 所在目录置于搜索路径最前面。 |
| 94 | <code>return {</code> | 开始组装 launchctl 使用的属性字典。 |
| 95 | <code>'Label': LABEL,</code> | 注册固定服务名。 |
| 96 | <code>'ProgramArguments': [sys.executable, '-I', str(ENTRY), 'scheduled'],</code> | 固定当前 Python 路径，用隔离模式执行 scheduled。 |
| 97 | <code>'EnvironmentVariables': {'PATH': ':'.join(path)},</code> | 把搜索路径作为服务环境变量传入。 |
| 98 | <code>'RunAtLoad': True,</code> | 服务加载时立即运行一次。 |
| 99 | <code>'StartInterval': 60,</code> | 请求 launchd 每隔 60 秒触发一次。 |
| 100 | <code>'ProcessType': 'Background',</code> | 将该任务归为后台进程。 |
| 101 | <code>'WorkingDirectory': str(DATA),</code> | 让服务在整理器数据目录运行。 |
| 102 | <code>'StandardErrorPath': str(DATA / 'launch-errors.log'),</code> | 单独保存进程级标准错误。 |
| 103 | <code>}</code> | 返回完整的启动配置。 |
| 106 | <code>def service_loaded():</code> | 查询当前用户会话中服务的加载状态。 |
| 107 | <code>service = f'gui/{os.getuid()}/{LABEL}'</code> | 由图形登录域、UID 和标签拼出服务名。 |
| 108 | <code>return subprocess.run(['/bin/launchctl', 'print', service], capture_output=True).returncode == 0</code> | 只检查 launchctl print 的退出值，成功表示已加载。 |
| 111 | <code>def check_install_paths():</code> | 在安装或卸载前验证要改动的路径。 |
| 112 | <code>if os.path.lexists(LINK) and (not LINK.is_symlink() or LINK.resolve() != ENTRY):</code> | 即使是断开的软链接也检查，确认入口确实指向本程序。 |
| 113 | <code>raise RuntimeError(f'已有其他程序使用 {LINK}')</code> | 入口被占用时退出并给出冲突位置。 |
| 114 | <code>if ENTRY.is_symlink() or AGENT.is_symlink():</code> | 检查脚本或启动配置是否为软链接。 |
| 115 | <code>raise RuntimeError('安装目标是符号链接，请检查路径')</code> | 拒绝沿链接改到其他文件。 |
| 116 | <code>if ENTRY.exists() and LABEL.encode() not in ENTRY.read_bytes():</code> | 通过服务标签判断已有脚本是否属于本工具。 |
| 117 | <code>raise RuntimeError(f'发现无关文件 {ENTRY}')</code> | 同名文件缺少标签时停止。 |
| 118 | <code>if AGENT.exists():</code> | 若存在同名启动项，读取它进行核验。 |
| 119 | <code>spec = plistlib.loads(AGENT.read_bytes())</code> | 把 plist 解码为 Python 字典。 |
| 120 | <code>if spec.get('Label') != LABEL or str(ENTRY) not in spec.get('ProgramArguments', []):</code> | 同时核对服务标签以及启动命令里是否包含本脚本。 |
| 121 | <code>raise RuntimeError(f'已有其他服务使用 {AGENT}')</code> | 若配置属于其他服务，保留原文件并退出。 |

<a id="L124"></a>

## 安装与卸载

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 124 | <code>def install(auto, bots):</code> | 执行安装或原地升级，接收后台和 Bot 规则开关。 |
| 125 | <code>check_install_paths()</code> | 先核验命令、脚本及启动项归属。 |
| 126 | <code>if auto and not (BUNDLED.is_file() or shutil.which('codex')):</code> | 自动模式要求内置或 PATH 中至少存在一个 Codex CLI。 |
| 127 | <code>raise RuntimeError('自动模式需要可用的 Codex CLI')</code> | 缺少 CLI 时说明自动整理的依赖。 |
| 128 | <code>if not RULES.exists():</code> | 判断这是首次生成配置还是沿用已有设置。 |
| 129 | <code>save(RULES, DEFAULT_RULES)</code> | 首次写入默认规则。 |
| 130 | <code>replace_file(ENTRY, Path(__file__).read_bytes(), 0o700)</code> | 复制当前脚本到固定位置，设置为所有者可执行。 |
| 131 | <code>LINK.parent.mkdir(parents=True, exist_ok=True)</code> | 创建本地命令目录。 |
| 132 | <code>if not LINK.is_symlink():</code> | 检查是否需要新建入口。 |
| 133 | <code>LINK.symlink_to(ENTRY)</code> | 将 orca-codex 软链接到脚本。 |
| 134 | <code>print(f'已安装 {LINK}，运行 {LINK} preview 查看预览')</code> | 告知安装位置和预览命令。 |
| 135 | <code>if bots:</code> | 仅在选择 --bot-rules 时处理 Bot。 |
| 136 | <code>add_bot_rules()</code> | 调用备份和追加命名段落的流程。 |
| 137 | <code>if auto:</code> | 用户选择 --auto 时配置后台服务。 |
| 138 | <code>wanted = launch_spec()</code> | 构造期望的启动项内容。 |
| 139 | <code>live = service_loaded()</code> | 查询同名服务是否已经运行。 |
| 140 | <code>if live and not AGENT.exists():</code> | 识别已加载但缺少可核验配置的同名服务。 |
| 141 | <code>raise RuntimeError(f'已有同名服务 {LABEL}')</code> | 无法确认归属时中断注册。 |
| 142 | <code>if not live or plistlib.loads(AGENT.read_bytes()) != wanted:</code> | 仅服务未加载或配置变化时重载。 |
| 143 | <code>if live:</code> | 准备替换已加载的配置。 |
| 144 | <code>subprocess.run(['/bin/launchctl', 'bootout', f'gui/{os.getuid()}/{LABEL}'], check=True)</code> | 先卸下当前登录域中的旧实例，失败则报错。 |
| 145 | <code>replace_file(AGENT, plistlib.dumps(wanted))</code> | 把目标配置编码成 plist 并写入磁盘。 |
| 146 | <code>subprocess.run(['/bin/launchctl', 'bootstrap', f'gui/{os.getuid()}', str(AGENT)], check=True)</code> | 在本用户图形登录域注册服务。 |
| 147 | <code>print('已启用每分钟整理。当前处于暂停状态，请执行 resume 恢复。' if PAUSED.exists() else '已启用每分钟整理')</code> | 根据暂停标记给出实际运行状态和恢复命令。 |
| 150 | <code>def uninstall():</code> | 卸载命令入口、脚本和用户级启动项。 |
| 151 | <code>check_install_paths()</code> | 重新核验归属，防止误删同名文件。 |
| 152 | <code>if AGENT.exists() and service_loaded():</code> | 仅对已注册且配置存在的服务执行卸载。 |
| 153 | <code>subprocess.run(['/bin/launchctl', 'bootout', f'gui/{os.getuid()}/{LABEL}'], check=True)</code> | 通知 launchd 停止并注销这个任务。 |
| 154 | <code>AGENT.unlink(missing_ok=True)</code> | 删除 plist，允许此前已移除。 |
| 155 | <code>LINK.unlink(missing_ok=True)</code> | 移除命令软链接。 |
| 156 | <code>ENTRY.unlink(missing_ok=True)</code> | 移除安装副本。 |
| 157 | <code>print(f'已卸载程序与服务。配置、记录及 Bot 备份保存在 {DATA}。')</code> | 告诉用户规则、历史与备份存放在哪里。 |

<a id="L160"></a>

## 会话筛选

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 160 | <code>def readonly(path):</code> | 建立一个只读 SQLite 连接。 |
| 161 | <code>return sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=3)</code> | 把文件路径转为 URI，指定只读模式和 3 秒锁等待。 |
| 164 | <code>def open_index():</code> | 寻找最新版本的 Codex 本机索引。 |
| 165 | <code>versions = [p for p in CODEX.glob('state_*.sqlite') if p.stem[6:].isdigit()]</code> | 筛选 state_数字.sqlite，排除无效版本后缀。 |
| 166 | <code>if not versions:</code> | 检查当前目录有没有匹配的索引。 |
| 167 | <code>raise RuntimeError('找不到 Codex 本地会话索引')</code> | 缺失时返回可读错误。 |
| 168 | <code>db = readonly(max(versions, key=lambda p: int(p.stem[6:])))</code> | 按数字版本取最大值，用只读连接打开。 |
| 169 | <code>db.row_factory = sqlite3.Row</code> | 允许用字段名读取结果列。 |
| 170 | <code>return db</code> | 将连接交给上层，由调用处负责关闭。 |
| 173 | <code>ELIGIBLE = """originator = 'orca_desktop' AND archived = 0 AND is_pinned = 0</code> | 限制来源为 Orca 桌面端，排除归档和置顶会话。 |
| 174 | <code>AND attached_thread_parent_id IS NULL AND agent_path IS NULL</code> | 排除附属会话和带 Agent 路径的线程。 |
| 175 | <code>AND NOT EXISTS (SELECT 1 FROM thread_spawn_edges WHERE child_thread_id = threads.id)"""</code> | 用生成关系表再次过滤 Codex 原生子线程。 |
| 178 | <code>def candidates(db, done, thread_id):</code> | 按已处理记录和可选线程 ID 选取本轮候选。 |
| 179 | <code>rows = db.execute(f'''SELECT id,created_at FROM threads WHERE {ELIGIBLE}</code> | 只取符合条件的会话 ID 与创建时间。 |
| 180 | <code>ORDER BY created_at, id''').fetchall()</code> | 按创建时间再按 ID 排好，确保处理顺序稳定。 |
| 181 | <code>return [r['id'] for r in rows if r['id'] not in done</code> | 过滤此前已完成的 ID。 |
| 182 | <code>and (not thread_id or r['id'] == thread_id) and time.time() - r['created_at'] &gt;= 15]</code> | 应用 --thread 范围，并留出 15 秒供新会话初始化。 |
| 185 | <code>def snapshot(db, tid):</code> | 重读一条会话的最新索引信息。 |
| 186 | <code>return db.execute(f'''SELECT id, name, thread_section_id, project_id, cwd, created_at,</code> | 查询原名、所属分区、项目、工作目录和时间。 |
| 187 | <code>COALESCE(NULLIF(first_user_message,''),preview) AS prompt</code> | 取首条用户消息，空值或空串则使用预览作为命名依据。 |
| 188 | <code>FROM threads WHERE id=? AND {ELIGIBLE}''', (tid,)).fetchone()</code> | 绑定目标 ID，并在读时再次检查资格。 |
| 191 | <code>def timeout(*_):</code> | 注册供系统定时信号调用的异常处理器。 |
| 192 | <code>raise TimeoutError('Codex 接口超时')</code> | 接口等待过久时抛出超时，终止本轮调用。 |

<a id="L195"></a>

## 服务握手与通信

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 195 | <code>class AppServer:</code> | 封装 Codex App Server 的启动、请求、分页和清理。 |
| 196 | <code>def __init__(self):</code> | 初始化一个独立的本地服务子进程。 |
| 197 | <code>cli = str(BUNDLED) if BUNDLED.exists() else shutil.which('codex')</code> | 优先使用桌面内置程序，找不到时搜索 PATH。 |
| 198 | <code>if not cli:</code> | 检查解析后的可执行路径。 |
| 199 | <code>raise RuntimeError('找不到 Codex CLI')</code> | 缺少启动程序时报告依赖。 |
| 200 | <code>self.seq = 0</code> | 初始化递增请求号。 |
| 201 | <code>self.proc = subprocess.Popen([cli, 'app-server', '--stdio'], stdin=subprocess.PIPE,</code> | 以标准输入输出协议启动本地 App Server。 |
| 202 | <code>stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,</code> | 接收标准输出作为协议数据，丢弃子进程标准错误。 |
| 203 | <code>encoding='utf-8')</code> | 以 UTF-8 文本模式处理消息。 |
| 205 | <code>def initialize(self):</code> | 与新启动的服务协商协议。 |
| 206 | <code>result = self.call('initialize', {</code> | 发送 initialize 请求并等待服务信息。 |
| 207 | <code>'clientInfo': {'name': 'orca_codex_organizer', 'version': VERSION},</code> | 向服务声明整理器名称和程序版本。 |
| 208 | <code>'capabilities': {'experimentalApi': True, 'requestAttestation': False},</code> | 启用分区所需的实验接口并设置握手选项。 |
| 209 | <code>})</code> | 得到服务返回的初始化结果。 |
| 210 | <code>if Path(result['codexHome']).resolve() != CODEX.resolve():</code> | 把服务使用的 Codex 根目录与查询索引的根目录作真实路径比较。 |
| 211 | <code>raise RuntimeError('Codex 服务和索引路径不一致')</code> | 发现路径不一致就退出，避免跨目录误改。 |
| 212 | <code>self.send({'method': 'initialized', 'params': {}})</code> | 通知服务客户端已初始化完成。 |
| 214 | <code>def close(self):</code> | 有序结束这次 App Server 会话。 |
| 215 | <code>with contextlib.suppress(BrokenPipeError):</code> | 兼容已提前断开的写入管道。 |
| 216 | <code>self.proc.stdin.close()</code> | 关闭输入端，让服务收到文件结束信号。 |
| 217 | <code>try:</code> | 先尝试等待服务自行结束。 |
| 218 | <code>self.proc.wait(timeout=2)</code> | 给正常退出留两秒。 |
| 219 | <code>except subprocess.TimeoutExpired:</code> | 处理超时仍未退出的进程。 |
| 220 | <code>self.proc.terminate()</code> | 向本工具启动的子进程发送终止信号。 |
| 221 | <code>self.proc.wait(timeout=3)</code> | 再等最多三秒回收进程。 |
| 222 | <code>self.proc.stdout.close()</code> | 关闭剩余输出管道。 |
| 224 | <code>def send(self, message):</code> | 发送单条协议消息。 |
| 225 | <code>self.proc.stdin.write(json.dumps(message) + '&#92;n')</code> | 编码成单行 JSON，换行符标记这条消息结束。 |
| 226 | <code>self.proc.stdin.flush()</code> | 立即刷新输入管道，避免请求滞留在缓冲区。 |
| 228 | <code>def call(self, method, params):</code> | 发送带 ID 的请求并等待匹配响应。 |
| 229 | <code>self.seq += 1</code> | 为这次调用分配独立序号。 |
| 230 | <code>signal.alarm(18)</code> | 启动 18 秒的单次请求超时。 |
| 231 | <code>try:</code> | 确保无论响应结果如何都会取消闹钟。 |
| 232 | <code>self.send({'id': self.seq, 'method': method, 'params': params})</code> | 发送 ID、接口名和参数。 |
| 233 | <code>for line in self.proc.stdout:</code> | 逐行消费服务消息。 |
| 234 | <code>msg = json.loads(line)</code> | 把 JSON 文本解码为对象。 |
| 235 | <code>if msg.get('id') != self.seq or 'method' in msg:</code> | 识别其他请求的响应和服务发来的通知或请求。 |
| 236 | <code>continue</code> | 继续等当前请求的结果。 |
| 237 | <code>if 'error' in msg:</code> | 检查响应是否携带服务端错误。 |
| 238 | <code>raise RuntimeError(f"{method} {msg['error']['code']} {msg['error']['message'][:180]}")</code> | 保留接口名、错误码和前 180 个字符用于定位。 |
| 239 | <code>return msg['result']</code> | 成功时只把结果载荷交给调用者。 |
| 240 | <code>raise RuntimeError(f'{method} 连接提前结束')</code> | 连接先于响应结束时给出错误。 |
| 241 | <code>finally:</code> | 进入必定执行的清理段。 |
| 242 | <code>signal.alarm(0)</code> | 取消超时信号，避免影响下一步。 |
| 244 | <code>def pages(self, method, **params):</code> | 让调用方像遍历列表一样读取分页接口。 |
| 245 | <code>cursor = None</code> | 第一页没有游标。 |
| 246 | <code>while True:</code> | 循环请求直到没有下一页。 |
| 247 | <code>page = self.call(method, dict(params, limit=100, cursor=cursor))</code> | 每次携带原筛选条件、当前游标和 100 条上限。 |
| 248 | <code>yield from page['data']</code> | 逐项返回本页数据。 |
| 249 | <code>cursor = page.get('nextCursor')</code> | 读取服务提供的后续游标。 |
| 250 | <code>if not cursor:</code> | 识别最后一页。 |
| 251 | <code>return</code> | 结束分页迭代。 |
| 253 | <code>def visible(self, ids):</code> | 向服务复核候选对当前账号是否可见。 |
| 254 | <code>for start in range(0, len(ids), 100):</code> | 每批最多发送 100 个 ID。 |
| 255 | <code>batch = ids[start:start + 100]</code> | 切下当前批次。 |
| 256 | <code>rows = self.pages('thread/list', currentAccountOnly=True, useStateDbOnly=True,</code> | 请求当前账号的本地索引结果。 |
| 257 | <code>includedThreadIds=batch, archived=False, modelProviders=[])</code> | 只查询指定 ID，排除归档，允许所有模型提供商。 |
| 258 | <code>allowed = {r['id'] for r in rows if r.get('originator') == 'orca_desktop'}</code> | 从返回值再次筛选 Orca 桌面端会话。 |
| 259 | <code>yield from (tid for tid in batch if tid in allowed)</code> | 按原顺序返回通过复核的 ID。 |
| 261 | <code>def read(self, tid):</code> | 读取指定会话的实时元数据。 |
| 262 | <code>return self.call('thread/read', {'threadId': tid, 'includeTurns': False})['thread']</code> | 调用 thread/read，关闭完整轮次加载。 |

<a id="L265"></a>

## 标题提取

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 265 | <code>def clean(text, size=30):</code> | 把文本精简为侧栏可用的短标题，默认上限 30 字符。 |
| 266 | <code>text = re.sub(r'&#92;s+', ' ', text).strip(' #*&#92;x60，。:：-')</code> | 合并空白，去掉首尾 Markdown 和常见标点。 |
| 267 | <code>if len(text) &lt;= size:</code> | 检查长度是否已符合要求。 |
| 268 | <code>return text</code> | 合规时直接返回。 |
| 269 | <code>return text[:size-1].rstrip(' ·，。:：-') + '…'</code> | 为省略号留出一位，并去掉截断处悬空的分隔符。 |
| 272 | <code>def task_title(prompt):</code> | 尝试从 Orca 任务表恢复更准确的标题。 |
| 273 | <code># Match the Orca dispatch header, never an ID quoted later in the task body.</code> | 说明仅匹配派工头部，避免把正文提到的其他任务当作当前任务。 |
| 274 | <code>task = re.search(r'^Your task ID is: (task_[a-zA-Z0-9_-]+)&#92;s*$', prompt[:800], re.M)</code> | 在前 800 字符中按整行格式提取 task_ 开头的 ID。 |
| 275 | <code>if not task or not ORCA_TASKS.exists():</code> | 检查是否有合法标识与可读数据源。 |
| 276 | <code>return ''</code> | 无法查询时交给正文提取逻辑。 |
| 277 | <code>try:</code> | 在可回退的查询范围内读取 Orca。 |
| 278 | <code>with contextlib.closing(readonly(ORCA_TASKS)) as db:</code> | 短暂打开编排库，离开时自动关闭。 |
| 279 | <code>row = db.execute('''SELECT t.task_title, t.spec, r.objective,</code> | 取任务标题、派工说明和本轮总目标。 |
| 280 | <code>(SELECT count(*) FROM tasks s WHERE s.run_id=t.run_id</code> | 计算同轮任务的重名次数。 |
| 281 | <code>AND s.task_title=t.task_title) AS copies</code> | 限于与当前标题相同的记录，计数别名为 copies。 |
| 282 | <code>FROM tasks t JOIN runs r ON r.id=t.run_id WHERE t.id=?''',</code> | 用 run_id 关联总目标，用占位符锁定任务。 |
| 283 | <code>(task[1],)).fetchone()</code> | 绑定派工头中解析出的 ID 并取一行。 |
| 284 | <code>except sqlite3.Error:</code> | 捕获索引不可读或表结构不兼容的情况。 |
| 285 | <code>return ''</code> | 查询失败时使用候选正文。 |
| 286 | <code>if not row or not row[0] or row[3] &gt; 1:</code> | 排除缺记录、空标题和同轮多个 Worker 共用的标题。 |
| 287 | <code>return ''</code> | 告诉上层此标题缺少区分度。 |
| 288 | <code>title, body, objective, _ = row</code> | 拆出标题、任务说明和总目标。 |
| 289 | <code>if title == objective and title not in (body or '') and title.count('·') &lt; 2:</code> | 检测疑似直接继承总目标且正文未确认的非三段式名称。 |
| 290 | <code>return ''</code> | 这种情况下优先回到任务说明。 |
| 291 | <code>return title.strip()</code> | 返回清理首尾空白的独立任务名。 |
| 294 | <code>def first_subject(text):</code> | 从一段消息中提取可用的首个主题。 |
| 295 | <code>for line in text.splitlines():</code> | 按原始换行顺序查找。 |
| 296 | <code>line = line.strip().lstrip('#* ').strip()</code> | 去除空白、标题井号和星号。 |
| 297 | <code>if not line or line.startswith(('[Orca', '&lt;environment', 'Placement:', '===', '---')):</code> | 判断是否为空行、系统包装、定位说明或分隔符。 |
| 298 | <code>continue</code> | 跳过这类元信息。 |
| 299 | <code>if line.startswith(('/', '~/', 'http:', 'https:', 'data:', '&lt;', 'You are working inside Orca')):</code> | 识别文件路径、网址、标签和通用 Worker 开场白。 |
| 300 | <code>continue</code> | 避开这些不适合作标题的行。 |
| 301 | <code>line = re.sub(r'^(任务标题&#124;标题&#124;Title&#124;Task)&#92;s*[:：]&#92;s*', '', line, flags=re.I)</code> | 去掉中英文标题字段名及冒号。 |
| 302 | <code>line = re.sub(r'^(?:帮我&#124;请你&#124;请)&#92;s*', '', line)</code> | 去掉开头的礼貌请求短语。 |
| 303 | <code>return re.split(r'[。！？&#92;n]&#124;（写设计&#124;——', line, 1)[0].strip()</code> | 取第一句话，在句末标点或指定补充说明处截断。 |
| 304 | <code>return ''</code> | 全文都缺有效主题时返回空串。 |
| 307 | <code>def project_of(cwd):</code> | 根据工作目录推断项目名。 |
| 308 | <code>path = Path(cwd)</code> | 将目录文本标准化为路径对象。 |
| 309 | <code>for root in (HOME / 'orca/workspaces', HOME / 'orca/projects'):</code> | 依次检查 Orca 的工作区和项目根目录。 |
| 310 | <code>if path.is_relative_to(root) and path != root:</code> | 只提取位于根目录之下的子路径。 |
| 311 | <code>return path.relative_to(root).parts[0]</code> | 取第一级目录，多个 worktree 因而归入同一项目。 |
| 312 | <code>if path == HOME or path.name.startswith('.'):</code> | 检测用户主目录或隐藏目录。 |
| 313 | <code>return ''</code> | 这种路径省去项目前缀。 |
| 314 | <code>return path.name</code> | 其余路径以最后一级目录作为项目名。 |

<a id="L317"></a>

## 生成整理建议

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 317 | <code>def suggest(row, rules):</code> | 结合当前元数据与本机规则提出标题和分区建议。 |
| 318 | <code>prompt = (row['prompt'] or '').strip()</code> | 读取提示词并清理首尾空白，空值按空串处理。 |
| 319 | <code>name = row['name'] or ''</code> | 规范化会话现有名称。 |
| 320 | <code>cwd = Path(row['cwd'])</code> | 取工作目录用于区分 Bot 和项目。 |
| 321 | <code>default = rules.get('default_sections', {})</code> | 载入旧版默认分区规则，兼容精简配置。 |
| 322 | <code>bot = cwd.name.casefold() if cwd.parent == HOME / '.orca/bots' else ''</code> | 工作目录正好是 Bot 目录时，用小写目录名作为规则键。 |
| 323 | <code>bot_name = rules['bot_names'].get(bot, cwd.name)</code> | 从配置取显示名，缺失时使用原目录名。 |
| 324 | <code>bot_group = rules.get('bot_sections', {}).get(bot, default.get('bot', 'Orca'))</code> | 优先采用按 Bot 的分区配置，再取默认值。 |
| 325 | <code>automated = prompt.startswith('[Orca sent this automation run')</code> | 通过 Orca 专用前缀识别自动运行。 |
| 326 | <code>main = bot and prompt.startswith('[Orca: you are in your first run')</code> | 识别 Bot 首次启动时生成的主会话。 |
| 327 | <code>worker = prompt.startswith('You are working inside Orca,') and 'dispatched worker' in prompt[:220]</code> | 同时核对派工开头与前 220 字符里的 Worker 标记。 |
| 328 | <code>if not prompt and not name:</code> | 检查初始化数据是否仍为空。 |
| 329 | <code>return None</code> | 暂缓处理，后续扫描还可再次尝试。 |
| 330 | <code>override = rules['history'].get(row['id'], {})</code> | 查找针对这个历史会话的专用规则。 |
| 331 | <code>project = '' if bot else project_of(cwd)</code> | 对普通目录推断项目，Bot 目录单独处理。 |
| 332 | <code>if project.casefold() in ('home', 'workspaces', 'projects', 'pinned'):</code> | 识别 Home、Workspaces 等通用容器名。 |
| 333 | <code>project = ''</code> | 清除没有区分度的项目前缀。 |
| 334 | <code>if automated:</code> | 自动任务走专门的命名路径。 |
| 335 | <code>section = default.get('automation', 'Automations')</code> | 取得自动化默认分区。 |
| 336 | <code>subject = first_subject(prompt) or '定时任务'</code> | 提取自动任务主题，缺失时用定时任务。 |
| 337 | <code>title = clean(f'{bot_name} · {subject}')</code> | 组合 Bot 名与自动任务主题并限制长度。 |
| 338 | <code>elif main:</code> | 处理首次运行的主 Bot。 |
| 339 | <code>section = bot_group</code> | 取 Bot 的分区建议。 |
| 340 | <code>title = clean(f'{bot_name} · 主协调器')</code> | 用显示名加主协调器作为基础标题。 |
| 341 | <code>else:</code> | 进入普通会话和 Worker 的共用逻辑。 |
| 342 | <code>subject = first_subject(prompt)</code> | 先从消息中寻找简短主题。 |
| 343 | <code>if worker:</code> | 对自动派出的 Worker 使用专门规则。 |
| 344 | <code>marker = re.search(r'^=== TASK ===&#92;s*$', prompt, re.M)</code> | 在完整消息里定位独立的 === TASK === 行。 |
| 345 | <code>body = first_subject(prompt[marker.end():]) if marker else ''</code> | 仅从分隔行后面的实际指令提取第一条主题。 |
| 346 | <code>label = task_title(prompt)</code> | 另从编排数据库获取独立任务标题。 |
| 347 | <code>subject = body if body.count('·') &gt;= 2 else label or body</code> | 三段式正文标题优先，其次是可靠的任务表标题，最后是普通正文。 |
| 348 | <code>if not subject:</code> | 检查两种来源是否都没有有效主题。 |
| 349 | <code>subject = cwd.name</code> | 暂用具体工作区名区分 Worker。 |
| 350 | <code>if project:</code> | 有明确项目时按项目寻找旧版分区。 |
| 351 | <code>section = rules.get('project_sections', {}).get(project.casefold(), clean(project, 40))</code> | 查项目映射，缺失时将项目名裁到 40 字符作为分区。 |
| 352 | <code>else:</code> | 处理无法推断项目的情况。 |
| 353 | <code>section = bot_group if bot else default.get('misc', 'Orca')</code> | 有 Bot 则沿用 Bot 分区，否则用杂项分区。 |
| 354 | <code>if not subject:</code> | 当主题仍为空时启用时间兜底。 |
| 355 | <code>subject = datetime.fromtimestamp(row['created_at']).strftime('会话 %m-%d %H:%M')</code> | 将创建时间格式化为月日和时分。 |
| 356 | <code>prefix = bot_name if bot else project</code> | 优先选 Bot 显示名，否则使用项目名。 |
| 357 | <code>if prefix and subject.count('·') &lt; 2 and not subject.casefold().startswith(prefix.casefold()):</code> | 检查标题是否需要补前缀，防止重复项目和三段式名称。 |
| 358 | <code>subject = f'{prefix} · {subject}'</code> | 在主题前加上名称及居中分隔符。 |
| 359 | <code>title = clean(subject)</code> | 统一压缩为可读短标题。 |
| 360 | <code>title = override.get('title', title)</code> | 允许历史规则替换推断出的标题。 |
| 361 | <code>if 'sections' in rules:</code> | 判断配置是否启用紧凑双分区。 |
| 362 | <code>key = 'automation' if automated else 'orca'</code> | 自动任务与其他会话分别选择规则键。 |
| 363 | <code>section = rules['sections'].get(key, DEFAULT_RULES['sections'][key])</code> | 读取对应分区名，缺失时用内置默认名称。 |
| 364 | <code>else:</code> | 旧版按项目配置走历史覆盖分支。 |
| 365 | <code>section = override.get('section', section)</code> | 允许历史记录单独指定分区。 |
| 366 | <code>if name.strip() and not (main and name == 'Home'):</code> | 保护已有非空名称，仅首次主 Bot 的默认 Home 是例外。 |
| 367 | <code>title = None</code> | 用空建议表示跳过改名。 |
| 368 | <code>if row['thread_section_id'] or row['project_id']:</code> | 检测用户是否已将它放入分区或项目。 |
| 369 | <code>section = None</code> | 跳过移动，保留已有归属。 |
| 370 | <code>return title, section</code> | 把两个独立建议交给执行阶段。 |

<a id="L373"></a>

## 复核与分区匹配

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 373 | <code>def checked_row(db, server, tid):</code> | 在改动前后核对服务与只读索引。 |
| 374 | <code>live = server.read(tid)</code> | 读取正在使用的会话元数据。 |
| 375 | <code>row = snapshot(db, tid)</code> | 重读这一刻的本机索引。 |
| 376 | <code>if not row or live.get('originator') != 'orca_desktop' or live['id'] != tid:</code> | 验证记录存在、来源仍是 Orca 且 ID 精确相符。 |
| 377 | <code>return None</code> | 不合条件的会话退出本次操作。 |
| 378 | <code>if live.get('parentThreadId') or live.get('attachedToThreadId') or live.get('ephemeral'):</code> | 过滤原生子线程、附属会话和临时会话。 |
| 379 | <code>return None</code> | 这些线程交由宿主管理。 |
| 380 | <code>live_section = (live.get('section') or {}).get('id')</code> | 从可能为空的分区对象中取 ID。 |
| 381 | <code>if (live.get('name') or '') != (row['name'] or '') or live_section != row['thread_section_id']:</code> | 对比服务和索引看到的标题与分区。 |
| 382 | <code>raise RuntimeError('会话信息正在变化，稍后重试')</code> | 发现两端尚未一致，停止本次写入并等待重试。 |
| 383 | <code>return row</code> | 返回已复核的当前行。 |
| 386 | <code>def section_id(server, sections, state, name):</code> | 根据可读名称取得或创建 Codex 分区。 |
| 387 | <code>key = name.casefold()</code> | 将名称转为忽略大小写的匹配键。 |
| 388 | <code>if not key or key == 'pinned':</code> | 排除空名称及系统保留的 Pinned。 |
| 389 | <code>raise ValueError('分区名称无效')</code> | 配置无效时给出明确错误。 |
| 390 | <code>known = state['sections'].get(key)</code> | 查询上次使用的分区 ID。 |
| 391 | <code>matches = [sid for sid, label in sections.items() if label.casefold() == key]</code> | 从当前服务返回的分区中找出所有同名项。 |
| 392 | <code>if known in matches:</code> | 确认缓存 ID 仍属于同名分区。 |
| 393 | <code>return known</code> | 复用已验证的 ID。 |
| 394 | <code>if len(matches) &gt; 1:</code> | 检查是否有多个无法区分的同名分区。 |
| 395 | <code>raise RuntimeError(f'有多个同名分区 {name}，请在 rules.json 指定唯一名称')</code> | 提示指定唯一名字，避免猜测归属。 |
| 396 | <code>if matches:</code> | 若只有一个匹配则使用现成分区。 |
| 397 | <code>sid = matches[0]</code> | 取出唯一匹配的分区 ID。 |
| 398 | <code>else:</code> | 没有同名分区时准备新建。 |
| 399 | <code>new = server.call('threadSection/create', {'name': name})['section']</code> | 通过服务创建分区，取出返回对象。 |
| 400 | <code>sid = new['id']</code> | 保存服务刚生成的标识。 |
| 401 | <code>sections[sid] = new['name']</code> | 更新本轮缓存供后续任务共享。 |
| 402 | <code>state['sections'][key] = sid</code> | 将名称到 ID 的对应记录到整理状态。 |
| 403 | <code>return sid</code> | 返回用于移动会话的目标 ID。 |

<a id="L406"></a>

## 写入与中断恢复

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 406 | <code>def process(db, server, state, sections, rules, tid, apply, quiet):</code> | 处理单条会话，支持预览、执行、重试和静默模式。 |
| 407 | <code>row = checked_row(db, server, tid)</code> | 获取经过双重核对的会话。 |
| 408 | <code>if not row:</code> | 检查线程是否失去处理资格。 |
| 409 | <code>return</code> | 本轮跳过失效的候选。 |
| 410 | <code>record = state['threads'].get(tid)</code> | 取这条线程之前的执行记录。 |
| 411 | <code>if record and record['done']:</code> | 防止把已完成的记录再次当新会话整理。 |
| 412 | <code>return</code> | 结束重复调用。 |
| 413 | <code>suggestion = suggest(row, rules)</code> | 根据最新会话状态和规则生成建议。 |
| 414 | <code>if suggestion is None:</code> | 判断初始化信息是否足够。 |
| 415 | <code>return</code> | 信息不足时留给下一轮。 |
| 416 | <code>title, section = suggestion</code> | 把改名和移动建议分开处理。 |
| 417 | <code>if not record:</code> | 首次处理时需要记录原状。 |
| 418 | <code>record = {'at': now(), 'before': {'name': row['name'], 'section': row['thread_section_id']},</code> | 保存开始时间、改动前的名称和分区。 |
| 419 | <code>'title': title, 'group': section, 'changes': [], 'done': False}</code> | 记录目标值、已执行的步骤和未完成标记。 |
| 420 | <code>elif record['group'] and row['thread_section_id'] != record.get('section', ''):</code> | 检查之前计划的移动是否尚未落到原目标。 |
| 421 | <code># An interrupted run may still point at a removed project section.</code> | 说明中断期间旧分区可能已被删除。 |
| 422 | <code>record = dict(record, group=section)</code> | 重试时采用重算的分区，保留已完成操作。 |
| 423 | <code>if not quiet:</code> | 交互式命令才输出单条信息。 |
| 424 | <code>print(tid, record['title'] or row['name'] or '保留原名', '→', record['group'] or '沿用现有位置')</code> | 列出线程 ID、目标标题和分区，保留项也给出说明。 |
| 425 | <code>if not apply:</code> | 在这里区分预览和执行。 |
| 426 | <code>return</code> | 预览到此返回，后续的会话写入只在执行模式进行。 |
| 427 | <code># Persist the proposed edit before either RPC. A retry compares each field again.</code> | 说明先持久化意图，重试时会逐字段复核。 |
| 428 | <code>state['threads'][tid] = record</code> | 将本次计划放进内存中的状态表。 |
| 429 | <code>save(STATE, state)</code> | 在首次写入服务之前记下恢复点。 |
| 430 | <code>title = record['title']</code> | 取首次确定的目标名称。 |
| 431 | <code>if title and 'name' not in record['changes']:</code> | 确认有改名建议且该步骤尚未完成。 |
| 432 | <code>row = checked_row(db, server, tid)</code> | 改名前再次获取最新会话状态。 |
| 433 | <code>if not row:</code> | 检查是否仍然可操作。 |
| 434 | <code>return</code> | 若线程已失效，留下恢复记录。 |
| 435 | <code>if row['name'] == record['before']['name']:</code> | 仅在当前名仍与操作前一致时执行改名。 |
| 436 | <code>server.call('thread/name/set', {'threadId': tid, 'name': title})</code> | 调用 thread/name/set 写入基础标题。 |
| 437 | <code>row = checked_row(db, server, tid)</code> | 重新从服务和索引读取刚改过的会话。 |
| 438 | <code>if not row or row['name'] != title:</code> | 检查实际名称是否等于目标值。 |
| 439 | <code>raise RuntimeError('标题回读失败')</code> | 改名无法验证时留下错误供重试。 |
| 440 | <code>if row['name'] == title:</code> | 判断本次或上次写入是否已成功。 |
| 441 | <code>record['changes'].append('name')</code> | 在变更记录中标记名称由工具写入。 |
| 442 | <code>save(STATE, state)</code> | 立即保存，移动失败时无需重复改名。 |
| 443 | <code>group = record['group']</code> | 取出计划中的目标分区名称。 |
| 444 | <code>if group and 'section' not in record['changes']:</code> | 仅执行尚未完成且有目标的分组步骤。 |
| 445 | <code>sid = section_id(server, sections, state, group)</code> | 定位或创建目标分区。 |
| 446 | <code>record['section'] = sid</code> | 记录本次选定的分区 ID。 |
| 447 | <code>save(STATE, state)</code> | 在实际移动前写入第二个恢复点。 |
| 448 | <code>row = checked_row(db, server, tid)</code> | 再次核验会话以防用户刚刚移动过它。 |
| 449 | <code>if not row:</code> | 检查线程是否仍可处理。 |
| 450 | <code>return</code> | 失效时中止本轮移动。 |
| 451 | <code>if not row['thread_section_id'] and not row['project_id']:</code> | 只有分区和项目都为空时才移动。 |
| 452 | <code>server.call('thread/section/move', {'threadId': tid, 'sectionId': sid})</code> | 通过 thread/section/move 关联现有会话与目标分区。 |
| 453 | <code>row = checked_row(db, server, tid)</code> | 重读服务和索引获取实际归属。 |
| 454 | <code>if not row or row['thread_section_id'] != sid:</code> | 确认实际分区与目标 ID 一致。 |
| 455 | <code>raise RuntimeError('分区回读失败')</code> | 移动无法验证时报告错误。 |
| 456 | <code>if row['thread_section_id'] == sid:</code> | 本轮或上次已移动到目标时确认结果。 |
| 457 | <code>record['changes'].append('section')</code> | 记录分组步骤完成。 |
| 458 | <code>record['done'] = True</code> | 标记这条会话已经执行完基础整理。 |
| 459 | <code>record['finished'] = now()</code> | 记下完成时刻。 |
| 460 | <code>save(STATE, state)</code> | 将最终记录写回状态文件。 |

<a id="L463"></a>

## 批量同步

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 463 | <code>def sync(state, apply, quiet, tid):</code> | 执行一轮预览或实际整理。 |
| 464 | <code>rules = json.loads(RULES.read_text()) if RULES.exists() else DEFAULT_RULES</code> | 优先读取用户规则，没有文件时用内置值。 |
| 465 | <code>done = {key for key, record in state['threads'].items() if record['done']}</code> | 汇总已完成线程，避免每分钟重复整理。 |
| 466 | <code>failures = []</code> | 初始化本轮错误清单。 |
| 467 | <code>with contextlib.closing(open_index()) as db:</code> | 打开只读索引并确保使用后关闭。 |
| 468 | <code>ids = candidates(db, done, tid)</code> | 取符合来源、时间和指定范围的候选。 |
| 469 | <code>if not ids:</code> | 检查是否有新会话。 |
| 470 | <code>return 0, failures</code> | 没有候选时直接返回零条，省去基础整理的服务调用。 |
| 471 | <code>with contextlib.closing(AppServer()) as server:</code> | 为有候选的轮次启动临时服务。 |
| 472 | <code>server.initialize()</code> | 完成协议握手与路径复核。 |
| 473 | <code>sections = {r['id']: r['name'] for r in server.pages('threadSection/list')}</code> | 预取已有分区名称，后续按 ID 复用。 |
| 474 | <code>visible = list(server.visible(ids))</code> | 把候选收窄到当前账号可见的 Orca 会话。 |
| 475 | <code>for key in visible:</code> | 依次处理每个确认过的 ID。 |
| 476 | <code>try:</code> | 隔离单个会话的处理错误。 |
| 477 | <code>process(db, server, state, sections, rules, key, apply, quiet)</code> | 传入规则、当前执行模式和共享分区缓存。 |
| 478 | <code>except (RuntimeError, ValueError, sqlite3.Error) as e:</code> | 捕获本条的服务错误、无效值和数据库错误。 |
| 479 | <code>failures.append(f'{key} {e}')</code> | 把线程 ID 和原因放入失败清单。 |
| 480 | <code>return len(visible), failures</code> | 返回可见候选数与失败原因，供报告或后台记录使用。 |

<a id="L483"></a>

## 派工状态

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 483 | <code># A terminal result is stronger evidence than worker_presence, which may still say working.</code> | 解释判定顺序，已结束派工可能仍有过时的工作中信号。 |
| 484 | <code>MARKS = {'已完成': '✓', '运行中': '▶', '待确认': '?', '失败': '!', '已停止': '–', '未知': '·'}</code> | 为完成、运行、等待、失败、停止、未知六种状态定义侧栏前缀。 |
| 485 | <code>SIDEBAR = DATA / 'sidebar-enabled'</code> | 用本地标志文件记录是否持续刷新侧栏。 |
| 486 | <code>TREE = DATA / 'tree.json'</code> | 定义供 Orca 面板读取的快照路径。 |
| 489 | <code>def task_state(row, activity):</code> | 把 Orca 的多种状态信号合并为一个中文值。 |
| 490 | <code>signals = {row['dispatch_state'], row['worker_state'], row['outcome']}</code> | 汇总派工状态、执行状态和任务结果。 |
| 491 | <code>if signals &amp; {'failed', 'error', 'failure'}:</code> | 先识别明确的失败信号。 |
| 492 | <code>return '失败'</code> | 将几种失败形式归并为失败。 |
| 493 | <code>if signals &amp; {'cancelled', 'canceled', 'stopped', 'abandoned', 'superseded'}:</code> | 识别取消、放弃、停止及被取代的派工。 |
| 494 | <code>return '已停止'</code> | 统一显示已停止。 |
| 495 | <code>if signals &amp; {'succeeded', 'completed'}:</code> | 检查成功结果或完成状态。 |
| 496 | <code>return '已完成'</code> | 以终态优先，忽略残留的工作中标记。 |
| 497 | <code>if row['waiting'] or activity in ('blocked', 'waiting', 'awaitingApproval'):</code> | 检查是否还有未关闭问题，或正在等待批准。 |
| 498 | <code>return '待确认'</code> | 把需要关注的 Worker 标为待确认。 |
| 499 | <code>if activity in ('running', 'working', 'active') or 'running' in signals:</code> | 检查最近一轮活动和派工是否仍在运行。 |
| 500 | <code>return '运行中'</code> | 有活动证据时标为运行中。 |
| 501 | <code>return '未知'</code> | 其余情况明确显示未知。 |
| 504 | <code>def dispatch_rows():</code> | 读取编排所需的派工、运行、任务及问题字段。 |
| 505 | <code>with contextlib.closing(readonly(ORCA_TASKS)) as db:</code> | 只读打开 Orca 编排数据库。 |
| 506 | <code>db.row_factory = sqlite3.Row</code> | 允许按 SQL 列名和别名访问结果。 |
| 507 | <code>return db.execute('''</code> | 开始执行跨表查询。 |
| 508 | <code>SELECT d.id, d.run_id, d.task_id, d.creator_dispatch_id AS parent,</code> | 读取派工、运行、任务标识及直接上级派工 ID。 |
| 509 | <code>r.coordinator_orca_session_id AS boss, d.assignee_orca_session_id AS worker,</code> | 取出主协调器和受派 Worker 的 Orca 会话 ID。 |
| 510 | <code>d.status AS dispatch_state, w.state AS worker_state,</code> | 同时保留派工和执行器两层状态。 |
| 511 | <code>CASE WHEN json_valid(t.result) AND t.status='completed' AND d.status='completed'</code> | 只在结果 JSON 有效且该任务与派工均完成时提取结果。 |
| 512 | <code>THEN json_extract(t.result,'$.outcome') END AS outcome,</code> | 从 JSON 读取 outcome，否则该列为空。 |
| 513 | <code>EXISTS(SELECT 1 FROM question_threads q WHERE q.dispatch_id=d.id</code> | 查找和本次派工关联的提问。 |
| 514 | <code>AND q.answered_at IS NULL AND q.closed_at IS NULL) AS waiting,</code> | 同时未答复、未关闭的问题才触发等待信号。 |
| 515 | <code>substr(t.spec,1,280) AS task, substr(r.objective,1,100) AS objective</code> | 限制任务说明和总目标的读取长度，作为名称的备用来源。 |
| 516 | <code>FROM dispatch_contexts d JOIN tasks t ON t.id=d.task_id</code> | 由派工记录关联对应任务。 |
| 517 | <code>JOIN runs r ON r.id=d.run_id LEFT JOIN worker_dispatches w ON w.dispatch_id=d.id</code> | 关联本轮主 Bot，允许具体执行器记录暂缺。 |
| 518 | <code>ORDER BY d.dispatched_at, d.id</code> | 按发派时间与 ID 给不同派工一个稳定次序。 |
| 519 | <code>''').fetchall()</code> | 取回所有匹配的行后关闭数据库。 |

<a id="L522"></a>

## 关联主从会话

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 522 | <code>def session_info(records, sid):</code> | 将 Orca 会话 ID 转换为最近的提供方会话 ID 与活动状态。 |
| 523 | <code>if not sid:</code> | 检测缺失的 Orca 会话标识。 |
| 524 | <code>return None, None</code> | 没有标识时返回两个空值。 |
| 525 | <code>found = records.execute('''SELECT json_extract(record_json,'$.providerHandleChain[#-1].handle.threadId'),</code> | 从最近一个提供方句柄中提取 threadId。 |
| 526 | <code>json_extract(record_json,'$.lastTurn.state')</code> | 读取最近一个对话轮次的状态。 |
| 527 | <code>FROM agent_session_records WHERE session_id=?''', (sid,)).fetchone()</code> | 按会话 ID 精确查询单行。 |
| 528 | <code>return found or (None, None)</code> | 没有记录时返回与正常情况相同结构的空结果。 |
| 531 | <code>def build_tree(db, known):</code> | 把已确认的 Codex 会话连接成按项目和运行分组的派工树。 |
| 532 | <code>domain = ORCA_TASKS.with_name('agent-session-domain.db')</code> | 定位与编排库同目录的会话映射库。 |
| 533 | <code>if not domain.exists() or not ORCA_TASKS.exists():</code> | 检查两份数据库是否都已存在。 |
| 534 | <code>return []</code> | 数据源缺失时显示空树。 |
| 535 | <code>rules = json.loads(RULES.read_text()) if RULES.exists() else DEFAULT_RULES</code> | 读取本机 Bot 的显示名规则。 |
| 536 | <code>groups = {}</code> | 创建以项目和运行 ID 为键的分组表。 |
| 537 | <code>with contextlib.closing(readonly(domain)) as records:</code> | 只读打开会话映射库。 |
| 538 | <code>for order, row in enumerate(dispatch_rows()):</code> | 为按时间排序的派工分配递增序号。 |
| 539 | <code>tid, activity = session_info(records, row['worker'])</code> | 找到 Worker 对应的线程和活动信号。 |
| 540 | <code>worker = snapshot(db, tid) if tid in known else None</code> | 只重新查询当前账号已识别的会话。 |
| 541 | <code>if not worker:</code> | 判定是否能确切关联该 Worker。 |
| 542 | <code>continue</code> | 无法核对的派工跳过。 |
| 543 | <code>boss, _ = session_info(records, row['boss'])</code> | 找到运行所属的主 Bot 会话。 |
| 544 | <code>owner = snapshot(db, boss) if boss in known else None</code> | 同样验证主 Bot 对当前账号可见。 |
| 545 | <code>project = project_of(worker['cwd']) or 'Orca'</code> | 根据 Worker 工作目录确定项目，无法推断时用 Orca。 |
| 546 | <code>name = Path(owner['cwd']).name if owner else '协调器'</code> | 从主 Bot 目录获取名称，未关联时使用协调器占位。 |
| 547 | <code>bot = rules['bot_names'].get(name.casefold(), name)</code> | 将目录名称替换为用户设置的 Bot 别名。 |
| 548 | <code>group = groups.setdefault((project, row['run_id']), {</code> | 用项目和运行双重键建立或复用组，防止同名任务串组。 |
| 549 | <code>'project': project, 'bot': bot, 'run': row['run_id'],</code> | 记录这个组的项目、Bot 显示名和运行标识。 |
| 550 | <code>'owner': boss if owner else None, 'goal': clean(row['objective'] or ''), 'items': []})</code> | 只保存可见的主线程 ID、精简目标与派工列表。 |
| 551 | <code>record = known[tid]</code> | 取 Worker 上次被整理时的记录。 |
| 552 | <code>original = worker['name']</code> | 从当前可见名称开始推断任务文字。 |
| 553 | <code>if original and original in (record.get('compact'), record.get('pending_name')):</code> | 判断名称是否等于工具写过或正在写的状态标题。 |
| 554 | <code>original = record.get('title')</code> | 换回基础名称，避免面板重复展示状态符号。 |
| 555 | <code>title = original or first_subject(row['task'] or '') or Path(worker['cwd']).name</code> | 依次尝试现有标题、任务首句和工作区短名。 |
| 556 | <code>group['items'].append({</code> | 为当前组添加一个可追踪的 Worker 节点。 |
| 557 | <code>'id': row['id'], 'parent': row['parent'], 'thread': tid, 'order': order,</code> | 保存派工 ID、直接父节点、关联线程和时间顺序。 |
| 558 | <code>'title': clean(title.removeprefix(project + ' · '), 48),</code> | 去掉项目内重复前缀，并将面板标题限制在 48 字符内。 |
| 559 | <code>'status': task_state(row, activity), 'workspace': Path(worker['cwd']).name,</code> | 写入综合判断的状态和工作目录末段。 |
| 560 | <code>})</code> | 结束当前节点，继续处理其他派工。 |
| 561 | <code>return sorted(groups.values(), key=lambda group: group['items'][-1]['order'], reverse=True)</code> | 按每组最后的派工序号降序展示，最近有派工的组优先。 |

<a id="L564"></a>

## 输出树和进度

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 564 | <code>def print_tree(groups):</code> | 向终端或 Codex 插件输出缩进树。 |
| 565 | <code>if not groups:</code> | 识别没有任何可见派工的情况。 |
| 566 | <code>print('暂无已关联的 Orca 派工')</code> | 提供可识别的空结果提示。 |
| 567 | <code>for group in groups:</code> | 依次输出每一轮派工。 |
| 568 | <code>link = f"  codex://threads/{group['owner']}" if group['owner'] else ''</code> | 有关联主线程时构造可跳回 Codex 的链接。 |
| 569 | <code>print(f"{group['project']} / {group['bot']} · {group['goal']}{link}")</code> | 打印项目、主 Bot、总目标和链接。 |
| 570 | <code>ids = {item['id'] for item in group['items']}</code> | 整理本组所有派工 ID 供查找父项使用。 |
| 571 | <code>children = {}</code> | 建立父节点到直接子节点列表的映射。 |
| 572 | <code>for item in group['items']:</code> | 逐条检查 Worker 的父项。 |
| 573 | <code>parent = item['parent'] if item['parent'] in ids else None</code> | 将父项缺失的可见任务提升到组的第一层。 |
| 574 | <code>children.setdefault(parent, []).append(item)</code> | 把任务加入其直接上级的子列表。 |
| 575 | <code>stack = [(item, 1) for item in reversed(children.get(None, []))]</code> | 将第一层倒序入栈，出栈时能保持原顺序。 |
| 576 | <code>while stack:</code> | 持续处理还有待打印节点的栈。 |
| 577 | <code>item, depth = stack.pop()</code> | 取下一个 Worker 连同所在深度。 |
| 578 | <code>indent = '  ' * depth</code> | 每深入一级增加两个空格。 |
| 579 | <code>print(f"{indent}{item['status']}  {item['title']}  codex://threads/{item['thread']}")</code> | 输出状态、任务名与原会话深链接。 |
| 580 | <code>stack.extend((child, depth + 1) for child in reversed(children.get(item['id'], [])))</code> | 将其子项压入栈顶，确保先输出子任务再输出同级任务。 |
| 583 | <code>def sidebar_titles(groups, records):</code> | 生成应该显示在 Codex 侧栏里的状态标题。 |
| 584 | <code>titles = {}</code> | 保存线程 ID 到目标名称的映射。 |
| 585 | <code>totals = {}</code> | 按主 Bot 汇集需要计算进度的派工。 |
| 586 | <code>latest = {}</code> | 跟踪同一线程最后一次被派去做的任务。 |
| 587 | <code>for group in groups:</code> | 遍历每个项目与运行组合。 |
| 588 | <code>owner = group['owner']</code> | 读取可跳转的主线程 ID。 |
| 589 | <code>if owner:</code> | 检查该组是否找到了可见主 Bot。 |
| 590 | <code>totals.setdefault(owner, []).extend(group['items'])</code> | 合并这位主 Bot 在各组中的派工。 |
| 591 | <code>for item in group['items']:</code> | 逐一读取组内 Worker。 |
| 592 | <code>tid = item['thread']</code> | 以线程而非派工 ID 为标题写入单位。 |
| 593 | <code>if tid not in latest or item['order'] &gt; latest[tid]['order']:</code> | 同一 Worker 多次派工时比较全局顺序。 |
| 594 | <code>latest[tid] = item</code> | 只留下该会话的最新派工状态。 |
| 595 | <code>for tid, item in latest.items():</code> | 为每个 Worker 计算一次目标名称。 |
| 596 | <code>base = records[tid].get('title')</code> | 取初次整理时的基础标题。 |
| 597 | <code>if base:</code> | 缺少工具生成的标题时跳过状态命名。 |
| 598 | <code>titles[tid] = f"{MARKS[item['status']]} {base}"</code> | 在基础标题前加单个状态符号。 |
| 599 | <code>for owner, items in totals.items():</code> | 按主会话统计所有关联派工。 |
| 600 | <code>base = records[owner].get('title')</code> | 取主会话的基础名。 |
| 601 | <code>if base and owner not in titles:</code> | 仅对有基础名且未按 Worker 命名的主会话计算摘要。 |
| 602 | <code>finished = sum(item['status'] == '已完成' for item in items)</code> | 计算已成功完成的派工数。 |
| 603 | <code>attention = sum(item['status'] in ('待确认', '失败') for item in items)</code> | 统计待确认和失败两类需要处理的项。 |
| 604 | <code>suffix = f'需处理 {attention}' if attention else f'{finished}/{len(items)}'</code> | 有待处理项优先提示，否则显示完成数与总数。 |
| 605 | <code>titles[owner] = f'{base} · {suffix}'</code> | 把摘要加在主会话标题末尾。 |
| 606 | <code>return titles</code> | 将所有候选状态名称交给写入层。 |

<a id="L609"></a>

## 刷新与撤销状态

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 609 | <code>def update_titles(db, server, state, visible, titles):</code> | 逐条核验需要变更或恢复的状态标题。 |
| 610 | <code>for tid, record in visible.items():</code> | 遍历本账号可见的处理记录。 |
| 611 | <code>base = record.get('title')</code> | 读取最初生成的基础标题。 |
| 612 | <code>if not base or 'name' not in record['changes'] or not record['done']:</code> | 核查工具曾实际改名、基础整理完成且存在基础名。 |
| 613 | <code>continue</code> | 跳过原本由用户命名或尚未完成处理的线程。 |
| 614 | <code>target = titles.get(tid, base)</code> | 没有对应状态时恢复基础标题。 |
| 615 | <code>previous = record.get('compact', base)</code> | 取上次确认成功的紧凑标题，首次使用基础名。 |
| 616 | <code>if previous == target and 'pending_name' not in record:</code> | 判断目标是否已达到且无未决写入。 |
| 617 | <code>continue</code> | 省去重复读写。 |
| 618 | <code>row = checked_row(db, server, tid)</code> | 写回前交叉核验实时名称和归属。 |
| 619 | <code>if not row or row['name'] not in (previous, record.get('pending_name', previous)):</code> | 只接受工具上次写入值或中断时的候选值。 |
| 620 | <code>continue</code> | 遇到用户后来改名的会话就略过。 |
| 621 | <code>if row['name'] != target:</code> | 判断是否还需要提交名称。 |
| 622 | <code>record['pending_name'] = target</code> | 先记录即将写入的目标。 |
| 623 | <code>save(STATE, state)</code> | 保存中断恢复点。 |
| 624 | <code>server.call('thread/name/set', {'threadId': tid, 'name': target})</code> | 调用 App Server 写入新状态名或恢复基础名。 |
| 625 | <code>check = checked_row(db, server, tid)</code> | 从服务与只读索引回读。 |
| 626 | <code>if not check or check['name'] != target:</code> | 检查刚才写入的名称是否已生效。 |
| 627 | <code>raise RuntimeError('侧栏标题回读失败')</code> | 若确认失败则保留未决目标，等待下一次核对。 |
| 628 | <code>record.pop('pending_name', None)</code> | 成功后清除未决写入标记。 |
| 629 | <code>record['compact'] = target</code> | 保存本工具最后确认的名称以识别将来的手动编辑。 |
| 630 | <code>save(STATE, state)</code> | 持久化该会话的最新记录。 |
| 633 | <code>def refresh_sidebar(state, action):</code> | 统一处理命令行树、启用、刷新和关闭侧栏。 |
| 634 | <code>with contextlib.closing(open_index()) as db, contextlib.closing(AppServer()) as server:</code> | 在同一会话里打开索引和本地服务，用完均关闭。 |
| 635 | <code>server.initialize()</code> | 核对服务目录和协议。 |
| 636 | <code>records = state['threads']</code> | 获取此前记录过的线程。 |
| 637 | <code>visible = {tid: records[tid] for tid in server.visible(list(records))}</code> | 按当前登录账号再次过滤可见性，限定这次显示和写入的范围。 |
| 638 | <code>if action == 'sidebar-off':</code> | 判断用户是否请求关闭状态显示。 |
| 639 | <code>update_titles(db, server, state, visible, {})</code> | 以空状态映射恢复符合条件的基础名。 |
| 640 | <code>TREE.unlink(missing_ok=True)</code> | 移除面板快照，使 Orca 收到空状态。 |
| 641 | <code>SIDEBAR.unlink(missing_ok=True)</code> | 恢复成功后再移除持续刷新标记。 |
| 642 | <code>return</code> | 完成关闭操作。 |
| 643 | <code>groups = build_tree(db, visible)</code> | 从已核验的线程构建当前项目分组。 |
| 644 | <code>if action == 'tree':</code> | 识别仅需查看的 tree 命令。 |
| 645 | <code>print_tree(groups)</code> | 以缩进文本输出主从关系。 |
| 646 | <code>return</code> | 查看到此结束，跳过快照和标题写入。 |
| 647 | <code>if action == 'sidebar-on':</code> | 判断是否首次或再次启用侧栏。 |
| 648 | <code>SIDEBAR.touch()</code> | 创建启用标记供后台同步检查。 |
| 649 | <code>save(TREE, {'time': now(), 'groups': groups})</code> | 以当前时间和分组数据整体替换本机快照。 |
| 650 | <code>update_titles(db, server, state, visible, sidebar_titles(groups, visible))</code> | 生成进度标题，逐条校验后通过服务更新。 |

<a id="L653"></a>

## 运行报告

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 653 | <code>def status(state):</code> | 汇总本地程序与处理情况。 |
| 654 | <code>print('紧凑侧栏', '已启用' if SIDEBAR.exists() else '已关闭')</code> | 根据标记显示侧栏模式。 |
| 655 | <code>records = [r for r in state['threads'].values() if r['done']]</code> | 仅把基础整理完成的记录纳入累计数。 |
| 656 | <code>running = '已加载' if service_loaded() else '未加载'</code> | 用 launchctl 判断服务是否加载。 |
| 657 | <code>print(f'自动整理 {running}', '已暂停' if PAUSED.exists() else '每 60 秒检查一次')</code> | 显示暂停状态或配置的检查间隔。 |
| 658 | <code>print('已处理', len(records), '改名', sum('name' in r['changes'] for r in records),</code> | 统计完成记录和有改名步骤的数量。 |
| 659 | <code>'分组', sum('section' in r['changes'] for r in records))</code> | 统计执行过分组步骤的数量。 |
| 660 | <code>last = DATA / 'last-run.json'</code> | 定位最近一次定时检查的记录。 |
| 661 | <code>if last.exists():</code> | 检查后台任务是否已留下运行结果。 |
| 662 | <code>print('最近自动检查', last.read_text().strip())</code> | 打印上次检查时间、候选数和错误。 |
| 663 | <code>print('配置与变更记录', DATA)</code> | 输出配置、历史与备份所在目录。 |

<a id="L666"></a>

## 命令行入口

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 666 | <code>def run():</code> | 命令行主流程，返回供系统判断的退出码。 |
| 667 | <code>parser = argparse.ArgumentParser(description='整理本机 Orca 创建的 Codex 会话。默认仅预览。')</code> | 建立中文帮助和参数解析器。 |
| 668 | <code>parser.add_argument('action', nargs='?', default='preview',</code> | 允许省略操作名，默认仅预览。 |
| 669 | <code>choices=('install', 'uninstall', 'preview', 'sync', 'status', 'pause', 'resume', 'scheduled',</code> | 声明基础安装、维护和整理命令。 |
| 670 | <code>'tree', 'sidebar-on', 'sidebar-off'))</code> | 允许查看树和开启或关闭状态刷新。 |
| 671 | <code>parser.add_argument('--version', action='version', version=VERSION)</code> | 提供快速查询程序版本的选项。 |
| 672 | <code>parser.add_argument('--auto', action='store_true', help='安装时启用每分钟同步')</code> | 注册安装时可选的定时服务开关。 |
| 673 | <code>parser.add_argument('--bot-rules', action='store_true', help='安装时向已有 Orca Bot 添加命名规范')</code> | 注册安装时可选的 Bot 规则开关。 |
| 674 | <code>parser.add_argument('--thread', help='只检查指定 Codex Thread ID')</code> | 允许用线程 ID 限定预览或同步范围。 |
| 675 | <code>args = parser.parse_args()</code> | 读取并校验实际命令行参数。 |
| 676 | <code>if (args.auto or args.bot_rules) and args.action != 'install':</code> | 识别误用在普通命令上的安装开关。 |
| 677 | <code>parser.error('--auto 与 --bot-rules 只适用于 install')</code> | 给出正确使用范围并退出参数解析。 |
| 678 | <code>if args.thread and args.action not in ('preview', 'sync'):</code> | 只有预览和同步支持 --thread。 |
| 679 | <code>parser.error('--thread 只适用于 preview 或 sync')</code> | 防止用户误以为其他操作也只影响单条。 |
| 680 | <code>if sys.platform != 'darwin' or sys.version_info &lt; (3, 10):</code> | 检查 macOS 平台和 Python 版本。 |
| 681 | <code>parser.error('需要 macOS 和 Python 3.10 或更新版本')</code> | 环境不兼容时显示运行要求。 |
| 682 | <code>os.umask(0o077)</code> | 新建文件默认不授予组和其他用户权限。 |
| 683 | <code>DATA.mkdir(mode=0o700, parents=True, exist_ok=True)</code> | 创建当前用户专用数据目录。 |
| 684 | <code>signal.signal(signal.SIGALRM, timeout)</code> | 注册接口超时的信号处理器。 |
| 685 | <code>quiet = args.action == 'scheduled'</code> | 定时任务采用静默输出模式。 |
| 686 | <code>with (DATA / 'lock').open('a') as lock:</code> | 打开所有命令共享的锁文件。 |
| 687 | <code>fcntl.flock(lock, fcntl.LOCK_EX)</code> | 独占执行，防止后台和手动操作同时写状态。 |
| 688 | <code>if args.action == 'pause':</code> | 处理暂停请求。 |
| 689 | <code>PAUSED.touch()</code> | 创建后台暂停标记。 |
| 690 | <code>print('已暂停自动整理，使用 orca-codex resume 恢复')</code> | 提示恢复命令。 |
| 691 | <code>return 0</code> | 暂停成功后返回零。 |
| 692 | <code>if args.action == 'resume':</code> | 处理恢复请求。 |
| 693 | <code>PAUSED.unlink(missing_ok=True)</code> | 移除暂停标记，重复恢复也安全。 |
| 694 | <code>print('已恢复自动整理')</code> | 确认程序已解除暂停。 |
| 695 | <code>return 0</code> | 恢复操作返回零。 |
| 696 | <code>if quiet and PAUSED.exists():</code> | 检查是否正处于被暂停的后台周期。 |
| 697 | <code>return 0</code> | 静默结束，手动命令仍可用。 |
| 698 | <code>try:</code> | 统一捕获安装、同步与展示时的运行错误。 |
| 699 | <code>if args.action == 'install':</code> | 将 install 路由到安装流程。 |
| 700 | <code>install(args.auto, args.bot_rules)</code> | 传入本次是否配置定时和 Bot 命名规则。 |
| 701 | <code>return 0</code> | 安装成功后结束。 |
| 702 | <code>if args.action == 'uninstall':</code> | 将 uninstall 路由到清理流程。 |
| 703 | <code>if SIDEBAR.exists() and STATE.exists():</code> | 若曾经开启状态展示且有处理历史，先处理名称。 |
| 704 | <code>refresh_sidebar(json.loads(STATE.read_text()), 'sidebar-off')</code> | 读取状态并尝试恢复本账号的基础标题。 |
| 705 | <code>uninstall()</code> | 清理程序、入口和启动服务。 |
| 706 | <code>return 0</code> | 卸载成功后返回零。 |
| 707 | <code>state = json.loads(STATE.read_text()) if STATE.exists() else {'threads': {}, 'sections': {}}</code> | 读取历史状态，首次运行时初始化两张映射表。 |
| 708 | <code>if args.action == 'status':</code> | 识别状态查询。 |
| 709 | <code>status(state)</code> | 调用本地统计报告。 |
| 710 | <code>return 0</code> | 报告完成后结束。 |
| 711 | <code>if args.action in ('tree', 'sidebar-on', 'sidebar-off'):</code> | 将查看树和两个开关交给同一个处理入口。 |
| 712 | <code>refresh_sidebar(state, args.action)</code> | 按操作名决定查看、启用或关闭。 |
| 713 | <code>if args.action != 'tree':</code> | 只有开关操作才需要附带状态报告。 |
| 714 | <code>status(state)</code> | 报告更改后的侧栏及服务状态。 |
| 715 | <code>return 0</code> | 结束侧栏命令。 |
| 716 | <code>count, errors = sync(state, args.action != 'preview', quiet, args.thread)</code> | 运行基础整理，预览模式禁止执行写入，并传入指定线程。 |
| 717 | <code>if SIDEBAR.exists() and args.action in ('scheduled', 'sync') and not args.thread:</code> | 仅已开启侧栏的全量同步和后台检查刷新全部进度。 |
| 718 | <code>refresh_sidebar(state, args.action)</code> | 更新面板快照及仍由程序维护的标题。 |
| 719 | <code>except Exception as exc:</code> | 捕获其余运行异常。 |
| 720 | <code>count, errors = 0, [f'{type(exc).__name__} {str(exc)[:240]}']</code> | 把异常类型和前 240 字符转换成一条运行错误。 |
| 721 | <code>if quiet:</code> | 检查本次是否由 launchd 触发。 |
| 722 | <code>save(DATA / 'last-run.json', {'time': now(), 'candidates': count, 'errors': errors[:8]})</code> | 定时模式保存时间、候选量及最多八条错误。 |
| 723 | <code>else:</code> | 手动模式将结果直接写到终端。 |
| 724 | <code>print('待处理' if args.action == 'preview' else '检查', count, '失败', len(errors))</code> | 显示候选数量和错误数量，区分预览与执行。 |
| 725 | <code>for message in errors:</code> | 遍历所有错误信息。 |
| 726 | <code>print(message, file=sys.stderr)</code> | 逐条输出到标准错误流。 |
| 727 | <code>return int(bool(errors))</code> | 出现错误返回 1，否则返回 0。 |
| 730 | <code>if __name__ == '__main__':</code> | 仅脚本作为程序入口执行时启动命令行。 |
| 731 | <code>sys.exit(run())</code> | 把主流程结果交给操作系统作为退出码。 |
