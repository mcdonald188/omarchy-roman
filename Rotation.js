// Pure selection policy. An absent result means defer, even on manual requests.
function pick(items, state, screen, now, random) {
  const pin = state.pins[screen]
  if (state.outgoing[screen] || (pin && state.current[screen])) return null
  const blocked = Object.values(state.current).concat(Object.values(state.outgoing))
  const reserved = Object.values(state.pins)
  const pool = items.filter(function(item) {
    if (pin ? item.id !== pin : reserved.includes(item.id)) return false
    if (!pin && state.favoritesOnly && !state.favorites.includes(item.id)) return false
    if (blocked.includes(item.id)) return false
    const seen = state.lastShownAt[item.id]
    return seen === undefined || now - seen >= 600000
  })
  return pool.length ? pool[Math.floor(random() * pool.length)].id : null
}

function retire(state, map, screen, now) {
  const id = map[screen]
  if (id) state.lastShownAt[id] = now
  delete map[screen]
}

function reconcile(state, screens, items, now, restarting) {
  for (const name of Object.keys(state.outgoing)) {
    if (restarting || !state.enabled || !screens.includes(name))
      retire(state, state.outgoing, name, now)
  }
  for (const name of Object.keys(state.current)) {
    const id = state.current[name]
    if (!state.enabled || !screens.includes(name) || !items.some(item => item.id === id))
      retire(state, state.current, name, now)
  }
  for (const id of Object.keys(state.lastShownAt)) {
    if (now - state.lastShownAt[id] >= 600000) delete state.lastShownAt[id]
  }
}

function advance(state, screen, items, now, random) {
  if (!state.enabled) return false
  const id = pick(items, state, screen, now, random)
  if (!id) return false
  if (state.current[screen]) state.outgoing[screen] = state.current[screen]
  delete state.lastShownAt[id]
  state.current[screen] = id
  return true
}

function fadeDuration(settings) {
  const ms = settings && settings.crossfadeMs
  return Number.isInteger(ms) && ms >= 200 && ms <= 10000 ? ms : 3200
}
