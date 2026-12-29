const assert = require("node:assert/strict")
const fs = require("node:fs")
const vm = require("node:vm")
const source = name => fs.readFileSync(__dirname + "/../" + name, "utf8")
const context = vm.createContext({})
vm.runInContext(source("Redraw.js"), context)
const {request, result} = context
const read = ["redraw-read"]
const click = state => request(true, false, state, true)
const reply = (state, action, mode, status = "ok", code = 0) =>
  result(state, action, code, JSON.stringify({mode, status}))
const initial = {mode: null, prior: null, status: "checking"}
assert.equal(click(initial), null)
assert.equal(click(reply(initial, read, 0)), null)
for (const n of [1, 2]) {
  const off = reply(initial, read, n)
  for (const clicked of [false, true]) {
    assert.equal(request(false, false, off, clicked), null)
    assert.equal(request(true, true, off, clicked), null)
  }
  assert.deepEqual([...request(true, false, off, false)], read)
  const enable = click(off)
  assert.deepEqual([...enable], ["redraw-switch", String(n), "0"])
  const on = reply(off, enable, 0)
  const restore = click(reply(on, read, 0))
  assert.deepEqual([...restore], ["redraw-switch", "0", String(n)])
  assert.equal(reply(on, restore, n).prior, null)
  for (const changed of [reply(on, read, n), reply(on, restore, n, "conflict", 1),
                         result(on, read, 1, ""), result(on, read, 0, "bad")]) {
    assert.equal(changed.prior, null)
    assert.equal(click(reply(changed, read, 0)), null)
  }
  for (const failed of [reply(off, enable, 0, "error", 1), reply(off, enable, 0, "ok", 1),
                        reply(off, enable, n), reply(off, enable, true)]) {
    assert.equal(failed.prior, null)
    assert.equal(click(failed), null)
  }
}
const panel = source("BarWidget.qml")
assert.match(panel, /property bool advanced: false/)
assert.match(panel, /troubleshooting: opened && advanced && !!svc/)
assert.match(panel, /running: root.troubleshooting\s+onTriggered: .*requestRedraw\(root.troubleshooting, false\)/)
assert.match(panel, /onToggled: .*requestRedraw\(root.troubleshooting, true\)/)
assert.equal(panel.match(/requestRedraw\(/g).length, 2)
assert.equal(source("Service.qml").match(/requestRedraw\(/g).length, 1)
