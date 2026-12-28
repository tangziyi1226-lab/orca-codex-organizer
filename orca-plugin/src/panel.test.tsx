import { assert, mockHost, mount, test } from 'orca/testing'
import * as panel from './panel'

const task = (id: string, title: string, status: string, parent: string | null = null) =>
  ({ id, title, status, parent, workspace: 'search' })

const atlas = {
  project: 'Atlas', bot: 'Atlas', run: 'first', goal: '改进搜索体验', items: [
    task('a', '调研 · 结果排序', '已完成'),
    task('b', '实现 · 高亮关键词', '运行中'),
    task('c', '审查 · 空结果提示', '待确认', 'b'),
    task('d', '测试 · 键盘导航', '失败')
  ]
}
const notes = { project: 'Notes', bot: 'Notes', run: 'second', goal: '快速记录',
                items: [task('e', '实现 · 本地缓存', '已完成')] }

test('filters pending work, keeps ancestors, switches project and reloads', async () => {
  const snapshot = { time: '2026-08-12T09:41:00', groups: [atlas, notes] }
  const host = mockHost({ requests: { 'tree.get': () => snapshot } })
  const view = await mount(panel, { host })
  const tree = { type: 'Tree' }
  assert.deepEqual(view.errors, [])
  assert.ok(view.expandedOf(tree).includes('b'))
  await view.collapse(tree, 'b')
  assert.ok(!view.expandedOf(tree).includes('b'))
  await view.expand(tree, 'b')
  await view.press({ text: '需处理 2' })
  assert.ok(!JSON.stringify(view.tree()).includes('结果排序'))
  await view.selectItem(tree, 'c')
  assert.ok(view.find({ text: '审查 · 空结果提示 · 待确认 · search' }))
  await view.select({ type: 'Select' }, 'Notes')
  assert.ok(JSON.stringify(view.tree()).includes('本地缓存'))
  snapshot.groups = []
  await view.post('tree.changed', null)
  assert.ok(view.find({ text: '暂无已关联的派工' }))
  assert.deepEqual(view.errors, [])
  assert.deepEqual(view.refusals, [])
  await view.unmount()
})
