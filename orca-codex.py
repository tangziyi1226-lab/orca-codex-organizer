#!/usr/bin/env python3
"""Organize Orca chats and show dispatch progress via Codex App Server on macOS."""
import argparse
import contextlib
from datetime import datetime
import fcntl
import json
import os
import plistlib
from pathlib import Path
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time

HOME = Path.home()
DATA = HOME / '.local/share/orca-codex-organizer'
STATE = DATA / 'state.json'
PAUSED = DATA / 'paused'
CODEX = HOME / '.codex'
ORCA_TASKS = HOME / 'Library/Application Support/orca/orchestration.db'
BUNDLED = Path('/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex')
LABEL = 'local.orca.codex-organizer'

VERSION = '1.1.0'
ENTRY = DATA / 'orca-codex.py'
LINK = HOME / '.local/bin/orca-codex'
AGENT = HOME / 'Library/LaunchAgents' / (LABEL + '.plist')
RULES = DATA / 'rules.json'
DEFAULT_RULES = {
    'bot_names': {}, 'sections': {'orca': 'Orca', 'automation': 'Automations'}, 'history': {},
}
BOT_HEADING = '## Worker 命名与会话组织规范'
BOT_TEXT = '''## Worker 命名与会话组织规范

- 每次新建任务都显式指定 --task-title '项目名 · 任务阶段 · 核心目标'，标题在 30 个字以内。同一个 Item 下的各个 Worker 用不同标题。例：Demo · 审查 · 登录页键盘操作。
- 用 orca orchestration worker-start 派工时，把同一标题单独放在 --spec 或 --spec-file 第一行，随后写目标、约束和交付要求。若先用 task-create，在创建时设置标题，派工时用 --task 引用它。
- 关联 Item 时保留 --item，新建 worktree 时用 --name 指定简短且有含义的英文名。跟进同一任务时优先复用 Worker，用 --subject 说明具体目标。
- worker_done 的主题概括实际结果。汇总时列出 Worker 标题、工作区、任务 ID 和结果。

'''


def now():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def save(path, data):
    replace_file(path, json.dumps(data, ensure_ascii=False, indent=2).encode('utf-8'))


def replace_file(path, content, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        handle.write(content)
        handle.flush()
        os.fchmod(handle.fileno(), mode)
        os.fsync(handle.fileno())
    os.replace(handle.name, path)


def add_bot_rules():
    for path in sorted((HOME / '.orca/bots').glob('*/SOUL.md')):
        if path.is_symlink() or path.parent.is_symlink() or not path.with_name('bot.json').is_file():
            continue
        source = path.read_bytes()
        text = source.decode('utf-8')
        if BOT_HEADING in text:
            continue
        newline = '\r\n' if '\r\n' in text else '\n'
        insert = BOT_TEXT.replace('\n', newline)
        marker = re.search(r'^## Never\s*$', text, re.M)
        if marker:
            updated = text[:marker.start()] + insert + text[marker.start():]
        else:
            updated = text + newline * 2 + insert
        backup = DATA / 'backups/bots' / path.parent.name / f'{time.time_ns()}.md'
        replace_file(backup, source)
        if path.read_bytes() != source:
            raise RuntimeError(f'{path} 刚被其他程序修改，请重试')
        replace_file(path, updated.encode('utf-8'), path.stat().st_mode & 0o777)
        print(f'已更新 {path.parent.name}，原始文件备份在 {backup}')


def launch_spec():
    cli = shutil.which('codex')
    path = ['/usr/bin', '/bin', '/usr/sbin', '/sbin', str(LINK.parent)]
    if cli:
        path.insert(0, str(Path(cli).parent))
    return {
        'Label': LABEL,
        'ProgramArguments': [sys.executable, '-I', str(ENTRY), 'scheduled'],
        'EnvironmentVariables': {'PATH': ':'.join(path)},
        'RunAtLoad': True,
        'StartInterval': 60,
        'ProcessType': 'Background',
        'WorkingDirectory': str(DATA),
        'StandardErrorPath': str(DATA / 'launch-errors.log'),
    }


def service_loaded():
    service = f'gui/{os.getuid()}/{LABEL}'
    return subprocess.run(['/bin/launchctl', 'print', service], capture_output=True).returncode == 0


def check_install_paths():
    if os.path.lexists(LINK) and (not LINK.is_symlink() or LINK.resolve() != ENTRY):
        raise RuntimeError(f'已有其他程序使用 {LINK}')
    if ENTRY.is_symlink() or AGENT.is_symlink():
        raise RuntimeError('安装目标是符号链接，请检查路径')
    if ENTRY.exists() and LABEL.encode() not in ENTRY.read_bytes():
        raise RuntimeError(f'发现无关文件 {ENTRY}')
    if AGENT.exists():
        spec = plistlib.loads(AGENT.read_bytes())
        if spec.get('Label') != LABEL or str(ENTRY) not in spec.get('ProgramArguments', []):
            raise RuntimeError(f'已有其他服务使用 {AGENT}')


def install(auto, bots):
    check_install_paths()
    if auto and not (BUNDLED.is_file() or shutil.which('codex')):
        raise RuntimeError('自动模式需要可用的 Codex CLI')
    if not RULES.exists():
        save(RULES, DEFAULT_RULES)
    replace_file(ENTRY, Path(__file__).read_bytes(), 0o700)
    LINK.parent.mkdir(parents=True, exist_ok=True)
    if not LINK.is_symlink():
        LINK.symlink_to(ENTRY)
    print(f'已安装 {LINK}，运行 {LINK} preview 查看预览')
    if bots:
        add_bot_rules()
    if auto:
        wanted = launch_spec()
        live = service_loaded()
        if live and not AGENT.exists():
            raise RuntimeError(f'已有同名服务 {LABEL}')
        if not live or plistlib.loads(AGENT.read_bytes()) != wanted:
            if live:
                subprocess.run(['/bin/launchctl', 'bootout', f'gui/{os.getuid()}/{LABEL}'], check=True)
            replace_file(AGENT, plistlib.dumps(wanted))
            subprocess.run(['/bin/launchctl', 'bootstrap', f'gui/{os.getuid()}', str(AGENT)], check=True)
        print('已启用每分钟整理。当前处于暂停状态，请执行 resume 恢复。' if PAUSED.exists() else '已启用每分钟整理')


def uninstall():
    check_install_paths()
    if AGENT.exists() and service_loaded():
        subprocess.run(['/bin/launchctl', 'bootout', f'gui/{os.getuid()}/{LABEL}'], check=True)
    AGENT.unlink(missing_ok=True)
    LINK.unlink(missing_ok=True)
    ENTRY.unlink(missing_ok=True)
    print(f'已卸载程序与服务。配置、记录及 Bot 备份保存在 {DATA}。')


def readonly(path):
    return sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=3)


def open_index():
    versions = [p for p in CODEX.glob('state_*.sqlite') if p.stem[6:].isdigit()]
    if not versions:
        raise RuntimeError('找不到 Codex 本地会话索引')
    db = readonly(max(versions, key=lambda p: int(p.stem[6:])))
    db.row_factory = sqlite3.Row
    return db


ELIGIBLE = """originator = 'orca_desktop' AND archived = 0 AND is_pinned = 0
    AND attached_thread_parent_id IS NULL AND agent_path IS NULL
    AND NOT EXISTS (SELECT 1 FROM thread_spawn_edges WHERE child_thread_id = threads.id)"""


def candidates(db, done, thread_id):
    rows = db.execute(f'''SELECT id,created_at FROM threads WHERE {ELIGIBLE}
                          ORDER BY created_at, id''').fetchall()
    return [r['id'] for r in rows if r['id'] not in done
            and (not thread_id or r['id'] == thread_id) and time.time() - r['created_at'] >= 15]


def snapshot(db, tid):
    return db.execute(f'''SELECT id, name, thread_section_id, project_id, cwd, created_at,
                            COALESCE(NULLIF(first_user_message,''),preview) AS prompt
                         FROM threads WHERE id=? AND {ELIGIBLE}''', (tid,)).fetchone()


def timeout(*_):
    raise TimeoutError('Codex 接口超时')


class AppServer:
    def __init__(self):
        cli = str(BUNDLED) if BUNDLED.exists() else shutil.which('codex')
        if not cli:
            raise RuntimeError('找不到 Codex CLI')
        self.seq = 0
        self.proc = subprocess.Popen([cli, 'app-server', '--stdio'], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     encoding='utf-8')

    def initialize(self):
        result = self.call('initialize', {
            'clientInfo': {'name': 'orca_codex_organizer', 'version': VERSION},
            'capabilities': {'experimentalApi': True, 'requestAttestation': False},
        })
        if Path(result['codexHome']).resolve() != CODEX.resolve():
            raise RuntimeError('Codex 服务和索引路径不一致')
        self.send({'method': 'initialized', 'params': {}})

    def close(self):
        with contextlib.suppress(BrokenPipeError):
            self.proc.stdin.close()
        try:
            self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            self.proc.wait(timeout=3)
        self.proc.stdout.close()

    def send(self, message):
        self.proc.stdin.write(json.dumps(message) + '\n')
        self.proc.stdin.flush()

    def call(self, method, params):
        self.seq += 1
        signal.alarm(18)
        try:
            self.send({'id': self.seq, 'method': method, 'params': params})
            for line in self.proc.stdout:
                msg = json.loads(line)
                if msg.get('id') != self.seq or 'method' in msg:
                    continue
                if 'error' in msg:
                    raise RuntimeError(f"{method} {msg['error']['code']} {msg['error']['message'][:180]}")
                return msg['result']
            raise RuntimeError(f'{method} 连接提前结束')
        finally:
            signal.alarm(0)

    def pages(self, method, **params):
        cursor = None
        while True:
            page = self.call(method, dict(params, limit=100, cursor=cursor))
            yield from page['data']
            cursor = page.get('nextCursor')
            if not cursor:
                return

    def visible(self, ids):
        for start in range(0, len(ids), 100):
            batch = ids[start:start + 100]
            rows = self.pages('thread/list', currentAccountOnly=True, useStateDbOnly=True,
                              includedThreadIds=batch, archived=False, modelProviders=[])
            allowed = {r['id'] for r in rows if r.get('originator') == 'orca_desktop'}
            yield from (tid for tid in batch if tid in allowed)

    def read(self, tid):
        return self.call('thread/read', {'threadId': tid, 'includeTurns': False})['thread']


def clean(text, size=30):
    text = re.sub(r'\s+', ' ', text).strip(' #*\x60，。:：-')
    if len(text) <= size:
        return text
    return text[:size-1].rstrip(' ·，。:：-') + '…'


def task_title(prompt):
    # Match the Orca dispatch header, never an ID quoted later in the task body.
    task = re.search(r'^Your task ID is: (task_[a-zA-Z0-9_-]+)\s*$', prompt[:800], re.M)
    if not task or not ORCA_TASKS.exists():
        return ''
    try:
        with contextlib.closing(readonly(ORCA_TASKS)) as db:
            row = db.execute('''SELECT t.task_title, t.spec, r.objective,
                           (SELECT count(*) FROM tasks s WHERE s.run_id=t.run_id
                            AND s.task_title=t.task_title) AS copies
                           FROM tasks t JOIN runs r ON r.id=t.run_id WHERE t.id=?''',
                             (task[1],)).fetchone()
    except sqlite3.Error:
        return ''
    if not row or not row[0] or row[3] > 1:
        return ''
    title, body, objective, _ = row
    if title == objective and title not in (body or '') and title.count('·') < 2:
        return ''
    return title.strip()


def first_subject(text):
    for line in text.splitlines():
        line = line.strip().lstrip('#* ').strip()
        if not line or line.startswith(('[Orca', '<environment', 'Placement:', '===', '---')):
            continue
        if line.startswith(('/', '~/', 'http:', 'https:', 'data:', '<', 'You are working inside Orca')):
            continue
        line = re.sub(r'^(任务标题|标题|Title|Task)\s*[:：]\s*', '', line, flags=re.I)
        line = re.sub(r'^(?:帮我|请你|请)\s*', '', line)
        return re.split(r'[。！？\n]|（写设计|——', line, 1)[0].strip()
    return ''


def project_of(cwd):
    path = Path(cwd)
    for root in (HOME / 'orca/workspaces', HOME / 'orca/projects'):
        if path.is_relative_to(root) and path != root:
            return path.relative_to(root).parts[0]
    if path == HOME or path.name.startswith('.'):
        return ''
    return path.name


def suggest(row, rules):
    prompt = (row['prompt'] or '').strip()
    name = row['name'] or ''
    cwd = Path(row['cwd'])
    default = rules.get('default_sections', {})
    bot = cwd.name.casefold() if cwd.parent == HOME / '.orca/bots' else ''
    bot_name = rules['bot_names'].get(bot, cwd.name)
    bot_group = rules.get('bot_sections', {}).get(bot, default.get('bot', 'Orca'))
    automated = prompt.startswith('[Orca sent this automation run')
    main = bot and prompt.startswith('[Orca: you are in your first run')
    worker = prompt.startswith('You are working inside Orca,') and 'dispatched worker' in prompt[:220]
    if not prompt and not name:
        return None
    override = rules['history'].get(row['id'], {})
    project = '' if bot else project_of(cwd)
    if project.casefold() in ('home', 'workspaces', 'projects', 'pinned'):
        project = ''
    if automated:
        section = default.get('automation', 'Automations')
        subject = first_subject(prompt) or '定时任务'
        title = clean(f'{bot_name} · {subject}')
    elif main:
        section = bot_group
        title = clean(f'{bot_name} · 主协调器')
    else:
        subject = first_subject(prompt)
        if worker:
            marker = re.search(r'^=== TASK ===\s*$', prompt, re.M)
            body = first_subject(prompt[marker.end():]) if marker else ''
            label = task_title(prompt)
            subject = body if body.count('·') >= 2 else label or body
            if not subject:
                subject = cwd.name
        if project:
            section = rules.get('project_sections', {}).get(project.casefold(), clean(project, 40))
        else:
            section = bot_group if bot else default.get('misc', 'Orca')
        if not subject:
            subject = datetime.fromtimestamp(row['created_at']).strftime('会话 %m-%d %H:%M')
        prefix = bot_name if bot else project
        if prefix and subject.count('·') < 2 and not subject.casefold().startswith(prefix.casefold()):
            subject = f'{prefix} · {subject}'
        title = clean(subject)
    title = override.get('title', title)
    if 'sections' in rules:
        key = 'automation' if automated else 'orca'
        section = rules['sections'].get(key, DEFAULT_RULES['sections'][key])
    else:
        section = override.get('section', section)
    if name.strip() and not (main and name == 'Home'):
        title = None
    if row['thread_section_id'] or row['project_id']:
        section = None
    return title, section


def checked_row(db, server, tid):
    live = server.read(tid)
    row = snapshot(db, tid)
    if not row or live.get('originator') != 'orca_desktop' or live['id'] != tid:
        return None
    if live.get('parentThreadId') or live.get('attachedToThreadId') or live.get('ephemeral'):
        return None
    live_section = (live.get('section') or {}).get('id')
    if (live.get('name') or '') != (row['name'] or '') or live_section != row['thread_section_id']:
        raise RuntimeError('会话信息正在变化，稍后重试')
    return row


def section_id(server, sections, state, name):
    key = name.casefold()
    if not key or key == 'pinned':
        raise ValueError('分区名称无效')
    known = state['sections'].get(key)
    matches = [sid for sid, label in sections.items() if label.casefold() == key]
    if known in matches:
        return known
    if len(matches) > 1:
        raise RuntimeError(f'有多个同名分区 {name}，请在 rules.json 指定唯一名称')
    if matches:
        sid = matches[0]
    else:
        new = server.call('threadSection/create', {'name': name})['section']
        sid = new['id']
        sections[sid] = new['name']
    state['sections'][key] = sid
    return sid


def process(db, server, state, sections, rules, tid, apply, quiet):
    row = checked_row(db, server, tid)
    if not row:
        return
    record = state['threads'].get(tid)
    if record and record['done']:
        return
    suggestion = suggest(row, rules)
    if suggestion is None:
        return
    title, section = suggestion
    if not record:
        record = {'at': now(), 'before': {'name': row['name'], 'section': row['thread_section_id']},
                  'title': title, 'group': section, 'changes': [], 'done': False}
    elif record['group'] and row['thread_section_id'] != record.get('section', ''):
        # An interrupted run may still point at a removed project section.
        record = dict(record, group=section)
    if not quiet:
        print(tid, record['title'] or row['name'] or '保留原名', '→', record['group'] or '沿用现有位置')
    if not apply:
        return
    # Persist the proposed edit before either RPC. A retry compares each field again.
    state['threads'][tid] = record
    save(STATE, state)
    title = record['title']
    if title and 'name' not in record['changes']:
        row = checked_row(db, server, tid)
        if not row:
            return
        if row['name'] == record['before']['name']:
            server.call('thread/name/set', {'threadId': tid, 'name': title})
            row = checked_row(db, server, tid)
            if not row or row['name'] != title:
                raise RuntimeError('标题回读失败')
        if row['name'] == title:
            record['changes'].append('name')
            save(STATE, state)
    group = record['group']
    if group and 'section' not in record['changes']:
        sid = section_id(server, sections, state, group)
        record['section'] = sid
        save(STATE, state)
        row = checked_row(db, server, tid)
        if not row:
            return
        if not row['thread_section_id'] and not row['project_id']:
            server.call('thread/section/move', {'threadId': tid, 'sectionId': sid})
            row = checked_row(db, server, tid)
            if not row or row['thread_section_id'] != sid:
                raise RuntimeError('分区回读失败')
        if row['thread_section_id'] == sid:
            record['changes'].append('section')
    record['done'] = True
    record['finished'] = now()
    save(STATE, state)


def sync(state, apply, quiet, tid):
    rules = json.loads(RULES.read_text()) if RULES.exists() else DEFAULT_RULES
    done = {key for key, record in state['threads'].items() if record['done']}
    failures = []
    with contextlib.closing(open_index()) as db:
        ids = candidates(db, done, tid)
        if not ids:
            return 0, failures
        with contextlib.closing(AppServer()) as server:
            server.initialize()
            sections = {r['id']: r['name'] for r in server.pages('threadSection/list')}
            visible = list(server.visible(ids))
            for key in visible:
                try:
                    process(db, server, state, sections, rules, key, apply, quiet)
                except (RuntimeError, ValueError, sqlite3.Error) as e:
                    failures.append(f'{key} {e}')
    return len(visible), failures


# A terminal result is stronger evidence than worker_presence, which may still say working.
MARKS = {'已完成': '✓', '运行中': '▶', '待确认': '?', '失败': '!', '已停止': '–', '未知': '·'}
SIDEBAR = DATA / 'sidebar-enabled'
TREE = DATA / 'tree.json'


def task_state(row, activity):
    signals = {row['dispatch_state'], row['worker_state'], row['outcome']}
    if signals & {'failed', 'error', 'failure'}:
        return '失败'
    if signals & {'cancelled', 'canceled', 'stopped', 'abandoned', 'superseded'}:
        return '已停止'
    if signals & {'succeeded', 'completed'}:
        return '已完成'
    if row['waiting'] or activity in ('blocked', 'waiting', 'awaitingApproval'):
        return '待确认'
    if activity in ('running', 'working', 'active') or 'running' in signals:
        return '运行中'
    return '未知'


def dispatch_rows():
    with contextlib.closing(readonly(ORCA_TASKS)) as db:
        db.row_factory = sqlite3.Row
        return db.execute('''
            SELECT d.id, d.run_id, d.task_id, d.creator_dispatch_id AS parent,
                   r.coordinator_orca_session_id AS boss, d.assignee_orca_session_id AS worker,
                   d.status AS dispatch_state, w.state AS worker_state,
                   CASE WHEN json_valid(t.result) AND t.status='completed' AND d.status='completed'
                        THEN json_extract(t.result,'$.outcome') END AS outcome,
                   EXISTS(SELECT 1 FROM question_threads q WHERE q.dispatch_id=d.id
                          AND q.answered_at IS NULL AND q.closed_at IS NULL) AS waiting,
                   substr(t.spec,1,280) AS task, substr(r.objective,1,100) AS objective
            FROM dispatch_contexts d JOIN tasks t ON t.id=d.task_id
            JOIN runs r ON r.id=d.run_id LEFT JOIN worker_dispatches w ON w.dispatch_id=d.id
            ORDER BY d.dispatched_at, d.id
        ''').fetchall()


def session_info(records, sid):
    if not sid:
        return None, None
    found = records.execute('''SELECT json_extract(record_json,'$.providerHandleChain[#-1].handle.threadId'),
                             json_extract(record_json,'$.lastTurn.state')
                             FROM agent_session_records WHERE session_id=?''', (sid,)).fetchone()
    return found or (None, None)


def build_tree(db, known):
    domain = ORCA_TASKS.with_name('agent-session-domain.db')
    if not domain.exists() or not ORCA_TASKS.exists():
        return []
    rules = json.loads(RULES.read_text()) if RULES.exists() else DEFAULT_RULES
    groups = {}
    with contextlib.closing(readonly(domain)) as records:
        for order, row in enumerate(dispatch_rows()):
            tid, activity = session_info(records, row['worker'])
            worker = snapshot(db, tid) if tid in known else None
            if not worker:
                continue
            boss, _ = session_info(records, row['boss'])
            owner = snapshot(db, boss) if boss in known else None
            project = project_of(worker['cwd']) or 'Orca'
            name = Path(owner['cwd']).name if owner else '协调器'
            bot = rules['bot_names'].get(name.casefold(), name)
            group = groups.setdefault((project, row['run_id']), {
                'project': project, 'bot': bot, 'run': row['run_id'],
                'owner': boss if owner else None, 'goal': clean(row['objective'] or ''), 'items': []})
            record = known[tid]
            original = worker['name']
            if original and original in (record.get('compact'), record.get('pending_name')):
                original = record.get('title')
            title = original or first_subject(row['task'] or '') or Path(worker['cwd']).name
            group['items'].append({
                'id': row['id'], 'parent': row['parent'], 'thread': tid, 'order': order,
                'title': clean(title.removeprefix(project + ' · '), 48),
                'status': task_state(row, activity), 'workspace': Path(worker['cwd']).name,
            })
    return sorted(groups.values(), key=lambda group: group['items'][-1]['order'], reverse=True)


def print_tree(groups):
    if not groups:
        print('暂无已关联的 Orca 派工')
    for group in groups:
        link = f"  codex://threads/{group['owner']}" if group['owner'] else ''
        print(f"{group['project']} / {group['bot']} · {group['goal']}{link}")
        ids = {item['id'] for item in group['items']}
        children = {}
        for item in group['items']:
            parent = item['parent'] if item['parent'] in ids else None
            children.setdefault(parent, []).append(item)
        stack = [(item, 1) for item in reversed(children.get(None, []))]
        while stack:
            item, depth = stack.pop()
            indent = '  ' * depth
            print(f"{indent}{item['status']}  {item['title']}  codex://threads/{item['thread']}")
            stack.extend((child, depth + 1) for child in reversed(children.get(item['id'], [])))


def sidebar_titles(groups, records):
    titles = {}
    totals = {}
    latest = {}
    for group in groups:
        owner = group['owner']
        if owner:
            totals.setdefault(owner, []).extend(group['items'])
        for item in group['items']:
            tid = item['thread']
            if tid not in latest or item['order'] > latest[tid]['order']:
                latest[tid] = item
    for tid, item in latest.items():
        base = records[tid].get('title')
        if base:
            titles[tid] = f"{MARKS[item['status']]} {base}"
    for owner, items in totals.items():
        base = records[owner].get('title')
        if base and owner not in titles:
            finished = sum(item['status'] == '已完成' for item in items)
            attention = sum(item['status'] in ('待确认', '失败') for item in items)
            suffix = f'需处理 {attention}' if attention else f'{finished}/{len(items)}'
            titles[owner] = f'{base} · {suffix}'
    return titles


def update_titles(db, server, state, visible, titles):
    for tid, record in visible.items():
        base = record.get('title')
        if not base or 'name' not in record['changes'] or not record['done']:
            continue
        target = titles.get(tid, base)
        previous = record.get('compact', base)
        if previous == target and 'pending_name' not in record:
            continue
        row = checked_row(db, server, tid)
        if not row or row['name'] not in (previous, record.get('pending_name', previous)):
            continue
        if row['name'] != target:
            record['pending_name'] = target
            save(STATE, state)
            server.call('thread/name/set', {'threadId': tid, 'name': target})
            check = checked_row(db, server, tid)
            if not check or check['name'] != target:
                raise RuntimeError('侧栏标题回读失败')
        record.pop('pending_name', None)
        record['compact'] = target
        save(STATE, state)


def refresh_sidebar(state, action):
    with contextlib.closing(open_index()) as db, contextlib.closing(AppServer()) as server:
        server.initialize()
        records = state['threads']
        visible = {tid: records[tid] for tid in server.visible(list(records))}
        if action == 'sidebar-off':
            update_titles(db, server, state, visible, {})
            TREE.unlink(missing_ok=True)
            SIDEBAR.unlink(missing_ok=True)
            return
        groups = build_tree(db, visible)
        if action == 'tree':
            print_tree(groups)
            return
        if action == 'sidebar-on':
            SIDEBAR.touch()
        save(TREE, {'time': now(), 'groups': groups})
        update_titles(db, server, state, visible, sidebar_titles(groups, visible))


def status(state):
    print('紧凑侧栏', '已启用' if SIDEBAR.exists() else '已关闭')
    records = [r for r in state['threads'].values() if r['done']]
    running = '已加载' if service_loaded() else '未加载'
    print(f'自动整理 {running}', '已暂停' if PAUSED.exists() else '每 60 秒检查一次')
    print('已处理', len(records), '改名', sum('name' in r['changes'] for r in records),
          '分组', sum('section' in r['changes'] for r in records))
    last = DATA / 'last-run.json'
    if last.exists():
        print('最近自动检查', last.read_text().strip())
    print('配置与变更记录', DATA)


def run():
    parser = argparse.ArgumentParser(description='整理本机 Orca 创建的 Codex 会话。默认仅预览。')
    parser.add_argument('action', nargs='?', default='preview',
                        choices=('install', 'uninstall', 'preview', 'sync', 'status', 'pause', 'resume', 'scheduled',
                                 'tree', 'sidebar-on', 'sidebar-off'))
    parser.add_argument('--version', action='version', version=VERSION)
    parser.add_argument('--auto', action='store_true', help='安装时启用每分钟同步')
    parser.add_argument('--bot-rules', action='store_true', help='安装时向已有 Orca Bot 添加命名规范')
    parser.add_argument('--thread', help='只检查指定 Codex Thread ID')
    args = parser.parse_args()
    if (args.auto or args.bot_rules) and args.action != 'install':
        parser.error('--auto 与 --bot-rules 只适用于 install')
    if args.thread and args.action not in ('preview', 'sync'):
        parser.error('--thread 只适用于 preview 或 sync')
    if sys.platform != 'darwin' or sys.version_info < (3, 10):
        parser.error('需要 macOS 和 Python 3.10 或更新版本')
    os.umask(0o077)
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    signal.signal(signal.SIGALRM, timeout)
    quiet = args.action == 'scheduled'
    with (DATA / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.action == 'pause':
            PAUSED.touch()
            print('已暂停自动整理，使用 orca-codex resume 恢复')
            return 0
        if args.action == 'resume':
            PAUSED.unlink(missing_ok=True)
            print('已恢复自动整理')
            return 0
        if quiet and PAUSED.exists():
            return 0
        try:
            if args.action == 'install':
                install(args.auto, args.bot_rules)
                return 0
            if args.action == 'uninstall':
                if SIDEBAR.exists() and STATE.exists():
                    refresh_sidebar(json.loads(STATE.read_text()), 'sidebar-off')
                uninstall()
                return 0
            state = json.loads(STATE.read_text()) if STATE.exists() else {'threads': {}, 'sections': {}}
            if args.action == 'status':
                status(state)
                return 0
            if args.action in ('tree', 'sidebar-on', 'sidebar-off'):
                refresh_sidebar(state, args.action)
                if args.action != 'tree':
                    status(state)
                return 0
            count, errors = sync(state, args.action != 'preview', quiet, args.thread)
            if SIDEBAR.exists() and args.action in ('scheduled', 'sync') and not args.thread:
                refresh_sidebar(state, args.action)
        except Exception as exc:
            count, errors = 0, [f'{type(exc).__name__} {str(exc)[:240]}']
        if quiet:
            save(DATA / 'last-run.json', {'time': now(), 'candidates': count, 'errors': errors[:8]})
        else:
            print('待处理' if args.action == 'preview' else '检查', count, '失败', len(errors))
            for message in errors:
                print(message, file=sys.stderr)
        return int(bool(errors))


if __name__ == '__main__':
    sys.exit(run())
