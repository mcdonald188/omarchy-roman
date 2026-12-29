// Session state only. A read can revoke ownership but never acquire it.
function request(visible, busy, state, clicked) {
  if (!visible || busy) return null
  if (!clicked) return ["redraw-read"]
  if (state.status !== "ok") return null
  if (state.mode === 1 || state.mode === 2)
    return ["redraw-switch", String(state.mode), "0"]
  if (state.mode === 0 && (state.prior === 1 || state.prior === 2))
    return ["redraw-switch", "0", String(state.prior)]
  return null
}

function result(previous, action, code, text) {
  let reply
  try {
    if (text && text.length <= 256) reply = JSON.parse(text)
  } catch (e) {}
  if (!reply || ![0, 1, 2].includes(reply.mode))
    return {mode: null, prior: null, status: "error"}

  const mode = reply.mode
  const switching = action[0] === "redraw-switch"
  const verified = code === 0 && reply.status === "ok" &&
    (!switching || String(mode) === action[2])
  let prior = mode === 0 ? previous.prior : null
  if (verified && switching && mode === 0) prior = Number(action[1])
  return {mode, prior, status: verified ? "ok" :
    reply.status === "conflict" ? "conflict" : "error"}
}
