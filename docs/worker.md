# Orca · worker.mjs 逐行讲解

原文件 28 行，逐行解释其中 24 个非空行。保留原始行号，空白行用于排版。示例中的项目及路径由本机数据决定。

[数据源](#L1) · [读取快照](#L8) · [面板通信](#L19) · [资源释放](#L26)


<a id="L1"></a>

## 数据源

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 1 | <code>import { readFile } from 'node:fs/promises'</code> | 异步读取本地快照。 |
| 2 | <code>import { watchFile, unwatchFile } from 'node:fs'</code> | 导入监听和移除文件监听的 API。 |
| 3 | <code>import { homedir } from 'node:os'</code> | 获取运行 Orca 宿主的用户主目录。 |
| 4 | <code>import { join } from 'node:path'</code> | 用平台路径规则拼接文件名。 |
| 6 | <code>const file = join(homedir(), '.local/share/orca-codex-organizer/tree.json')</code> | 确定整理器输出的单个 tree.json 文件位置。 |

<a id="L8"></a>

## 读取快照

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 8 | <code>async function snapshot() {</code> | 定义面板请求最新数据时的处理函数。 |
| 9 | <code>try {</code> | 准备区分文件缺失和读取异常。 |
| 10 | <code>const data = JSON.parse(await readFile(file, 'utf8'))</code> | 按 UTF-8 读取文件并解析成 JSON。 |
| 11 | <code>if (!Array.isArray(data.groups)) throw new Error('Invalid snapshot')</code> | 校验顶层 groups 确实是数组。 |
| 12 | <code>return data</code> | 把有效对象返回给面板。 |
| 13 | <code>} catch (error) {</code> | 接收读文件或解析时产生的错误。 |
| 14 | <code>if (error.code === 'ENOENT') return { time: '', groups: [] }</code> | 文件尚未创建或已关闭时返回空态。 |
| 15 | <code>throw error</code> | 其余错误交由面板显示重试入口。 |
| 16 | <code>}</code> | 结束异常处理。 |
| 17 | <code>}</code> | 结束快照读取函数。 |

<a id="L19"></a>

## 面板通信

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 19 | <code>export default function activate(orca) {</code> | 由 Orca 在首次需要插件进程时启动。 |
| 20 | <code>orca.panels.handle('tree.get', snapshot)</code> | 把 tree.get 请求绑定到读快照函数。 |
| 21 | <code>watchFile(file, { interval: 3000, persistent: false }, () =&gt; {</code> | 每三秒检查一次文件元数据，监听本身不阻止进程退出。 |
| 22 | <code>orca.panels.post('tree.changed', null)</code> | 快照变化后通知打开的面板重新读取。 |
| 23 | <code>})</code> | 完成文件监听注册。 |
| 24 | <code>}</code> | 完成插件启动。 |

<a id="L26"></a>

## 资源释放

| 行 | 源码 | 这一行的作用 |
| ---: | --- | --- |
| 26 | <code>export function deactivate() {</code> | 宿主卸载插件时的清理入口。 |
| 27 | <code>unwatchFile(file)</code> | 移除当前文件的监听器。 |
| 28 | <code>}</code> | 结束清理。 |
