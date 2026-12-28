"""Run with python3 -I -m unittest discover -s tests. All writes use a temporary directory."""
import io
import runpy
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


class SidebarTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        with patch.object(Path, 'home', return_value=Path(folder.name)):
            script = Path(__file__).resolve().parents[1] / 'orca-codex.py'
            self.api = runpy.run_path(str(script))['run'].__globals__
        self.records = {'w': {'title': 'Atlas · 设计 · 搜索', 'changes': ['name'], 'done': True},
                        'bot': {'title': 'Atlas · 主协调器', 'changes': ['name'], 'done': True}}
        self.state = {'threads': self.records}

    def test_dispatch_prompt_and_manual_override(self):
        row = dict(id='w', name='', cwd='/tmp/Atlas', thread_section_id=None, project_id=None,
                   prompt='You are working inside Orca, a multi-agent IDE. You are a dispatched worker.'
                          '\n=== TASK ===\nAtlas · 设计 · 搜索\n正文')
        suggest = self.api['suggest']
        rules = self.api['DEFAULT_RULES']
        self.assertEqual(suggest(row, rules), ('Atlas · 设计 · 搜索', 'Orca'))
        row.update(name='手动', project_id='mine')
        self.assertEqual(suggest(row, rules), (None, None))
        row.update(name='', project_id=None, prompt='[Orca sent this automation run]\n每日摘要')
        self.assertEqual(suggest(row, rules)[1], 'Automations')

    def test_result_beats_old_activity(self):
        row = dict(dispatch_state='completed', worker_state='succeeded', outcome=None, waiting=True)
        self.assertEqual(self.api['task_state'](row, 'working'), '已完成')
        row.update(dispatch_state='running', worker_state=None)
        self.assertEqual(self.api['task_state'](row, 'working'), '待确认')
        row.update(waiting=False)
        self.assertEqual(self.api['task_state'](row, 'working'), '运行中')
        row.update(worker_state='failed')
        self.assertEqual(self.api['task_state'](row, 'working'), '失败')

    def test_reused_worker_and_nested_output(self):
        current = dict(id='a', parent=None, title='design', thread='w', order=3, status='运行中')
        previous = dict(current, id='b', title='before', order=1, status='已完成')
        groups = [dict(owner='bot', items=[item]) for item in (current, previous)]
        titles = self.api['sidebar_titles'](groups, self.records)
        self.assertTrue(titles['w'].startswith('▶ '))
        self.assertTrue(titles['bot'].endswith('1/2'))
        child = dict(current, id='c', parent='a', title='nested')
        output = io.StringIO()
        with redirect_stdout(output):
            self.api['print_tree']([dict(owner='bot', project='Atlas', bot='A', goal='find',
                                         items=[current, previous, child])])
        self.assertIn('    运行中  nested', output.getvalue().splitlines()[2])

    def test_interrupted_write_then_restore_and_manual_rename(self):
        live = {'name': self.records['w']['title']}
        target = '▶ ' + live['name']
        writes = []

        class Server:
            def call(self, method, payload):
                writes.append(method)
                live['name'] = payload['name']
                if len(writes) == 1:
                    raise TimeoutError('after write')

        def update(titles):
            with patch.dict(self.api, checked_row=lambda db, server, tid: live):
                self.api['update_titles'](None, Server(), self.state, self.records, titles)

        with self.assertRaises(TimeoutError):
            update({'w': target})
        self.assertEqual(self.records['w']['pending_name'], target)
        update({'w': target})
        self.assertEqual(len(writes), 1)
        update({})
        self.assertEqual(live['name'], self.records['w']['title'])
        live['name'] = '我的手动标题'
        update({'w': target})
        self.assertEqual(live['name'], '我的手动标题')
        self.assertEqual(writes, ['thread/name/set'] * 2)
