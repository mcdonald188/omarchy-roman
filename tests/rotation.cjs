const assert = require("node:assert/strict")
const fs = require("node:fs")
const vm = require("node:vm")
const rotation = vm.createContext({})
vm.runInContext(fs.readFileSync(__dirname + "/../Rotation.js", "utf8"), rotation)
const { advance, retire, reconcile, fadeDuration } = rotation
assert.equal(fadeDuration({crossfadeMs: 2400, cooldownMinutes: 0}), 2400)
for (const bad of [null, "800", Infinity, -1, 10001]) {
  assert.equal(fadeDuration({crossfadeMs: bad}), 3200)
}
const fresh = () => ({enabled:true, current:{}, outgoing:{}, lastShownAt:{}, pins:{}})
const items = ["a","b","c"].map(id => ({id}))
const state = fresh()
const next = (name, now) => advance(state, name, items, now, () => 0)
assert(next("A", 0))
assert(next("B", 0))
state.pins.A = "a"
assert(!next("A", 1))
assert(next("B", 1))
assert(!next("C", 700000)) // outgoing still on screen
retire(state, state.outgoing, "B", 700000)
assert(!next("C", 1299999))
assert(next("C", 1300000))
reconcile(state, ["B","C"], items, 1300001, false)
assert(!next("D", 2000000)) // disconnected pin
assert(next("A", 2000000))
assert.equal(state.current.A, "a")
state.enabled = false
reconcile(state, ["A"], items, 2000001, false)
assert.equal(Object.keys(state.current).length, 0)
state.enabled = true
assert(!next("A", 2000002))
assert(next("A", 2600001))
delete state.pins.A
assert(next("A", 2600002))
reconcile(state, ["A"], items, 2601000, true)
assert.equal(state.lastShownAt.a, 2601000)
assert(!Object.keys(state.outgoing).length)

// Favorites filter remains subject to strict exclusion, pins and cooldown.
const favoriteState = fresh()
favoriteState.favoritesOnly = true
favoriteState.favorites = ["b"]
assert(advance(favoriteState, "A", items, 0, () => 0))
assert.equal(favoriteState.current.A, "b")
assert(!advance(favoriteState, "B", items, 1, () => 0))
favoriteState.pins.C = "c"
assert(advance(favoriteState, "C", items, 2, () => 0))
assert.equal(favoriteState.current.C, "c")
// Deterministic stress sweep with tiny pools, staggered completions and pins.
for (let size = 0; size <= 3; size++) {
  const s = fresh()
  const pool = items.slice(0, size)
  for (let i = 0; i < 10000; ++i) {
    const name = "DP-" + (i % 4)
    const now = i * 11003
    const before = s.current[name]
    if (i % 7 === 0 && before) s.pins[name] = before
    if (i % 11 === 0) delete s.pins[name]
    if (i % 3) retire(s, s.outgoing, name, now)
    if (advance(s, name, pool, now, () => (i % 100) / 100)) {
      const id = s.current[name]
      assert(id !== before && (!s.pins[name] || !before))
      assert(s.lastShownAt[id] === undefined || now - s.lastShownAt[id] >= 600000)
    }
    const visible = [...Object.values(s.current), ...Object.values(s.outgoing)]
    assert.equal(new Set(visible).size, visible.length)
  }
}
console.log("Rotation policy passed")
