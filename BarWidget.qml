pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as Controls
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Redraw.js" as Redraw

Panel {
  id: root
  moduleName: "ewyn.roman"
  ipcTarget: ""
  manageIpc: false
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight
  readonly property var svc: bar && bar.shell && typeof bar.shell.serviceFor === "function"
    ? bar.shell.serviceFor("ewyn.roman") : null
  readonly property var prefs: svc && svc.ready ? svc.prefs : null
  readonly property bool running: !!svc && svc.active
  readonly property int count: svc ? svc.catalog.length : 0
  onSvcChanged: if (svc) svc.configure(settings)
  onSettingsChanged: if (svc) svc.configure(settings)
  property bool advanced: false
  readonly property bool troubleshooting: opened && advanced && !!svc
  readonly property var redraw: svc ? svc.redrawState : null
  onOpenedChanged: if (!opened) advanced = false

  Timer {
    interval: 2000
    repeat: true
    triggeredOnStart: true
    running: root.troubleshooting
    onTriggered: if (root.svc) root.svc.requestRedraw(root.troubleshooting, false)
  }

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  component Readout: Text {
    textFormat: Text.PlainText
    font.family: Style.font.family
    font.pixelSize: Style.font.caption
    color: Commons.Color.popups.text
    wrapMode: Text.Wrap
  }

  component Key: Rectangle {
    id: key
    property string label
    property bool selected: false
    property bool accented: false
    signal clicked()
    implicitHeight: Math.max(Style.space(26), caption.implicitHeight + Style.space(6))
    implicitWidth: caption.implicitWidth + Style.space(16)
    radius: Style.cornerRadius
    opacity: enabled ? 1 : 0.45
    color: selected ? Commons.Color.accent
      : accented ? Qt.alpha(Commons.Color.accent, mouse.containsMouse ? 0.24 : 0.14)
      : Qt.alpha(Commons.Color.popups.text, mouse.containsMouse ? 0.16 : 0.07)
    Behavior on color { ColorAnimation { duration: Style.duration(120) } }
    Readout {
      id: caption
      anchors.centerIn: parent
      text: key.label
      color: key.selected ? Commons.Color.background : Commons.Color.popups.text
    }
    MouseArea {
      id: mouse
      anchors.fill: parent
      hoverEnabled: true
      cursorShape: Qt.PointingHandCursor
      onClicked: key.clicked()
    }
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰭎"
    active: root.running
    dimmed: !root.running
    activeColor: Commons.Color.accent
    tooltipText: strings.t("tooltip")
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.RightButton) {
        if (root.svc) root.svc.toggleWallpapers()
      } else root.toggle()
    }
  }

  KeyboardPanel {
    id: popup
    anchorItem: button
    bar: root.bar
    owner: root
    open: root.opened
    focusTarget: keys
    contentWidth: popup.fittedContentWidth(Style.space(490))
    contentHeight: popup.fittedContentHeight(column.implicitHeight)

    PanelKeyCatcher {
      id: keys
      anchors.fill: parent
      onCloseRequested: root.close()
      onTabRequested: function(direction) { root.switchPanel(direction) }
      onMoveRequested: function(dx, dy) {
        if (!dy) return
        const top = viewport.originY
        const bottom = top + Math.max(0, viewport.contentHeight - viewport.height)
        viewport.contentY = Math.max(top, Math.min(bottom, viewport.contentY + dy * Style.spacing.popupRowHeight))
      }
      onActivateRequested: if (root.svc) root.svc.toggleWallpapers()
      onTextKey: function(t) {
        if (!root.svc) return
        if (t.toLowerCase() === "t") root.svc.toggleWallpapers()
        if (t.toLowerCase() === "s") root.svc.shuffle()
      }

      Flickable {
        id: viewport
        anchors.fill: parent
        contentWidth: width
        contentHeight: column.implicitHeight
        flickableDirection: Flickable.VerticalFlick
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        WheelScroll { flickable: viewport }
        Controls.ScrollBar.vertical: Controls.ScrollBar {
          id: scrollBar
          policy: Controls.ScrollBar.AsNeeded
        }

        ColumnLayout {
          id: column
          width: viewport.width - scrollBar.width
          height: implicitHeight
          spacing: Style.space(10)
          Rectangle {
            Layout.fillWidth: true
            implicitHeight: hero.implicitHeight + Style.space(24)
            radius: Style.cornerRadius
            color: Qt.alpha(Commons.Color.accent, 0.07)
            border.color: Qt.alpha(Commons.Color.accent, 0.28)
            border.width: 1
            RowLayout {
              id: hero
              anchors.fill: parent
              anchors.margins: Style.space(12)
              spacing: Style.space(14)
              Item {
                Layout.preferredWidth: Style.space(44)
                Layout.preferredHeight: Style.space(44)
                Rectangle { anchors.fill: parent; radius: width/2; color: "transparent"; border.color: Qt.alpha(Commons.Color.accent, 0.6) }
                Rectangle { anchors.centerIn: parent; width: parent.width*0.58; height: width; radius: width/2; color: "transparent"; border.color: Commons.Color.accent }
                Rectangle { anchors.centerIn: parent; width: parent.width; height: 1; color: Qt.alpha(Commons.Color.accent, 0.35); rotation: -35 }
                Rectangle { anchors.centerIn: parent; width: Style.space(4); height: width; radius: width/2; color: Commons.Color.accent }
              }
              ColumnLayout {
                Layout.fillWidth: true
                spacing: Style.space(2)
                Readout { Layout.fillWidth: true; text: strings.t("title").toUpperCase(); font.bold: true; font.pixelSize: Style.font.title; font.letterSpacing: 2.0; color: Commons.Color.accent }
                Readout { Layout.fillWidth: true; text: strings.t("mission"); font.bold: true; font.letterSpacing: 0.8 }
                Readout {
                  Layout.fillWidth: true
                  opacity: 0.85
                  text: root.svc && root.svc.failed ? strings.t("error")
                    : !root.prefs ? strings.t("loading")
                    : !root.count ? strings.t("empty")
                    : strings.tn("count", root.count).arg(Commons.I18n.formatNumber(root.count))
                }
              }
              ToggleSwitch {
                enabled: !!root.prefs && root.count > 0
                checked: root.running
                onToggled: root.svc.toggleWallpapers()
              }
            }
          }
          Readout {
            visible: !!root.svc && root.svc.saveFailed
            text: strings.t("writeError")
          }
          Readout {
            visible: !!root.prefs && !root.prefs.enabled && root.count > 0
            text: strings.t("off")
          }
          PanelSeparator { visible: root.running; Layout.fillWidth: true }
          RowLayout {
            visible: root.running
            Readout { Layout.fillWidth: true; text: strings.t("rotate") }
            Repeater {
              model: [1,3,5,10]
              delegate: Key {
                required property int modelData
                label: strings.t("minutes").arg(Commons.I18n.formatNumber(modelData))
                selected: !!root.prefs && root.prefs.intervalSec === modelData * 60
                onClicked: root.svc.cadence(modelData * 60)
              }
            }
          }
          RowLayout {
            visible: root.running
            Readout { text: strings.t("frame") }
            Repeater {
              model: ["crop","fit"]
              delegate: Key {
                required property string modelData
                label: strings.t(modelData)
                selected: !!root.prefs && root.prefs.fitMode === modelData
                onClicked: root.svc.framing(modelData)
              }
            }
          }
          RowLayout {
            visible: root.running
            Layout.fillWidth: true
            enabled: !!root.svc && root.svc.canTwinkle
            opacity: enabled ? 1 : 0.5
            Readout { text: strings.t("twinkle") }
            PanelSlider {
              id: twinkle
              // Handle wheels above PanelSlider's MouseArea while leaving presses and drags to it.
              Item { anchors.fill: parent; WheelScroll { flickable: viewport } }
              Layout.fillWidth: true
              bar: root.bar
              minimum: 0
              maximum: 3
              tickCount: 4
              step: 0.1
              value: root.prefs ? root.prefs.twinkleIntensity : 0
              onMoved: function(next) {
                liveValue = Math.round(next * 10) / 10
                root.svc.setTwinkleIntensity(liveValue)
              }
              onReleased: function(next) { root.svc.setTwinkleIntensity(next) }
            }
            Readout { text: twinkle.value.toFixed(1) }
          }
          RowLayout {
            visible: root.running
            Layout.fillWidth: true
            enabled: !!root.svc && root.svc.canTwinkle
            opacity: enabled ? 1 : 0.5
            Readout { text: strings.t("pace") + " · " + strings.t("paceRange") }
            PanelSlider {
              id: pace
              Item { anchors.fill: parent; WheelScroll { flickable: viewport } }
              Layout.fillWidth: true
              bar: root.bar
              minimum: 0.5
              maximum: 1.8
              step: 0.1
              value: root.prefs ? root.prefs.twinklePace : 1
              Accessible.role: Accessible.Slider
              Accessible.name: strings.t("pace") + " " + value.toFixed(1) + "×"
              Accessible.description: strings.t("paceRange")
              onMoved: function(next) {
                liveValue = Math.round(next * 10) / 10
                root.svc.setTwinklePace(liveValue)
              }
              onReleased: function(next) { root.svc.setTwinklePace(next) }
            }
            Readout { text: pace.value.toFixed(1) + "×" }
          }
          RowLayout {
            visible: root.running
            Layout.fillWidth: true
            enabled: !!root.svc && root.svc.canTwinkle
            opacity: enabled ? 1 : 0.5
            Readout { text: strings.t("bloom") + " · " + strings.t("bloomRange") }
            PanelSlider {
              id: bloom
              Item { anchors.fill: parent; WheelScroll { flickable: viewport } }
              Layout.fillWidth: true
              bar: root.bar
              minimum: 0.6
              maximum: 1
              step: 0.1
              value: root.prefs ? root.prefs.twinkleBloom : 1
              Accessible.role: Accessible.Slider
              Accessible.name: strings.t("bloom") + " " + value.toFixed(1) + "×"
              Accessible.description: strings.t("bloomRange")
              onMoved: function(next) {
                liveValue = Math.round(next * 10) / 10
                root.svc.setTwinkleBloom(liveValue)
              }
              onReleased: function(next) { root.svc.setTwinkleBloom(next) }
            }
            Readout { text: bloom.value.toFixed(1) + "×" }
          }
          RowLayout {
            visible: root.running
            enabled: !!root.svc && root.svc.canTwinkle
            Key { label: strings.t("twinkleDefaults"); onClicked: root.svc.applyTwinklePreset(false) }
            Key { label: strings.t("shuffleTwinkle"); accented: true; onClicked: root.svc.applyTwinklePreset(true) }
          }
          RowLayout {
            visible: root.running
            Readout { text: strings.t("collection") }
            Key { label: strings.t("all"); selected: !!root.prefs && !root.prefs.favoritesOnly; onClicked: root.svc.favoritePool(false) }
            Key { label: strings.t("favoritesOnly"); selected: !!root.prefs && root.prefs.favoritesOnly; onClicked: root.svc.favoritePool(true) }
            Item { Layout.fillWidth: true }
            Readout { text: strings.t("caption") }
            ToggleSwitch { checked: !!root.prefs && root.prefs.showCaption !== false; onToggled: root.svc.captions(!root.prefs.showCaption) }
          }
          Key {
            visible: !!root.svc
            label: (root.advanced ? "▾ " : "▸ ") + strings.t("advanced")
            selected: root.advanced
            onClicked: root.advanced = !root.advanced
          }
          ColumnLayout {
            visible: root.troubleshooting
            Layout.fillWidth: true
            spacing: Style.space(3)
            RowLayout {
              Readout { Layout.fillWidth: true; text: strings.t("redraw"); font.bold: true }
              ToggleSwitch {
                checked: !!root.redraw && root.redraw.mode === 0
                busy: !!root.svc && root.svc.redrawBusy
                interactive: !!Redraw.request(root.troubleshooting, false, root.redraw, true)
                opacity: interactive ? 1 : 0.5
                onToggled: if (root.svc) root.svc.requestRedraw(root.troubleshooting, true)
              }
            }
            Readout { Layout.fillWidth: true; text: strings.t("redrawNote"); opacity: 0.85 }
            Readout {
              Layout.fillWidth: true
              text: {
                const state = root.redraw
                if (!state || state.status === "checking") return strings.t("redrawChecking")
                const external = state.mode === 0 && state.prior === null
                const message = state.status === "conflict" ? strings.t("redrawConflict")
                  : state.status === "error" ? strings.t("redrawError") : ""
                if (external) return (message ? message + " " : "") + strings.t("redrawExternal")
                if (state.mode === null) return message
                return (message ? message + " " : "") + strings.t("redrawMode").arg(state.mode)
              }
            }
          }
          RowLayout {
            visible: root.running
            Readout { text: strings.t("displayArray"); font.bold: true; font.letterSpacing: 1.2; color: Commons.Color.accent }
            Key { label: strings.t("shuffle"); onClicked: root.svc.shuffle() }
            Item { Layout.fillWidth: true }
            Readout { text: strings.tn("outputs", root.svc ? root.svc.displays.length : 0).arg(Commons.I18n.formatNumber(root.svc ? root.svc.displays.length : 0)); opacity: 0.75 }
          }
          ColumnLayout {
            id: cards
            visible: root.running
            Layout.fillWidth: true
            spacing: Style.space(8)
            Repeater {
              model: root.running && root.opened ? root.svc.displays : []
              delegate: Rectangle {
                id: card
                required property var modelData
                readonly property string output: modelData ? modelData.name : ""
                readonly property string displayLabel: {
                  const screen = modelData
                  if (!screen) return output
                  const w = Math.round(Number(screen.width || 0) * Number(screen.devicePixelRatio || 1))
                  const h = Math.round(Number(screen.height || 0) * Number(screen.devicePixelRatio || 1))
                  return w > 0 && h > 0 ? strings.t("displayResolution").arg(output).arg(w).arg(h) : output
                }
                readonly property var photo: root.svc ? root.svc.itemFor(output) : null
                readonly property bool pinned: !!root.prefs && !!root.prefs.pins[output]
                readonly property bool favorite: !!photo && !!root.prefs && root.prefs.favorites.includes(photo.id)
                Layout.fillWidth: true
                implicitHeight: body.implicitHeight + Style.space(20)
                radius: Style.cornerRadius
                color: Qt.alpha(Commons.Color.popups.text, 0.05)
                ColumnLayout {
                  id: body
                  anchors.centerIn: parent
                  width: parent.width - Style.space(20)
                  spacing: Style.space(7)
                  RowLayout {
                    Readout {
                      Layout.fillWidth: true
                      text: card.displayLabel
                      color: Commons.Color.accent
                      font.bold: true
                    }
                    Key {
                      visible: !!card.photo
                      label: strings.t(card.favorite ? "saved" : "favorite")
                      selected: card.favorite
                      onClicked: root.svc.toggleFavorite(card.output)
                    }
                    Key {
                      visible: !!card.photo || card.pinned
                      label: strings.t(card.pinned ? "unpin" : "pin")
                      selected: card.pinned
                      onClicked: root.svc.togglePin(card.output)
                    }
                    Key {
                      label: strings.t("next")
                      enabled: !card.pinned && !!root.prefs && !root.prefs.outgoing[card.output]
                      onClicked: root.svc.advance(card.output)
                    }
                  }
                  Readout {
                    Layout.fillWidth: true
                    visible: !!card.photo
                    text: card.photo ? card.photo.source_title.toUpperCase() : ""
                    font.letterSpacing: 0.7
                    opacity: 0.75
                  }
                  Readout {
                    Layout.fillWidth: true
                    font.pixelSize: Style.font.body
                    font.bold: true
                    text: card.photo ? card.photo.title : strings.t(card.pinned ? "missingPin" : "waiting")
                  }
                  RowLayout {
                    visible: !!card.photo
                    spacing: Style.space(10)
                    Image {
                      Layout.preferredWidth: Style.space(176)
                      Layout.preferredHeight: Style.space(99)
                      sourceSize.width: 480
                      asynchronous: true
                      cache: false
                      fillMode: Image.PreserveAspectFit
                      source: card.photo ? Qt.resolvedUrl("wallpapers/" + card.photo.filename) : ""
                    }
                    ColumnLayout {
                      visible: context.status === Image.Ready
                      Image {
                        id: context
                        Layout.preferredWidth: Style.space(104)
                        Layout.preferredHeight: Style.space(76)
                        sourceSize.width: 384
                        sourceSize.height: 384
                        asynchronous: true
                        cache: false
                        fillMode: Image.PreserveAspectFit
                        source: card.photo && card.photo.preview ? Qt.resolvedUrl("previews/" + card.photo.preview) : ""
                        Rectangle {
                          readonly property var crop: card.photo ? card.photo.normalized_crop : null
                          x: (context.width - context.paintedWidth)/2 + (crop ? crop.x * context.paintedWidth : 0)
                          y: (context.height - context.paintedHeight)/2 + (crop ? crop.y * context.paintedHeight : 0)
                          width: crop ? crop.width * context.paintedWidth : 0
                          height: crop ? crop.height * context.paintedHeight : 0
                          color: "transparent"
                          border.color: Commons.Color.accent
                          border.width: 2
                        }
                      }
                      Readout { Layout.alignment: Qt.AlignHCenter; text: strings.t("context") }
                    }
                    Key {
                      Layout.alignment: Qt.AlignRight | Qt.AlignBottom
                      label: strings.t("source")
                      onClicked: {
                        root.svc.openSource(card.output)
                        root.close()
                      }
                    }
                  }
                  Readout {
                    Layout.fillWidth: true
                    visible: !!card.photo
                    opacity: 0.8
                    text: card.photo ? card.photo.context_line : ""
                  }
                  Readout {
                    Layout.fillWidth: true
                    visible: !!card.photo
                    opacity: 0.72
                    text: card.photo ? card.photo.credit : ""
                  }
                }
              }
            }
          }
          Readout {
            visible: root.running
            Layout.fillWidth: true
            opacity: 0.7
            text: strings.t("cooldown")
          }
        }
      }
    }
  }
}
