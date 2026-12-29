const assert = require("node:assert/strict")
const fs = require("node:fs")
const vm = require("node:vm")
const context = vm.createContext({})
vm.runInContext(fs.readFileSync(__dirname + "/../Twinkle.js", "utf8"), context)
const {routeSeed, logicalTime, route, gain, haloScale, amplitude} = context
const stars = Array.from({length: 7}, (_, i) => ({anchor: [0, 3, 5].includes(i)}))
const full = stars.map(s => ({...s, ambient: false})).concat(
    Array.from({length: 5}, () => ({anchor: false, ambient: true})))
const seed = routeSeed("photo", "DP-1")
assert.equal(seed, routeSeed("photo", "DP-1"))
for (const other of [routeSeed("photo", "DP-2"), routeSeed("other", "DP-1")])
    assert.notEqual(logicalTime(0, seed, 7), logicalTime(0, other, 7))
assert.equal(route(1, seed, []).length, 0)
assert.equal(amplitude(120), 1)
assert.equal(amplitude(160), 1)
assert.equal(amplitude(60), 0.825)
assert.deepEqual([-1, 0, 0.5, 1, 2, 3, 4].map(gain), [0, 0, 1, 2, 2.5, 3, 3])
for (let i = 0; i <= 30; i++) {
    const g = gain(i / 10)
    assert.ok(g >= 0 && g <= 3 && g >= gain((i - 1) / 10))
}

// Exercise the actual QML gates and per-delegate selection as JS expressions.
const qml = fs.readFileSync(__dirname + "/../Service.qml", "utf8")
const can = qml.split("bool canTwinkle: ")[1].split("\n")[0]
const defaults = {twinkleIntensity: 1, twinklePace: 1, twinkleBloom: 1}
assert.deepEqual({...context.controlPreset(false, () => assert.fail())}, defaults)
const upper = 1 - Number.EPSILON / 2
for (const [key, min, max] of [["twinkleIntensity", 3, 30], ["twinklePace", 5, 18], ["twinkleBloom", 6, 10]]) {
    for (let n = min; n <= max; ++n) {
        const sample = (n - min + 0.5) / (max - min + 1)
        assert.equal(context.controlPreset(true, () => sample)[key], n / 10)
    }
    assert.equal(context.controlPreset(true, () => 0)[key], min / 10)
    assert.equal(context.controlPreset(true, () => upper)[key], max / 10)
}

// Execute the Key handlers and service functions with a counted save timer.
const widget = fs.readFileSync(__dirname + "/../BarWidget.qml", "utf8")
const rotation = vm.createContext({})
vm.runInContext(fs.readFileSync(__dirname + "/../Rotation.js", "utf8"), rotation)
const initial = {...defaults, twinkleIntensity: 0, enabled: true, current: {A: "one"},
    outgoing: {}, pins: {B: "three"}, favorites: ["two"], lastShownAt: {},
    fitMode: "fit", intervalSec: 180, showCaption: false}
let saves = 0
const svc = vm.createContext({Twinkle: context, Rotation: rotation, prefs: structuredClone(initial),
    displays: [{name: "A"}], catalog: [{id: "one"}, {id: "two"}], twinkleTime: 42.5,
    save: {restart() { ++saves }}})
for (const name of ["changed", "applyTwinklePreset", "advance", "shuffle"]) {
    const body = qml.split("  function " + name + "(")[1].split("\n  }")[0]
    vm.runInContext("function " + name + "(" + body + "\n}", svc)
}
function click(label) {
    const handler = widget.split('label: strings.t("' + label + '")')[1].split("onClicked: ")[1].split(" }")[0]
    vm.runInNewContext(handler, {root: {svc}})
}
const gate = widget.split('label: strings.t("twinkleDefaults")')[0].split("enabled: ").at(-1).split("\n")[0]
for (const [active, reduceMotion] of [[false, false], [true, true], [true, false]]) {
    svc.active = active
    svc.canTwinkle = vm.runInNewContext(can, {active, hasStars: true, Style: {reduceMotion}})
    assert.equal(vm.runInNewContext(gate, {root: {svc}}), active && !reduceMotion)
    if (!svc.canTwinkle) {
        click("twinkleDefaults")
        click("shuffleTwinkle")
        assert.equal(saves, 0)
    }
}
const before = svc.prefs
const draws = [0, upper, 0.5]
context.draw = () => draws.shift()
vm.runInContext("Math.random = draw", context)
click("shuffleTwinkle")
assert.equal(draws.length, 0)
assert.deepEqual(before, initial)
const shuffled = {twinkleIntensity: 0.3, twinklePace: 1.8, twinkleBloom: 0.8}
assert.deepEqual({...svc.prefs}, {...initial, ...shuffled})
draws.push(0, upper, 0.5)
click("shuffleTwinkle")
assert.equal(saves, 1)
assert.equal(svc.twinkleTime, 42.5)
click("twinkleDefaults")
assert.deepEqual({...svc.prefs}, {...initial, ...defaults})
click("twinkleDefaults")
assert.equal(saves, 2)
assert.equal(svc.twinkleTime, 42.5)
draws.push(0, upper, 0.5)
click("shuffleTwinkle")
click("shuffle")
assert.equal(svc.prefs.current.A, "two")
for (const key of Object.keys(shuffled)) assert.equal(svc.prefs[key], shuffled[key])

const running = qml.split("id: pulse")[1].split("running: ")[1].split("onTriggered:")[0]
const wave = new vm.Script(qml.split("real wave: ")[1].split("\n")[0])
const tickClock = new vm.Script(qml.split("id: pulse")[1].split("onTriggered: ")[1].split("\n")[0])
const scale = new vm.Script(qml.match(/scale: (Twinkle\.haloScale.*)/)[1])
const clock = vm.createContext({root: {twinkleTime: 0, prefs: {}}, interval: 100, Twinkle: context})
function advance(pace) {
    clock.root.prefs.twinklePace = pace
    return tickClock.runInContext(clock)
}
let elapsed = 0
for (let i = 0; i < 100; i++) assert.equal(advance(1), elapsed += 0.1)
for (const pace of [1.8, 0.5, 1.3, 1]) {
    elapsed += pace / 10
    assert.ok(Math.abs(advance(pace) - elapsed) < 1e-12)
}
for (let i = 0; i <= 100; ++i) {
    clock.wave = i / 100
    for (const bloom of [0.6, 0.7, 0.8, 0.9, 1]) {
        clock.root.prefs.twinkleBloom = bloom
        const size = scale.runInContext(clock)
        assert.equal(size, haloScale(clock.wave) * bloom)
        assert.ok(size <= 1)
    }
}
for (const reduceMotion of [true, false]) {
    const canTwinkle = vm.runInNewContext(can, {active: true, hasStars: true, Style: {reduceMotion}})
    for (const twinkleIntensity of [0, 1]) {
        const root = {canTwinkle, displays: [{name: "DP-1"}], catalog: [{id: "photo", stars: full}],
            prefs: {twinkleIntensity, current: {"DP-1": "photo"}}}
        assert.equal(vm.runInNewContext(running, {root}), !reduceMotion && twinkleIntensity > 0)
    }
}

// Exercise the frame bindings through loading, crossfade and resume.
const points = new vm.Script(qml.split("var points: ")[1].split("readonly property")[0])
const changed = new vm.Script(qml.split("onPointsChanged: {")[1].split("}")[0])
const entry = new vm.Script(qml.split("real entryGain: ")[1].split("\n")[0])
const waves = new vm.Script(qml.split("var waves: ")[1].split("\n")[0])
const front = {status: 1, photoData: {stars: full}}, incoming = {status: 1, photoData: {stars: full}}
const buffers = {front, pending: null}, fade = {running: false}, pulse = {running: true}
const view = vm.createContext({buffers, fade, pulse, Image: {Ready: 1}, root: {twinkleTime: 10},
    routeStart: -1, routeSeed: seed, Twinkle: context, visible: true})
function checkFrame(frame, enabled, expectedGain) {
    view.frame = frame
    view.routeStart = frame.routeStart ?? -1
    view.points = points.runInContext(view)
    assert.equal(view.points.length, enabled ? full.length : 0)
    changed.runInContext(view)
    frame.routeStart = view.routeStart
    if (!enabled) assert.equal(frame.routeStart, -1)
    frame.entryGain = entry.runInContext(view)
    assert.ok(Math.abs(frame.entryGain - expectedGain) < 1e-12)
    frame.waves = waves.runInContext(view)
    assert.equal(frame.waves.length, view.points.length)
    const current = route(view.root.twinkleTime, seed, full)
    for (view.index = 0; view.index < full.length; ++view.index)
        assert.equal(wave.runInContext(view), current[view.index] * frame.entryGain)
}
checkFrame(front, true, 0)
view.root.twinkleTime += 2
checkFrame(front, true, 1)
buffers.pending = incoming
checkFrame(front, false, 0)
checkFrame(incoming, false, 0)
fade.running = true
buffers.front = incoming
buffers.pending = null
checkFrame(front, false, 0)
checkFrame(incoming, false, 0)
fade.running = false
checkFrame(incoming, true, 0)
view.root.twinkleTime += 0.7
checkFrame(incoming, true, 0.5)
view.root.twinkleTime += 0.7
checkFrame(incoming, true, 1)
pulse.running = false
checkFrame(incoming, false, 0)
pulse.running = true
checkFrame(incoming, true, 0)

assert.equal(context.tourPeriod(7), 21)
assert.equal(context.tourPeriod(2), 6)
assert.ok(context.tourPeriod(1) >= 5.7)
assert.ok(4.9 / (1.18 * 1.8) > 2.2)
const images = require("../stars.json").images
assert.equal(images.length, 25)
function trace(stars, seed, pace, stats) {
    const count = stars.length
    const events = [], pending = Array(count).fill(null)
    clock.root.twinkleTime = 0
    let previous = route(0, seed, stars)
    let time = logicalTime(0, seed, count)
    let overlaps = 0, triples = 0
    for (let tick = 1; tick <= 2000; ++tick) {
        const seconds = advance(pace)
        const now = logicalTime(seconds, seed, count)
        assert.ok(now > time && now - time <= 1.18 * pace / 10)
        // Bracket each wrap more tightly than the 10 Hz sampling interval.
        const period = context.tourPeriod(count)
        const boundary = Math.floor(now / period) * period
        if (time < boundary) {
            let lo = seconds - pace / 10, hi = seconds
            for (let k = 0; k < 24; ++k) {
                const mid = (lo + hi) / 2
                if (logicalTime(mid, seed, count) < boundary) lo = mid
                else hi = mid
            }
            const before = route(lo, seed, stars), after = route(hi, seed, stars)
            if (count > 1) assert.ok(after[count - 1] > 0)
            for (let i = 0; i < count; ++i)
                assert.ok(Math.abs(before[i] - after[i]) < 1e-7)
        }
        time = now
        const values = route(seconds, seed, stars)
        assert.equal(values.length, count)
        if (tick % 100 === 0) assert.deepEqual(values, route(seconds, seed, stars))
        const active = values.filter(v => v > 0).length
        assert.ok(active <= 3 && (count === 1 || active >= 1))
        if (active > 1) ++overlaps
        if (active === 3) ++triples
        stats.maxActive = Math.max(stats.maxActive, active)
        for (let i = 0; i < count; ++i) {
            const v = values[i]
            assert.ok(v >= 0 && v <= 1)
            const step = Math.abs(v - previous[i])
            assert.ok(step < 0.22)
            stats.maxStep = Math.max(stats.maxStep, step)
            if (v && !previous[i]) {
                if (count > 1) assert.ok(values[(i + count - 1) % count] > 0)
                pending[i] = {index: i, time, samples: []}
                events.push(pending[i])
            }
            const event = pending[i]
            if (!event) continue // Ignore pulses already underway at tick zero.
            if (v) {
                event.samples.push(v)
                continue
            }
            pending[i] = null
            const samples = event.samples
            assert.ok(samples.length >= 22)
            assert.ok(time - event.time >= 4.9 - 0.22 && time - event.time <= 5.7 + 0.22)
            const peak = Math.max(...samples)
            const pos = samples.indexOf(peak)
            const anchor = stars[i].anchor !== false
            assert.ok(peak >= (anchor ? 0.75 : 0.57) && peak <= (anchor ? 1 : 0.86))
            for (let k = 1; k < samples.length; ++k)
                assert.ok(k <= pos ? samples[k] >= samples[k - 1] : samples[k] <= samples[k - 1])
            event.metrics = [samples.length, pos / samples.length, peak]
            stats.minTicks = Math.min(stats.minTicks, samples.length)
        }
        previous = values
    }
    if (count > 1) assert.ok(overlaps > 1000 && triples < 100)
    assert.ok(events.length >= count * 4)
    for (let i = 1; i < events.length; ++i) {
        assert.equal(events[i].index, (events[i - 1].index + 1) % count)
        if (count > 1) {
            const spacing = events[i].time - events[i - 1].time
            assert.ok(spacing >= 2.3 - 0.22 && spacing <= 3.7 + 0.22)
        }
    }
    for (let i = 0; i < count; ++i) {
        const visits = events.filter(e => e.index === i && e.metrics)
        for (let j = 0; j < 3; ++j)
            assert.ok(new Set(visits.map(e => e.metrics[j])).size > 1)
    }
}
function traceAmbient(points, seed, pace) {
    const count = points.length - 7
    const starts = [], peaks = Array(count).fill(0)
    let previous = route(0, seed, points)
    for (let tick = 1; tick <= 2000; ++tick) {
        const seconds = tick * pace / 10
        const values = route(seconds, seed, points)
        assert.deepEqual(values.slice(0, 7), route(seconds, seed, points.slice(0, 7)))
        assert.equal(values.length, points.length)
        assert.ok(values.filter(Boolean).length <= 6)
        assert.ok(values.slice(7).filter(Boolean).length <= 3)
        for (let i = 7; i < points.length; ++i) {
            const value = values[i]
            assert.ok(value >= 0 && value <= 0.34)
            assert.ok(Math.abs(value - previous[i]) < 0.12)
            peaks[i - 7] = Math.max(peaks[i - 7], value)
            if (value && !previous[i]) {
                const last = starts.at(-1)
                if (last) {
                    assert.equal(i - 7, (last.index + 1) % count)
                    const spacing = seconds - last.seconds
                    const beat = count === 1 ? 4.8 : 2.4
                    assert.ok(spacing >= (beat - 1) / 1.18 - 0.18)
                    assert.ok(spacing <= (beat + 1) / 0.82 + 0.18)
                }
                starts.push({seconds, index: i - 7})
            }
        }
        previous = values
    }
    assert.ok(starts.length >= 4 * count && peaks.every(v => v >= 0.216))
}
for (const pace of [0.5, 1.8]) {
    const stats = {maxActive: 0, maxStep: 0, minTicks: Infinity}
    for (const image of images) {
        assert.ok(image.stars.length >= 7 && image.stars.length <= 12)
        const imageSeed = routeSeed(image.id, "DP-1")
        trace(image.stars.slice(0, 7), imageSeed, pace, stats)
        if (image.stars.length > 7) traceAmbient(image.stars, imageSeed, pace)
    }
    console.log("25 routes, 200 seconds each", pace, stats)
    for (let count = 1; count <= 5; ++count)
        traceAmbient(full.slice(0, 7 + count), seed, pace)
    for (const count of [1, 2])
        trace(Array.from({length: count}, () => ({})), seed, pace, {...stats})
}
