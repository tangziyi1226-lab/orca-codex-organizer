# Orca · panel.tsx 逐行讲解

原文件 115 行，逐行解释其中 107 个非空行。保留原始行号，空白行用于排版。示例中的项目及路径由本机数据决定。

[类型和交互状态](#L1) · [刷新与订阅](#L22) · [状态图标](#L39) · [构建层级](#L47) · [渲染面板](#L79)


<a id="L1"></a>

## 类型和交互状态

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 1 | <code>import { atom, Button, IconButton, plugin, read, Row, Select, set, Stack, Text, Tree,</code> | 导入 Orca 提供的状态管理、布局与原生控件。 |
| 2 | <code>type PanelContext, type TreeItem } from 'orca'</code> | 引入面板生命周期和树节点的 TypeScript 类型。 |
| 4 | <code>type Task = {</code> | 声明面板展示一个派工所需的字段。 |
| 5 | <code>id: string</code> | 派工的唯一标识，用作树节点键。 |
| 6 | <code>parent: string &#124; null</code> | 父派工标识，空值代表直属主 Bot。 |
| 7 | <code>title: string</code> | Worker 执行的任务短名。 |
| 8 | <code>workspace: string</code> | 选中时可见的工作区简称。 |
| 9 | <code>status: string</code> | 中文状态，用于图标和过滤。 |
| 10 | <code>}</code> | 结束单个 Worker 的类型。 |
| 11 | <code>type Group = { project: string; bot: string; run: string; goal: string; items: Task[] }</code> | 定义同一轮运行的项目、主 Bot、目标和全部 Worker。 |
| 12 | <code>type Snapshot = { time: string; groups: Group[] }</code> | 定义快照时间与所有项目组。 |
| 14 | <code>const data = atom&lt;Snapshot &#124; null&gt;(null)</code> | 加载前用空值标识尚未取得快照。 |
| 15 | <code>const failed = atom(false)</code> | 控制读取失败提示。 |
| 16 | <code>const project = atom('')</code> | 记录用户选择的项目。 |
| 17 | <code>const attention = atom(false)</code> | 保存是否只查看需处理任务。 |
| 18 | <code>const selected = atom('')</code> | 记住选中的树节点。 |
| 19 | <code>const folded = atom&lt;string[]&gt;([])</code> | 保存用户主动折叠的分支。 |
| 20 | <code>let generation = 0</code> | 用请求序号识别并发刷新时的旧响应。 |

<a id="L22"></a>

## 刷新与订阅

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 22 | <code>async function refresh() {</code> | 定义手动和自动刷新共用的异步函数。 |
| 23 | <code>const current = ++generation</code> | 为新请求递增序号并记录本次编号。 |
| 24 | <code>try {</code> | 准备处理请求失败。 |
| 25 | <code>const snapshot = await plugin.request('tree.get') as Snapshot</code> | 向本地 Node.js 进程请求最新快照。 |
| 26 | <code>if (generation !== current) return</code> | 若已有更新的请求发出，丢弃迟到的响应。 |
| 27 | <code>set(data, snapshot)</code> | 更新面板数据并触发重新绘制。 |
| 28 | <code>set(failed, false)</code> | 读取成功后清除上次错误。 |
| 29 | <code>} catch {</code> | 捕获文件或插件通信错误。 |
| 30 | <code>if (generation === current) set(failed, true)</code> | 只显示最新那次请求的错误。 |
| 31 | <code>}</code> | 结束异常处理。 |
| 32 | <code>}</code> | 结束刷新函数。 |
| 34 | <code>export function setup(ctx: PanelContext) {</code> | 面板挂载时由 Orca 调用。 |
| 35 | <code>ctx.subscriptions.push(plugin.on('tree.changed', refresh))</code> | 订阅快照变化，并让宿主在卸载面板时释放订阅。 |
| 36 | <code>void refresh()</code> | 首次打开主动读取一次。 |
| 37 | <code>}</code> | 完成初始化。 |

<a id="L39"></a>

## 状态图标

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 39 | <code>const icons: Record&lt;string, TreeItem['icon']&gt; = {</code> | 建立状态到宿主图标的映射，类型与 Tree 组件兼容。 |
| 40 | <code>已完成: 'check', 运行中: 'play', 待确认: 'warning', 失败: 'error', 已停止: 'stop'</code> | 给五种明确状态分别选择完成、运行、警告、错误、停止图标。 |
| 41 | <code>}</code> | 结束图标表。 |
| 43 | <code>function needsHelp(task: Task) {</code> | 统一定义需处理筛选条件。 |
| 44 | <code>return task.status === '待确认' &#124;&#124; task.status === '失败'</code> | 只计入待确认和失败两种状态。 |
| 45 | <code>}</code> | 结束筛选函数。 |

<a id="L47"></a>

## 构建层级

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 47 | <code>function buildRows(groups: Group[], onlyHelp: boolean) {</code> | 将选中项目的派工数据转换为 Orca 原生树。 |
| 48 | <code>const items: TreeItem[] = []</code> | 收集顶层主 Bot 节点。 |
| 49 | <code>const branches: string[] = []</code> | 收集可展开节点的键。 |
| 50 | <code>const details = new Map&lt;string, string&gt;()</code> | 另存节点详情，使普通行保持紧凑。 |
| 51 | <code>for (const group of groups) {</code> | 逐组处理可见运行。 |
| 52 | <code>const root = group.run + '/' + group.project</code> | 用运行与项目生成唯一主节点键。 |
| 53 | <code>const ids = new Set(group.items.map(item =&gt; item.id))</code> | 收集本组内的有效派工 ID。 |
| 54 | <code>const byParent = new Map&lt;string &#124; null, Task[]&gt;()</code> | 建立父派工与其直属子项的映射。 |
| 55 | <code>for (const task of group.items) {</code> | 逐项建立父子关系。 |
| 56 | <code>const parent = task.parent &amp;&amp; ids.has(task.parent) ? task.parent : null</code> | 父节点在当前组内才挂在它下面，否则直接挂在主 Bot 下。 |
| 57 | <code>if (!byParent.has(parent)) byParent.set(parent, [])</code> | 首次遇到某父项时初始化其子列表。 |
| 58 | <code>byParent.get(parent)!.push(task)</code> | 将派工加入对应列表。 |
| 59 | <code>}</code> | 完成当前组索引。 |
| 60 | <code>function child(task: Task): TreeItem[] {</code> | 定义从单个 Worker 生成可见子树的函数。 |
| 61 | <code>const children = (byParent.get(task.id) &#124;&#124; []).flatMap(child)</code> | 递归构造子派工，先知道下级是否需要处理。 |
| 62 | <code>if (onlyHelp &amp;&amp; !needsHelp(task) &amp;&amp; !children.length) return []</code> | 筛选时只隐藏自身和后代都无需处理的行。 |
| 63 | <code>if (children.length) branches.push(task.id)</code> | 记录有可见子项的 Worker，允许折叠。 |
| 64 | <code>details.set(task.id, task.title + ' · ' + task.status + ' · ' + task.workspace)</code> | 为选中状态准备任务、运行状态与工作区。 |
| 65 | <code>return [{ key: task.id, label: task.title, icon: icons[task.status] &#124;&#124; 'info',</code> | 构建任务键、显示名与状态图标，未知状态使用提示图标。 |
| 66 | <code>description: task.status, children }]</code> | 让状态文字和嵌套子树一起显示。 |
| 67 | <code>}</code> | 完成 Worker 节点生成函数。 |
| 68 | <code>const children = (byParent.get(null) &#124;&#124; []).flatMap(child)</code> | 从没有可见上级的任务开始构造全部分支。 |
| 69 | <code>if (!children.length) continue</code> | 过滤后没有可见任务时跳过该主节点。 |
| 70 | <code>const done = group.items.filter(t =&gt; t.status === '已完成').length</code> | 对全组而非过滤结果计算完成数。 |
| 71 | <code>items.push({ key: root, icon: 'bot', label: group.bot,</code> | 以 Bot 图标和显示名创建主节点。 |
| 72 | <code>description: done + '/' + group.items.length, children })</code> | 展示完成数和派工总数，挂上可见子树。 |
| 73 | <code>details.set(root, group.goal)</code> | 主节点选中时显示这一轮的总目标。 |
| 74 | <code>branches.push(root)</code> | 把主节点加入可展开集合。 |
| 75 | <code>}</code> | 本轮的树构建结束。 |
| 76 | <code>return { items, branches, details }</code> | 同时返回可见节点、分支键和选中详情。 |
| 77 | <code>}</code> | 结束数据转换。 |

<a id="L79"></a>

## 渲染面板

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 79 | <code>export default function Panel() {</code> | 声明 Orca 调用的面板渲染入口。 |
| 80 | <code>const snapshot = read(data)</code> | 读取最近一次成功的快照。 |
| 81 | <code>const retry = &lt;Button size="xs" variant="ghost" onPress={refresh}&gt;刷新&lt;/Button&gt;</code> | 创建空状态和错误状态共用的刷新按钮。 |
| 82 | <code>if (read(failed)) return &lt;Stack gap="xs"&gt;&lt;Text&gt;读取快照失败&lt;/Text&gt;{retry}&lt;/Stack&gt;</code> | 读取失败时显示错误及重试入口。 |
| 83 | <code>if (!snapshot) return &lt;Text muted&gt;正在读取派工…&lt;/Text&gt;</code> | 首次响应抵达前显示加载中。 |
| 84 | <code>if (!snapshot.time) return &lt;Stack gap="xs"&gt;&lt;Text&gt;请先运行 orca-codex sidebar-on&lt;/Text&gt;{retry}&lt;/Stack&gt;</code> | 缺少快照文件时显示启用命令。 |
| 85 | <code>const names = [...new Set(snapshot.groups.map(g =&gt; g.project))]</code> | 按快照顺序列出不重复的项目。 |
| 86 | <code>if (!names.length) return &lt;Stack gap="xs"&gt;&lt;Text muted&gt;暂无已关联的派工&lt;/Text&gt;{retry}&lt;/Stack&gt;</code> | 有快照但缺少派工时显示空态。 |
| 87 | <code>const current = names.includes(read(project)) ? read(project) : names[0]</code> | 沿用有效选择，项目已消失时选第一个。 |
| 88 | <code>const groups = snapshot.groups.filter(g =&gt; g.project === current)</code> | 只保留当前项目的数据组。 |
| 89 | <code>const tasks = groups.flatMap(g =&gt; g.items)</code> | 合并当前项目各次运行中的 Worker 用于计数。 |
| 90 | <code>const count = tasks.filter(needsHelp).length</code> | 计算待确认和失败任务数量。 |
| 91 | <code>const filter = read(attention)</code> | 读取筛选开关。 |
| 92 | <code>const { items, branches, details } = buildRows(groups, filter)</code> | 生成当前应显示的树和详情。 |
| 93 | <code>const detail = details.get(read(selected))</code> | 用选中键读取仍可见的详情。 |
| 94 | <code>return &lt;Stack gap="xs"&gt;</code> | 使用窄间距纵向布局。 |
| 95 | <code>&lt;Row gap="xs" justify="between"&gt;</code> | 把项目选择和刷新按钮放进一行。 |
| 96 | <code>&lt;Select label="项目" labelHidden value={current}</code> | 为下拉框提供可访问标签并绑定当前项目。 |
| 97 | <code>options={names.map(value =&gt; ({ value, label: value }))}</code> | 用项目名构造可选项。 |
| 98 | <code>onChange={value =&gt; { set(project, value); set(attention, false); set(selected, '') }} /&gt;</code> | 切换项目时清除上一个项目的选择和筛选。 |
| 99 | <code>&lt;IconButton icon="refresh" label="重读快照" variant="ghost" size="xs" onPress={refresh} /&gt;</code> | 按钮重读现有快照，时间由后台任务决定。 |
| 100 | <code>&lt;/Row&gt;</code> | 结束项目选择行。 |
| 101 | <code>&lt;Row gap="xs" justify="between"&gt;</code> | 并排列出筛选入口和最近刷新时间。 |
| 102 | <code>&lt;Button variant="ghost" size="xs" onPress={() =&gt; set(attention, !filter)}&gt;</code> | 切换全部任务与需处理任务。 |
| 103 | <code>{filter ? '显示全部' : '需处理 ' + count}</code> | 显示可切换的操作或需处理数量。 |
| 104 | <code>&lt;/Button&gt;</code> | 结束筛选按钮。 |
| 105 | <code>&lt;Text muted size="xs"&gt;{snapshot.time.slice(5, 16).replace('T', ' ')}&lt;/Text&gt;</code> | 从本地 ISO 时间中提取月日与时分。 |
| 106 | <code>&lt;/Row&gt;</code> | 结束工具行。 |
| 107 | <code>{items.length ? &lt;Tree label="派工" items={items} maxHeight="none"</code> | 有结果时渲染原生树，使用面板自身的滚动区域。 |
| 108 | <code>selected={detail ? read(selected) : undefined}</code> | 只在详情仍存在时保留选中样式。 |
| 109 | <code>expanded={branches.filter(key =&gt; !read(folded).includes(key))}</code> | 默认展开所有未被用户折叠的分支。 |
| 110 | <code>onToggle={({ key, expanded }) =&gt; set(folded, expanded</code> | 监听展开与折叠事件。 |
| 111 | <code>? read(folded).filter(k =&gt; k !== key) : [...read(folded), key])}</code> | 展开时移出折叠表，收起时加入折叠表。 |
| 112 | <code>onSelect={({key}) =&gt; set(selected, key)} /&gt; : &lt;Text muted size="xs"&gt;暂无待确认或失败的任务&lt;/Text&gt;}</code> | 保存被点击的节点，筛选为空时给出说明。 |
| 113 | <code>{detail ? &lt;Text muted size="xs"&gt;{detail}&lt;/Text&gt; : null}</code> | 有选中内容才显示一行额外信息。 |
| 114 | <code>&lt;/Stack&gt;</code> | 结束纵向布局。 |
| 115 | <code>}</code> | 结束面板渲染。 |
