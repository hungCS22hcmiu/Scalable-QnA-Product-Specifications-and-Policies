import { useSyncExternalStore } from 'react'

// The session log: every question this browser asked, for any product, in any tab, during ONE run of the
// gateway. It lives in localStorage so a second tab (the #/log page) sees the questions asked in the
// product tab, and the window `storage` event tells it when another tab adds or clears an entry.
//
// One gateway run: every entry carries `boot`, the gateway's /stats boot_id when it was asked. syncBoot()
// (called on every /stats poll) drops the entries of an EARLIER run. Clearing the cache needs the gateway
// stopped (make cache-reset), so a cleared cache always comes with a new boot_id and an empty log, like the
// cache console's counters.
//
// The stored value stays a plain array of entries. A tab still running an older bundle writes that same
// format, and its entries have no `boot`: those are ADOPTED into the current run, never dropped, so a
// stale tab cannot make a fresh tab wipe a question that was just asked.
//
// Every storage access is wrapped: storage can be missing or blocked, and then the log works from
// memory for this tab only.
// Versioned: a tab still running an earlier bundle keeps writing ITS key, and cannot wipe this one. Bump the
// suffix whenever the stored shape or its rules change.
const KEY = 'qna-session-log-v3'
const MAX = 500

let memory = null
let currentBoot = null
const listeners = new Set()

function parse(raw) {
  try {
    const v = raw ? JSON.parse(raw) : null
    if (Array.isArray(v)) return v
    if (v && Array.isArray(v.entries)) return v.entries // a short-lived { boot, entries } format
  } catch {
    // unreadable: start empty
  }
  return []
}

function read() {
  if (memory) return memory
  let raw = null
  try {
    raw = localStorage.getItem(KEY)
  } catch {
    // blocked: start empty
  }
  memory = parse(raw)
  return memory
}

function notify() {
  listeners.forEach((l) => l())
}

function write(entries) {
  memory = entries
  try {
    localStorage.setItem(KEY, JSON.stringify(entries))
  } catch {
    // blocked or full: keep the in-memory copy
  }
  notify()
}

// Re-read from storage first, so two tabs writing at once do not overwrite each other from stale memory.
function fresh() {
  try {
    memory = parse(localStorage.getItem(KEY))
  } catch {
    // keep memory
  }
  return read()
}

export function addLogEntry(entry) {
  const tagged = currentBoot ? { ...entry, boot: currentBoot } : entry
  write([...fresh(), tagged].slice(-MAX))
}

export function clearLog() {
  write([])
}

// Called with every /stats response. Entries of an earlier gateway run are dropped; entries with no run
// (asked before the first poll answered, or written by an older bundle) are adopted into this run. A
// missing boot_id (an older gateway) changes nothing. Writes only when something changed.
export function syncBoot(bootId) {
  if (!bootId) return
  currentBoot = bootId
  const list = fresh()
  let changed = false
  const next = []
  for (const e of list) {
    if (!e || typeof e !== 'object') {
      changed = true
    } else if (!e.boot) {
      next.push({ ...e, boot: bootId })
      changed = true
    } else if (e.boot === bootId) {
      next.push(e)
    } else {
      changed = true
    }
  }
  if (changed) write(next)
}

let attached = false
function onStorage(e) {
  // key === null means localStorage.clear() in another tab
  if (e.key !== null && e.key !== KEY) return
  memory = parse(e.newValue)
  notify()
}

const subscribe = (l) => {
  listeners.add(l)
  if (!attached) {
    try {
      window.addEventListener('storage', onStorage)
      attached = true
    } catch {
      // no window events: same-tab updates still work
    }
  }
  return () => {
    listeners.delete(l)
    if (listeners.size === 0 && attached) {
      window.removeEventListener('storage', onStorage)
      attached = false
    }
  }
}

export const useSessionLog = () => useSyncExternalStore(subscribe, read)
