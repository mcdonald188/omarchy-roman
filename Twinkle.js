function controlPreset(randomize, random = Math.random) {
    function tenth(low, high) {
        return (low + Math.floor(random() * (high - low + 1))) / 10
    }
    return {
        twinkleIntensity: randomize ? tenth(3, 30) : 1,
        twinklePace: randomize ? tenth(5, 18) : 1,
        twinkleBloom: randomize ? tenth(6, 10) : 1
    }
}

function gain(level) {
    const i = Math.max(0, Math.min(3, level))
    return i <= 1 ? 2 * i : 2 + 0.5 * (i - 1)
}

function mix(n) {
    n = Math.imul(n ^ (n >>> 16), 0x7feb352d)
    n = Math.imul(n ^ (n >>> 15), 0x846ca68b)
    return (n ^ (n >>> 16)) >>> 0
}

function routeSeed(id, output) {
    const key = id + "/" + output
    let hash = 0
    for (let i = 0; i < key.length; ++i)
        hash = Math.imul(hash, 31) + key.charCodeAt(i)
    return mix(hash)
}

function unit(key) {
    return mix(key) / 4294967296
}

function tourPeriod(count) {
    return count === 1 ? 6.2 : count * 3
}

function logicalTime(seconds, seed, count, period = tourPeriod(count)) {
    const phase = unit(seed) * 2 * Math.PI
    // Speed stays between 0.82 and 1.18 logical seconds per second.
    return seconds + period * unit(seed + 1)
        + 1.6 * Math.sin(seconds / 16 + phase)
        + 0.56 * Math.sin(seconds / 7 + 3 * phase)
}

function ease(x) {
    return x * x * (3 - 2 * x)
}

function entryGain(elapsed) {
    return ease(Math.max(0, Math.min(1, elapsed / 1.4)))
}

function route(seconds, seed, stars) {
    const primary = Math.min(7, stars.length)
    const waves = new Array(stars.length).fill(0)
    if (primary) sample(seconds, seed, stars, waves, 0, primary)
    if (stars.length > primary)
        sample(seconds, mix(seed ^ 0x51a7c3ed), stars, waves, primary, stars.length - primary)
    return waves
}

function sample(seconds, seed, stars, waves, first, count) {
    const ambient = first > 0
    const beat = ambient ? 2.4 : 3
    const jitter = ambient ? 1 : 0.7
    // A lone ambient star rests between visits. Four starts span at
    // least 3 beats minus jitter, longer than either layer's longest pulse.
    const period = ambient ? beat * Math.max(2, count) : tourPeriod(count)
    const time = logicalTime(seconds, seed, count, period)
    const loop = Math.floor(time / period)
    // Offsets are positive. Only the preceding loop can have tails.
    for (let pass = loop - 1; pass <= loop; ++pass) {
        const base = mix(seed + pass)
        const local = time - pass * period
        for (let index = 0; index < count; ++index) {
            const key = base + 8 * index
            const offset = jitter * unit(key)
            const age = local - beat * index - offset
            if (age <= 0 || age >= 5.7) continue
            let duration = ambient ? 2.9 + unit(key + 1) : 4.9 + 0.8 * unit(key + 1)
            if (count <= 2) {
                // Leave a full tick at maximum pace before this star returns.
                const nextOffset = jitter * unit(mix(seed + pass + 1) + 8 * index)
                duration = Math.min(duration, period + nextOffset - offset - 0.22)
            }
            if (age >= duration) continue
            const t = age / duration
            const peak = 0.36 + 0.26 * unit(key + 2)
            const x = t < peak ? t / peak : (1 - t) / (1 - peak)
            const eased = ease(x)
            const shape = eased + (unit(key + 3) - 0.5) * eased * (1 - eased)
            const strength = ambient ? 0.22 + 0.12 * unit(key + 4) : stars[index].anchor === false
                ? 0.58 + 0.28 * unit(key + 4) : 0.76 + 0.24 * unit(key + 4)
            waves[first + index] = shape * strength
        }
    }
}

function amplitude(radius) {
    return 0.65 + 0.35 * Math.min(1, radius / 120)
}

function haloScale(value) {
    return 0.94 + 0.06 * value
}
