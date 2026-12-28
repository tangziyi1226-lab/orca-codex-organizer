import { readFile } from 'node:fs/promises'
import { watchFile, unwatchFile } from 'node:fs'
import { homedir } from 'node:os'
import { join } from 'node:path'

const file = join(homedir(), '.local/share/orca-codex-organizer/tree.json')

async function snapshot() {
  try {
    const data = JSON.parse(await readFile(file, 'utf8'))
    if (!Array.isArray(data.groups)) throw new Error('Invalid snapshot')
    return data
  } catch (error) {
    if (error.code === 'ENOENT') return { time: '', groups: [] }
    throw error
  }
}

export default function activate(orca) {
  orca.panels.handle('tree.get', snapshot)
  watchFile(file, { interval: 3000, persistent: false }, () => {
    orca.panels.post('tree.changed', null)
  })
}

export function deactivate() {
  unwatchFile(file)
}
