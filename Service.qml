pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.Commons
import "Rotation.js" as Rotation
import "Redraw.js" as Redraw
import "Twinkle.js" as Twinkle

Item {
  id: root
  property var shell: null
  property var manifest: null
  readonly property string helper: decodeURIComponent(String(Qt.resolvedUrl("bin/roman.py")).replace(/^file:\/\//, ""))
  property var prefs: null
  property var catalog: []
  property bool catalogLoaded: false
  property bool failed: false
  property bool saveFailed: false
  property bool dirty: false
  property int cursor: 0
  property int crossfadeMs: 3200
  readonly property bool ready: prefs !== null && catalogLoaded && !failed
  readonly property bool active: ready && prefs.enabled && catalog.length > 0
  readonly property bool hasStars: catalog.some(item => item.stars && item.stars.length > 0)
  readonly property bool canTwinkle: active && hasStars && !Style.reduceMotion
  property real twinkleTime: 0
  readonly property var displays: Array.from(Quickshell.screens).filter(function(screen, index, all) {
    if (!screen || !screen.name) return false
    const name = screen.name
    return /^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$/.test(name) &&
      !name.includes("..") && !(name in {}) && name !== "prototype" &&
      all.findIndex(other => other && other.name === name) === index
  }).sort((a,b) => a.x - b.x || a.y - b.y).slice(0, 64)

  property var redrawState: ({mode: null, prior: null, status: "checking"})
  property var redrawAction: null
  readonly property bool redrawBusy: redrawAction !== null || redrawProcess.running

  function requestRedraw(visiblePanel, clicked) {
    const action = Redraw.request(visiblePanel, redrawBusy, redrawState, clicked)
    if (!action) return
    redrawAction = action
    redrawProcess.command = ["/usr/bin/python3", "-I", helper].concat(action)
    redrawTimeout.restart()
    redrawProcess.running = true
  }

  Timer {
    id: redrawTimeout
    interval: 5000
    onTriggered: {
      if (redrawProcess.running) redrawProcess.signal(9)
      root.redrawState = {mode: null, prior: null, status: "error"}
      root.redrawAction = null
    }
  }

  Process {
    id: redrawProcess
    stdout: StdioCollector { id: redrawOutput; waitForEnd: true }
    onExited: function(code, status) {
      if (!root.redrawAction) return
      redrawTimeout.stop()
      root.redrawState = Redraw.result(root.redrawState, root.redrawAction,
                                       code, status === 0 ? redrawOutput.text : "")
      root.redrawAction = null
    }
  }

  function configure(settings) {
    crossfadeMs = Rotation.fadeDuration(settings)
  }

  function itemFor(name) {
    return active ? catalog.find(item => item.id === prefs.current[name]) || null : null
  }

  function sourcePageFor(name) {
    const item = itemFor(name)
    return item ? item.source_page : ""
  }

  function openSource(name) {
    // Only the helper's validated page for the current display assignment can reach the opener.
    const url = sourcePageFor(name)
    if (url) Qt.openUrlExternally(url)
  }

  function changed(patch) {
    prefs = Object.assign({}, prefs, patch)
    dirty = true
    save.restart()
  }

  function synchronize(restarting) {
    if (!ready || !catalog.length) return
    const now = Date.now()
    const names = displays.map(screen => screen.name)
    Rotation.reconcile(prefs, names, catalog, now, restarting)
    for (const name of names) {
      if (!prefs.current[name]) Rotation.advance(prefs, name, catalog, now, Math.random)
    }
    changed()
  }

  function toggleWallpapers() {
    if (!ready || !catalog.length) return
    prefs.enabled = !prefs.enabled
    synchronize(false)
  }

  function advance(name) {
    if (!active || !displays.some(screen => screen.name === name)) return
    if (Rotation.advance(prefs, name, catalog, Date.now(), Math.random)) changed()
  }

  function shuffle() {
    for (const screen of displays) advance(screen.name)
  }

  function settled(name, id, error) {
    if (!active || prefs.current[name] !== id) return
    if (error) {
      // No unverified fallback after a decode failure.
      failed = true
      return
    }
    if (prefs.outgoing[name]) {
      Rotation.retire(prefs, prefs.outgoing, name, Date.now())
      changed()
    }
  }

  function togglePin(name) {
    if (!active) return
    if (prefs.pins[name]) delete prefs.pins[name]
    else if (prefs.current[name]) prefs.pins[name] = prefs.current[name]
    synchronize(false)
  }

  function toggleFavorite(name) {
    const item = itemFor(name)
    if (!item) return
    const index = prefs.favorites.indexOf(item.id)
    if (index >= 0) prefs.favorites.splice(index, 1)
    else if (prefs.favorites.length < 1024) prefs.favorites.push(item.id)
    changed()
  }

  function favoritePool(only) {
    if (!ready || typeof only !== "boolean") return
    prefs.favoritesOnly = only
    changed()
  }

  function captions(show) {
    if (!ready || typeof show !== "boolean") return
    prefs.showCaption = show
    changed()
  }

  function applyTwinklePreset(randomize) {
    if (!canTwinkle) return
    const preset = Twinkle.controlPreset(randomize)
    if (Object.keys(preset).some(key => prefs[key] !== preset[key])) changed(preset)
  }

  function setTwinkleIntensity(value) {
    setTwinkleValue("twinkleIntensity", value, 0, 3)
  }

  function setTwinklePace(value) {
    setTwinkleValue("twinklePace", value, 0.5, 1.8)
  }

  function setTwinkleBloom(value) {
    setTwinkleValue("twinkleBloom", value, 0.6, 1)
  }

  function setTwinkleValue(key, value, minimum, maximum) {
    if (!canTwinkle || !Number.isFinite(value) || value < minimum || value > maximum) return
    const level = Math.round(value * 10) / 10
    if (prefs[key] === level) return
    prefs[key] = level
    changed()
  }

  function cadence(seconds) {
    if (!ready || ![60,180,300,600].includes(seconds)) return
    prefs.intervalSec = seconds
    changed()
  }

  function framing(mode) {
    if (!ready || !["fit","crop"].includes(mode)) return
    prefs.fitMode = mode
    changed()
  }

  onDisplaysChanged: synchronize(false)
  Component.onCompleted: {
    load.running = true
    deadline.start()
  }

  Timer {
    interval: Math.max(1000, Math.round((root.ready ? root.prefs.intervalSec : 300) * 1000 /
                                       Math.max(1, root.displays.length)))
    running: root.active && root.displays.length > 0
    repeat: true
    onTriggered: {
      const name = root.displays[root.cursor % root.displays.length].name
      root.cursor = (root.cursor + 1) % root.displays.length
      root.advance(name)
    }
  }

  Timer {
    id: pulse
    interval: 100
    repeat: true
    running: root.canTwinkle && root.prefs.twinkleIntensity > 0 && root.displays.some(screen =>
      root.catalog.some(item => item.stars && item.stars.length > 0 &&
        (item.id === root.prefs.current[screen.name] || item.id === root.prefs.outgoing[screen.name])))
    onTriggered: root.twinkleTime += interval / 1000 * root.prefs.twinklePace
  }

  Timer {
    id: deadline
    interval: 15000
    onTriggered: {
      root.failed = true
      load.running = false
      scan.running = false
    }
  }

  Process {
    id: load
    command: ["python3", "-I", root.helper, "read"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        if (!root || root.failed) return
        try {
          if (!text || text.length > 262144) throw Error()
          root.prefs = JSON.parse(text)
          scan.running = true
        } catch (e) { root.failed = true }
      }
    }
  }

  Process {
    id: scan
    command: ["python3", "-I", root.helper, "catalog"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        if (!root || root.failed) return
        deadline.stop()
        try {
          if (!text || text.length > 2097152) throw Error()
          root.catalog = JSON.parse(text)
          root.catalogLoaded = true
          root.synchronize(true)
        } catch (e) { root.failed = true }
      }
    }
  }

  Timer {
    id: save
    interval: 80
    onTriggered: {
      if (writer.running || !root.dirty) return
      writer.payload = JSON.stringify(root.prefs)
      root.dirty = false
      writer.stdinEnabled = true
      writer.running = true
      watchdog.restart()
    }
  }

  Timer {
    id: watchdog
    interval: 5000
    onTriggered: {
      root.saveFailed = true
      writer.running = false
    }
  }

  Process {
    id: writer
    property string payload
    command: ["python3", "-I", root.helper, "write"]
    onStarted: {
      write(payload)
      stdinEnabled = false
    }
    onExited: function(code) {
      watchdog.stop()
      root.saveFailed = code !== 0
      if (root.dirty) save.restart()
    }
  }

  Variants {
    model: root.active ? root.displays : []
    PanelWindow {
      id: surface
      required property var modelData
      readonly property string outputName: modelData ? modelData.name : ""
      readonly property var photo: root.itemFor(outputName)
      screen: modelData
      visible: !!photo && buffers.front !== null
      color: "black"
      anchors { top: true; bottom: true; left: true; right: true }
      exclusionMode: ExclusionMode.Ignore
      WlrLayershell.namespace: "ewyn-roman-wallpaper"
      WlrLayershell.layer: WlrLayer.Bottom
      WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
      mask: Region {}

      Item {
        id: buffers
        anchors.fill: parent
        clip: true
        property Image front: null
        property Image pending: null
        property string requested: surface.photo ? surface.photo.id : ""
        property bool initialized: false

        Component.onCompleted: {
          initialized = true
          queue()
        }
        onRequestedChanged: if (initialized) queue()

        function queue() {
          fade.stop()
          pending = null
          for (const slot of [first, second]) {
            if (!requested || front !== slot) {
              slot.opacity = 0
              slot.source = ""
              slot.photoData = null
            }
          }
          if (!requested) {
            front = null
            return
          }
          pending = front === first ? second : first
          pending.photoData = surface.photo
          pending.source = Qt.resolvedUrl("wallpapers/" + surface.photo.filename)
        }

        function finish() {
          const old = front
          front = pending
          pending = null
          front.opacity = 1
          if (old) {
            old.opacity = 0
            old.source = ""
            old.photoData = null
          }
          root.settled(surface.outputName, requested, false)
        }

        component Frame: Image {
          id: frame
          property var photoData: null
          anchors.fill: parent
          asynchronous: true
          cache: false
          opacity: 0
          z: buffers.pending === frame ? 2 : 1
          fillMode: root.prefs && root.prefs.fitMode === "fit" ? Image.PreserveAspectFit : Image.PreserveAspectCrop
          readonly property var points: pulse.running && frame.status === Image.Ready && frame.photoData
            && buffers.front === frame && !buffers.pending && !fade.running ? frame.photoData.stars || [] : []
          readonly property real routeSeed: photoData ? Twinkle.routeSeed(photoData.id, surface.outputName) : 0
          property real routeStart: -1
          onPointsChanged: {
            if (!points.length) routeStart = -1
            else if (routeStart < 0) routeStart = root.twinkleTime
          }
          readonly property real entryGain: routeStart < 0 ? 0 : Twinkle.entryGain(root.twinkleTime - routeStart)
          readonly property var waves: points.length ? Twinkle.route(root.twinkleTime, routeSeed, points) : []
          readonly property real levelGain: root.canTwinkle ? Twinkle.gain(root.prefs.twinkleIntensity) : 0
          Repeater {
            model: frame.points
            delegate: Item {
              id: star
              z: 1
              required property var modelData
              required property int index
              readonly property real radiusPx: Math.min(modelData.radius_px, 160) * frame.paintedWidth / 3840
              readonly property real centerX: (frame.width - frame.paintedWidth) / 2 + modelData.x * frame.paintedWidth
              readonly property real centerY: (frame.height - frame.paintedHeight) / 2 + modelData.y * frame.paintedHeight
              readonly property real amplitude: Twinkle.amplitude(modelData.radius_px)
              readonly property real wave: visible && index < frame.waves.length ? frame.waves[index] * frame.entryGain : 0
              transformOrigin: Item.Center
              scale: Twinkle.haloScale(wave) * root.prefs.twinkleBloom
              width: 2 * radiusPx
              height: width
              x: centerX - radiusPx
              y: centerY - radiusPx
              visible: radiusPx > 0 && centerX + radiusPx > 0 && centerX - radiusPx < frame.width
                && centerY + radiusPx > 0 && centerY - radiusPx < frame.height
              // Positive blooms leave the dim texture transparent.
              readonly property real modulation: frame.levelGain * amplitude * wave
              Image {
                anchors.fill: parent
                source: "effects/" + (star.modelData.texture || "twinkle-bright.png")
                smooth: true
                cache: true
                opacity: 0.195 * Math.max(0, star.modulation)
              }
              Image {
                anchors.fill: parent
                source: "effects/twinkle-dim.png"
                smooth: true
                cache: true
                opacity: 0.04 * Math.max(0, -star.modulation)
              }
            }
          }
          // A caption belongs to the same image buffer; it follows that image's
          // fade opacity rather than switching ahead of the actual pixels.
          Item {
            id: annotation
            z: 2
            visible: !!frame.photoData && !!root.prefs && root.prefs.showCaption !== false
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            anchors.leftMargin: Style.space(12)
            anchors.bottomMargin: Style.space(64)
            width: Math.max(0, Math.min(parent.width - Style.space(24), Style.space(540)))
            height: labels.implicitHeight
            // A small, fixed feathered texture improves contrast on dense star fields.
            // No border, opaque card, image analysis, or animated paint.
            Canvas {
              id: captionHalo
              width: 128
              height: 64
              x: -Style.space(24)
              y: -Style.space(14)
              opacity: {
                const profile = frame.photoData ? frame.photoData.caption_profile : "medium"
                const strength = profile === "strong" ? 1 : profile === "light" ? 0.52 : 0.78
                // Non-16:9 crops can move the art behind the caption; retain
                // adequate contrast without analyzing pixels at runtime.
                const aspect = frame.width / Math.max(1, frame.height)
                return Math.max(strength, aspect < 1.60 || aspect > 2 ? 0.90 : 0)
              }
              transform: Scale {
                origin.x: 0
                origin.y: 0
                xScale: (Math.min(annotation.width, Math.max(titleLabel.implicitWidth,
                        contextLabel.implicitWidth)) + Style.space(48)) / captionHalo.width
                yScale: (annotation.height + Style.space(28)) / captionHalo.height
              }
              onPaint: {
                const ctx = getContext("2d")
                ctx.clearRect(0, 0, 128, 64)
                // Two perpendicular alpha gradients form a feathered halo
                // with even contrast under the entire line, not an opaque card.
                ctx.save()
                const across = ctx.createLinearGradient(0, 0, 128, 0)
                across.addColorStop(0, "rgba(5,9,15,0)")
                across.addColorStop(0.08, "rgba(5,9,15,0.84)")
                across.addColorStop(0.92, "rgba(5,9,15,0.84)")
                across.addColorStop(1, "rgba(5,9,15,0)")
                ctx.fillStyle = across
                ctx.fillRect(0, 0, 128, 64)
                ctx.globalCompositeOperation = "destination-in"
                const vertical = ctx.createLinearGradient(0, 0, 0, 64)
                vertical.addColorStop(0, "rgba(255,255,255,0)")
                vertical.addColorStop(0.22, "white")
                vertical.addColorStop(0.78, "white")
                vertical.addColorStop(1, "rgba(255,255,255,0)")
                ctx.fillStyle = vertical
                ctx.fillRect(0, 0, 128, 64)
                ctx.restore()
              }
            }
            Column {
              id: labels
              anchors.fill: parent
              spacing: Style.space(1)
              Text {
                id: titleLabel
                width: parent.width
                textFormat: Text.PlainText
                text: frame.photoData ? frame.photoData.title : ""
                font.family: Style.font.family
                font.pixelSize: Style.space(12)
                color: "#d5f4f7fb"
                style: Text.Raised
                styleColor: "#a6000000"
                elide: Text.ElideRight
              }
              Text {
                id: contextLabel
                width: parent.width
                textFormat: Text.PlainText
                text: frame.photoData ? frame.photoData.context_line : ""
                font.family: Style.font.family
                font.pixelSize: Style.space(10)
                color: "#c2e4ebf3"
                style: Text.Raised
                styleColor: "#a6000000"
                elide: Text.ElideRight
              }
            }
          }
          onStatusChanged: {
            if (buffers.pending !== frame) return
            if (status === Image.Error) root.settled(surface.outputName, buffers.requested, true)
            if (status === Image.Ready) {
              if (!buffers.front || !fade.duration) buffers.finish()
              else fade.restart()
            }
          }
        }
        Frame { id: first }
        Frame { id: second }
        NumberAnimation {
          id: fade
          target: buffers.pending
          property: "opacity"
          from: 0
          to: 1
          duration: Style.duration(root.crossfadeMs)
          easing.type: Easing.InOutSine
          onFinished: buffers.finish()
        }
      }
    }
  }
}
