import { atom, Button, IconButton, plugin, read, Row, Select, set, Stack, Text, Tree,
         type PanelContext, type TreeItem } from 'orca'

type Task = {
  id: string
  parent: string | null
  title: string
  workspace: string
  status: string
}
type Group = { project: string; bot: string; run: string; goal: string; items: Task[] }
type Snapshot = { time: string; groups: Group[] }

const data = atom<Snapshot | null>(null)
const failed = atom(false)
const project = atom('')
const attention = atom(false)
const selected = atom('')
const folded = atom<string[]>([])
let generation = 0

async function refresh() {
  const current = ++generation
  try {
    const snapshot = await plugin.request('tree.get') as Snapshot
    if (generation !== current) return
    set(data, snapshot)
    set(failed, false)
  } catch {
    if (generation === current) set(failed, true)
  }
}

export function setup(ctx: PanelContext) {
  ctx.subscriptions.push(plugin.on('tree.changed', refresh))
  void refresh()
}

const icons: Record<string, TreeItem['icon']> = {
  已完成: 'check', 运行中: 'play', 待确认: 'warning', 失败: 'error', 已停止: 'stop'
}

function needsHelp(task: Task) {
  return task.status === '待确认' || task.status === '失败'
}

function buildRows(groups: Group[], onlyHelp: boolean) {
  const items: TreeItem[] = []
  const branches: string[] = []
  const details = new Map<string, string>()
  for (const group of groups) {
    const root = group.run + '/' + group.project
    const ids = new Set(group.items.map(item => item.id))
    const byParent = new Map<string | null, Task[]>()
    for (const task of group.items) {
      const parent = task.parent && ids.has(task.parent) ? task.parent : null
      if (!byParent.has(parent)) byParent.set(parent, [])
      byParent.get(parent)!.push(task)
    }
    function child(task: Task): TreeItem[] {
      const children = (byParent.get(task.id) || []).flatMap(child)
      if (onlyHelp && !needsHelp(task) && !children.length) return []
      if (children.length) branches.push(task.id)
      details.set(task.id, task.title + ' · ' + task.status + ' · ' + task.workspace)
      return [{ key: task.id, label: task.title, icon: icons[task.status] || 'info',
                description: task.status, children }]
    }
    const children = (byParent.get(null) || []).flatMap(child)
    if (!children.length) continue
    const done = group.items.filter(t => t.status === '已完成').length
    items.push({ key: root, icon: 'bot', label: group.bot,
                 description: done + '/' + group.items.length, children })
    details.set(root, group.goal)
    branches.push(root)
  }
  return { items, branches, details }
}

export default function Panel() {
  const snapshot = read(data)
  const retry = <Button size="xs" variant="ghost" onPress={refresh}>刷新</Button>
  if (read(failed)) return <Stack gap="xs"><Text>读取快照失败</Text>{retry}</Stack>
  if (!snapshot) return <Text muted>正在读取派工…</Text>
  if (!snapshot.time) return <Stack gap="xs"><Text>请先运行 orca-codex sidebar-on</Text>{retry}</Stack>
  const names = [...new Set(snapshot.groups.map(g => g.project))]
  if (!names.length) return <Stack gap="xs"><Text muted>暂无已关联的派工</Text>{retry}</Stack>
  const current = names.includes(read(project)) ? read(project) : names[0]
  const groups = snapshot.groups.filter(g => g.project === current)
  const tasks = groups.flatMap(g => g.items)
  const count = tasks.filter(needsHelp).length
  const filter = read(attention)
  const { items, branches, details } = buildRows(groups, filter)
  const detail = details.get(read(selected))
  return <Stack gap="xs">
    <Row gap="xs" justify="between">
      <Select label="项目" labelHidden value={current}
        options={names.map(value => ({ value, label: value }))}
        onChange={value => { set(project, value); set(attention, false); set(selected, '') }} />
      <IconButton icon="refresh" label="重读快照" variant="ghost" size="xs" onPress={refresh} />
    </Row>
    <Row gap="xs" justify="between">
      <Button variant="ghost" size="xs" onPress={() => set(attention, !filter)}>
        {filter ? '显示全部' : '需处理 ' + count}
      </Button>
      <Text muted size="xs">{snapshot.time.slice(5, 16).replace('T', ' ')}</Text>
    </Row>
    {items.length ? <Tree label="派工" items={items} maxHeight="none"
      selected={detail ? read(selected) : undefined}
      expanded={branches.filter(key => !read(folded).includes(key))}
      onToggle={({ key, expanded }) => set(folded, expanded
        ? read(folded).filter(k => k !== key) : [...read(folded), key])}
      onSelect={({key}) => set(selected, key)} /> : <Text muted size="xs">暂无待确认或失败的任务</Text>}
    {detail ? <Text muted size="xs">{detail}</Text> : null}
  </Stack>
}
