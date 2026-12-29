import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]


def header(w, h, marker=0):
    # Container fixture only. Never handed to a decoder.
    frame = b"\x10\0\0\x9d\x01\x2a" + w.to_bytes(2, "little") + h.to_bytes(2, "little") + bytes([marker, 0])
    data = b"WEBPVP8 " + len(frame).to_bytes(4, "little") + frame
    return b"RIFF" + len(data).to_bytes(4, "little") + data


class Roman(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.helper = self.root / "bin/roman.py"
        self.helper.parent.mkdir()
        shutil.copyfile(ROOT / "bin/roman.py", self.helper)
        self.state = self.root / "omarchy/roman-wallpapers.json"
        self.image = self.root / "wallpapers/test.webp"
        self.preview = self.root / "previews/source.webp"
        self.image.parent.mkdir()
        self.preview.parent.mkdir()
        self.image.write_bytes(header(3840, 2160))
        self.meta = self.root / "catalog.json"
        self.row = dict(id="roman-01", filename="test.webp", title="Test",
                        source_id="source", source_title="Source",
                        source_url="https://assets.science.nasa.gov/file.jpg",
                        source_page="https://roman.stsci.edu/photo/",
                        source_width=4000, source_height=3000,
                        crop=dict(x=80, y=420, width=3840, height=2160),
                        normalized_crop=dict(x=.02, y=.14, width=.96, height=.72),
                        width=3840, height=2160, credit="Credit", notes="",
                        license_status="test", sha256=hashlib.sha256(self.image.read_bytes()).hexdigest())
        self.data = dict(schema_version=1, mission="Nancy Grace Roman Space Telescope",
                         images=[self.row])

    def invoke(self, action, payload=b"", ok=True):
        result = subprocess.run([sys.executable, "-I", self.helper, action],
                                input=payload, capture_output=True, timeout=4,
                                env={"XDG_STATE_HOME": str(self.root)})
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        if not ok:
            self.assertFalse(result.stdout)
        elif action != "write":
            return json.loads(result.stdout)

    def scan(self, ok=True):
        self.meta.write_text(json.dumps(self.data))
        return self.invoke("catalog", ok=ok)

    def test_empty_and_optional_context(self):
        self.assertEqual(self.invoke("catalog"), [])
        self.assertEqual(self.scan()[0]["preview"], "")
        self.preview.write_bytes(header(400, 300))
        self.assertEqual(self.scan()[0]["preview"], "source.webp")
        self.preview.write_bytes(header(300, 400))
        self.scan(False)

    def colored_fixture(self):
        effects = self.root / "effects"
        effects.mkdir()
        png = (ROOT / "effects/twinkle-bright.png").read_bytes()
        colors = []
        for color in ("#FFAB80", "#89DDEE"):
            name = f"twinkle-{color[1:].lower()}.png"
            (effects / name).write_bytes(png)
            colors.append(dict(color=color, filename=name, sha256=hashlib.sha256(png).hexdigest()))
        palette = effects / "palette.json"
        palette.write_text(json.dumps(dict(schema_version=1, colors=colors)))
        points = [dict(x=i/12, y=1, radius_px=25, anchor=i in (1, 3, 5),
                       ambient=i >= 7, color=colors[i % 2]["color"]) for i in range(13)]
        return points, palette, colors

    def colored_scan(self, points):
        data = dict(schema_version=1, coordinate_system="normalized-image-space",
                    images=[dict(id=self.row["id"], stars=points)])
        (self.root / "stars.json").write_text(json.dumps(data))
        return self.scan()[0]["stars"]

    def test_colored_roles(self):
        points, palette, colors = self.colored_fixture()
        for count in (7, 8, 9, 12):
            expected = [dict(p, texture=colors[i % 2]["filename"]) for i, p in enumerate(points[:count])]
            self.assertEqual(self.colored_scan(points[:count]), expected)
        for count in (6, 13):
            self.assertEqual(self.colored_scan(points[:count]), [])
        for field in ("anchor", "ambient", "color"):
            partial = points[0].copy()
            del partial[field]
            self.assertEqual(self.colored_scan([partial] + points[1:7]), [])
        for index, change in ((0, dict(ambient=True)), (7, dict(ambient=False)), (7, dict(anchor=True)), (7, dict(radius_px=41)),
                              (1, dict(anchor=False)), (0, dict(anchor=0)), (0, dict(ambient=0)),
                              (7, dict(color="#FFFFFF")), (0, dict(color="#ffab80")),
                              (0, dict(color=[])), (0, dict(texture="../other.png"))):
            with self.subTest(index=index, change=change):
                bad = points[:12]
                bad[index] = dict(bad[index], **change)
                self.assertEqual(self.colored_scan(bad), [])

    def test_palette(self):
        points, palette, colors = self.colored_fixture()
        first = colors[0]
        asset = palette.parent / first["filename"]
        png = asset.read_bytes()
        def reject(entries):
            palette.write_text(json.dumps(dict(schema_version=1, colors=entries)))
            self.assertEqual(self.colored_scan(points[:7]), [])

        reject(colors + [first])
        for change in (dict(filename="../other.png"), dict(filename="twinkle-FFAB80.png"),
                       dict(color="#ffab80"), dict(sha256="0"*64), dict(extra=True)):
            reject([dict(first, **change), colors[1]])
        entries = colors.copy()
        for i in range(23):
            name = f"twinkle-{i:06x}.png"
            (palette.parent / name).write_bytes(png)
            entries.append(dict(first, color=f"#{i:06X}", filename=name))
        palette.write_text(json.dumps(dict(schema_version=1, colors=entries[:24])))
        self.assertEqual(len(self.colored_scan(points[:7])), 7)
        reject(entries)
        palette.write_text(json.dumps(dict(schema_version=1, colors=colors)) + " " * 16384)
        self.assertEqual(self.colored_scan(points[:7]), [])
        for bad in (png[:33], png[:19] + b"@" + png[20:], png[:25] + b"\x02" + png[26:],
                    png[:-12] + bytes(128 << 10) + png[-12:]):
            asset.write_bytes(bad)
            reject([dict(first, sha256=hashlib.sha256(bad).hexdigest()), colors[1]])
        asset.rename(asset.with_suffix(".bad"))
        asset.symlink_to(colors[1]["filename"])
        reject(colors)
        palette.rename(palette.with_suffix(".original"))
        palette.symlink_to(palette.with_suffix(".original"))
        asset.rename(asset.with_suffix(".link"))
        asset.write_bytes(png)
        self.assertEqual(self.colored_scan(points[:7]), [])

    def test_optional_stars(self):
        self.row["stars"] = ["untrusted"]
        self.assertEqual(self.scan()[0]["stars"], [])
        path = self.root / "stars.json"
        # Boundary values for the temporary container fixture only.
        point = dict(x=0, y=1, radius_px=160)
        row = dict(id=self.row["id"], stars=[point])
        data = dict(schema_version=1, coordinate_system="normalized-image-space", images=[row])
        path.write_text(json.dumps(data))
        self.assertEqual(self.scan()[0]["stars"], [point])
        path.write_text(json.dumps(dict(data, reference_width_px=3840, reference_height_px=2160, notes="fixture")))
        self.assertEqual(self.scan()[0]["stars"], [point])
        invalid = [dict(data, schema_version=True), dict(data, coordinate_system="pixels"),
                   dict(data, path="../file"), dict(data, reference_width_px=32),
                   dict(data, reference_height_px=2161), dict(data, notes=1), dict(data, images=[row, row]),
                   dict(data, images=[row, dict(row, id="unknown")]),
                   dict(data, images=[row] * 513)]
        legacy = [dict(point, x=i/12) for i in range(7)]
        seven = [dict(p, anchor=i in (1, 3, 5)) for i, p in enumerate(legacy)]
        for points in (legacy[:5], seven):
            path.write_text(json.dumps(dict(data, images=[dict(row, stars=points)])))
            self.assertEqual(self.scan()[0]["stars"], points)
        bad_lists = [None, {}, [None], [point, dict(point, radius_px=1)], legacy,
                     seven + [dict(point, x=1, anchor=False)], seven[:4] + legacy[4:],
                     [dict(seven[0], anchor=True)] + seven[1:],
                     seven[:1] + [dict(seven[1], anchor=False)] + seven[2:],
                     [dict(point, anchor=1)], [dict(point, anchor="false")], [dict(point, anchor=None)],
                     [dict(point, extra=1)], [dict(x=0, y=1)]]
        for field, values in (("x", [True, -1, float("nan")]), ("y", [2, "1", float("inf")]),
                              ("radius_px", [True, 0, 161, float("nan")])):
            bad_lists.extend([[dict(point, **{field: value})] for value in values])
        invalid.extend(dict(data, images=[dict(row, stars=stars)]) for stars in bad_lists)
        for case in invalid:
            with self.subTest(case=case):
                path.write_text(json.dumps(case))
                self.assertEqual(self.scan()[0]["stars"], [])
        for raw in (b"{", b" " * (1024**2 + 1), json.dumps(data).replace(
                '"x": 0', '"x": 1, "x": 0').encode()):
            path.write_bytes(raw)
            self.assertEqual(self.scan()[0]["stars"], [])
        path.write_text(json.dumps(data))
        target = path.with_suffix(".bak")
        path.rename(target)
        path.symlink_to(target)
        self.assertEqual(self.scan()[0]["stars"], [])
        path.unlink()
        os.mkfifo(path)
        self.assertEqual(self.scan()[0]["stars"], [])

    def test_caption_profiles(self):
        self.assertEqual(self.scan()[0]["caption_profile"], "medium")
        path = self.root / "caption-profiles.json"
        point = dict(id=self.row["id"], profile="light")
        data = dict(schema_version=1, images=[point])
        path.write_text(json.dumps(data))
        self.assertEqual(self.scan()[0]["caption_profile"], "light")
        for bad in (dict(data, schema_version=True), dict(data, images=[point, point]),
                    dict(data, images=[dict(point, id="unknown")]),
                    dict(data, images=[dict(point, profile="opaque")]),
                    dict(data, images=[dict(point, path="../a")])):
            path.write_text(json.dumps(bad))
            self.assertEqual(self.scan()[0]["caption_profile"], "medium")
        path.unlink()
        os.mkfifo(path)
        self.assertEqual(self.scan()[0]["caption_profile"], "medium")

    def test_popup_scroll(self):
        panel = (ROOT / "BarWidget.qml").read_text()
        self.assertEqual(panel.count("Flickable {"), 1)
        self.assertIn("popup.fittedContentHeight(column.implicitHeight)", panel)
        self.assertNotIn("Math.min(implicitHeight, parent.height)", panel)
        viewport = panel.split("Flickable {")[1].split("\n      }")[0]
        for token in ("contentHeight: column.implicitHeight", "Flickable.VerticalFlick",
                      "height: implicitHeight", "id: hero", 'strings.t("displayArray")',
                      "id: cards", "root.svc.displays : []", "id: card", 'strings.t("cooldown")'):
            self.assertIn(token, viewport)
        outer, *sliders = viewport.split("PanelSlider {")
        self.assertIn("WheelScroll { flickable: viewport }", outer)
        self.assertEqual(len(sliders), 3)
        for slider in sliders:
            self.assertIn("Item { anchors.fill: parent; WheelScroll { flickable: viewport } }",
                          slider.split("onMoved:")[0])
        move = panel.split("onMoveRequested:")[1].split("onActivateRequested:")[0]
        self.assertIn("viewport.contentHeight - viewport.height", move)
        self.assertIn("viewport.contentY = Math.max(top, Math.min(bottom, viewport.contentY + dy", move)

    def test_twinkle_qml(self):
        service = (ROOT / "Service.qml").read_text()
        frame = service.split("component Frame: Image {")[1].split("id: annotation")[0]
        self.assertEqual(service.count("id: pulse"), 1)
        self.assertIn("active && hasStars && !Style.reduceMotion", service)
        self.assertIn("root.canTwinkle && root.prefs.twinkleIntensity > 0", service)
        self.assertIn("Math.min(modelData.radius_px, 160) * frame.paintedWidth / 3840", frame)
        self.assertIn("width: 2 * radiusPx", frame)
        self.assertIn("interval: 100\n", service.split("id: pulse")[1].split("}")[0])
        self.assertIn("clip: true", service)
        for binding in ("Twinkle.routeSeed(photoData.id, surface.outputName)", "Twinkle.amplitude(modelData.radius_px)",
                        "Twinkle.route(root.twinkleTime, routeSeed, points)", "frame.levelGain * amplitude * wave",
                        "buffers.front === frame && !buffers.pending && !fade.running ? frame.photoData.stars",
                        "model: frame.points", "frame.waves[index] * frame.entryGain : 0",
                        "if (!points.length) routeStart = -1", "else if (routeStart < 0) routeStart = root.twinkleTime",
                        "Twinkle.entryGain(root.twinkleTime - routeStart)",
                        "Twinkle.gain(root.prefs.twinkleIntensity)",
                        "transformOrigin: Item.Center", "scale: Twinkle.haloScale(wave)",
                        "x: centerX - radiusPx", "y: centerY - radiusPx"):
            self.assertIn(binding, frame)
        for name, sign, strength in (("bright", "", "0.195"), ("dim", "-", "0.04")):
            source = ('"effects/" + (star.modelData.texture || "twinkle-bright.png")'
                      if name == "bright" else '"effects/twinkle-dim.png"')
            image = frame.split("source: " + source)[1].split("}")[0]
            self.assertIn("smooth: true", image)
            self.assertIn("cache: true", image)
            self.assertIn(f"opacity: {strength} * Math.max(0, {sign}star.modulation)", image)
        self.assertIn("pulse.running && frame.status === Image.Ready", frame)
        self.assertIn("frame.photoData.stars", frame)
        self.assertNotIn("Canvas", frame)
        self.assertNotIn("requestPaint", frame)
        self.assertNotIn("Behavior", frame)
        panel = (ROOT / "BarWidget.qml").read_text()
        self.assertEqual((service + panel).count("Timer {"), 7)
        self.assertEqual(panel.count("PanelSlider {"), 3)
        for name, low, high in (("Pace", "0.5", "1.8"), ("Bloom", "0.6", "1")):
            row = panel.split(f"id: {name.lower()}\n")[0].rsplit("RowLayout {", 1)[1]
            self.assertIn("enabled: !!root.svc && root.svc.canTwinkle\n", row)
            slider = panel.split(f"id: {name.lower()}\n")[1].split("RowLayout {")[0]
            for token in ("bar: root.bar", f"minimum: {low}", f"maximum: {high}", "step: 0.1",
                          f"root.prefs.twinkle{name} : 1", "liveValue = Math.round(next * 10) / 10",
                          f"setTwinkle{name}(liveValue)", f"setTwinkle{name}(next)",
                          "onMoved:", "onReleased:", f'{name.lower()}.value.toFixed(1) + "×"'):
                self.assertIn(token, slider)
        self.assertEqual(panel.count('strings.t("twinkle")'), 1)
        self.assertNotIn("showTwinkle", panel + service)
        slider = panel.split("PanelSlider {")[1].split("Readout {")[0]
        for token in ("bar: root.bar", "minimum: 0", "maximum: 3", "tickCount: 4",
                      "step: 0.1", "onMoved:", "onReleased:"):
            self.assertIn(token, slider)
        self.assertIn('Readout { text: twinkle.value.toFixed(1) }', panel)
        self.assertEqual(json.loads((ROOT / "i18n/en.json").read_text())["twinkle"], "Twinkle level")

    def test_twinkle_textures(self):
        for name, color in (("bright", 255), ("dim", 0)):
            png = (ROOT / "effects" / f"twinkle-{name}.png").read_bytes()
            self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(png[16:26], b"\0\0\0\x80" * 2 + bytes([8, 6]))
            # These static assets use a single IDAT and unfiltered RGBA rows.
            self.assertEqual(png[37:41], b"IDAT")
            raw = zlib.decompress(png[41:-16])
            self.assertEqual(len(raw), 128 * 513)
            for y in range(128):
                row = raw[y * 513:(y + 1) * 513]
                self.assertEqual(row[0], 0)
                for x in range(128):
                    r2 = ((x - 63.5)**2 + (y - 63.5)**2) / 63.5**2
                    if name == "dim":
                        # Broad plateau preserves the existing star's relative core/halo contrast.
                        t = min(1, max(0, (r2**0.5 - .62) / .38))
                        alpha = round(255 * (1 - t*t*(3-2*t)))
                    else:
                        t = min(1, max(0, (r2**0.5 - .56) / .44))
                        alpha = round(255 * (1 - t*t*(3-2*t)))
                    self.assertEqual(row[1 + 4*x:5 + 4*x], bytes([color]*3 + [alpha]))

    def test_plain_text(self):
        self.row["credit"] = '<img src="https://example.invalid/"> $(touch BAD) `id`'
        self.assertEqual(self.scan()[0]["credit"], self.row["credit"])
        qml = (ROOT / "BarWidget.qml").read_text()
        self.assertEqual(qml.count(": Text {"), 1)
        self.assertIn("textFormat: Text.PlainText", qml)
        self.assertIn('tooltipText: strings.t("tooltip")', qml)
        service = (ROOT / "Service.qml").read_text()
        self.assertNotIn("execDetached", service)
        self.assertEqual(service.count("textFormat: Text.PlainText"), 2)
        self.assertIn("pending.photoData = surface.photo", service)
        self.assertIn("frame.photoData.context_line", service)
        self.assertIn("const item = itemFor(name)", service)
        self.assertIn("const url = sourcePageFor(name)", service)
        self.assertIn("Qt.openUrlExternally(url)", service)
        self.assertNotIn("esahubble.org", service)

    def test_rejected_fields(self):
        for key, values in {
            "id": ["../x", "__proto__", "constructor", "bad\n", 42],
            "source_id": ["x/y", "$(id)", "a"*97],
            "filename": ["../test.webp", "test.jpg", "/test.webp", "test.webp?x"],
            "width": [3839, 3840.0], "height": [True], "source_width": [0, 3919],
            "title": ["", "a"*257, "\x00", None], "sha256": ["0"*64, []],
            "crop": [dict(self.row["crop"], x=-1), dict(self.row["crop"], height=2581),
                     dict(self.row["crop"], width=3840.0)],
            "normalized_crop": [dict(self.row["normalized_crop"], y=.15),
                                dict(self.row["normalized_crop"], width=float("nan"))],
        }.items():
            old = self.row[key]
            for value in values:
                with self.subTest(key=key, value=value):
                    self.row[key] = value
                    self.scan(False)
            self.row[key] = old

    def test_hosts(self):
        for key in ("source_url", "source_page"):
            old = self.row[key]
            for url in ("javascript:alert(1)", "http://science.nasa.gov/x",
                        "https://science.nasa.gov.fake/x", "https://science.nasa.gov@evil.org/x",
                        "https://science.nasa.gov:443/x", "https://science.nasa.gov/x\n",
                        "https://science.nasa.gov/%0A", "https://science.nasa.gov/x;id",
                        "https://fake.stsci.edu/x", "file:///tmp/x"):
                self.row[key] = url
                self.scan(False)
            self.row[key] = old
        self.row["source_url"] = "https://images-assets.nasa.gov/image/ABC/ABC~orig.jpg"
        self.scan()

    def test_duplicates_and_limits(self):
        other = header(3840, 2160, 1)
        (self.image.parent / "two.webp").write_bytes(other)
        second = dict(self.row, id="two", filename="two.webp", source_id="second",
                      source_url="https://stsci-opo.org/a.png", sha256=hashlib.sha256(other).hexdigest())
        self.data["images"].append(second)
        self.assertEqual(len(self.scan()), 2)
        for key in ("id", "filename", "sha256"):
            self.data["images"][1] = dict(second, **{key: self.row[key]})
            self.scan(False)
        # Many distinct crop IDs, files and hashes can intentionally share one source.
        shared = dict(self.row, id="two", filename="two.webp", sha256=hashlib.sha256(other).hexdigest(), crop=dict(self.row["crop"], x=0), normalized_crop=dict(self.row["normalized_crop"], x=0))
        self.data.update(image_count=2, sources=[], source_policies={})
        self.data["images"][1] = dict(shared, source_edition="Published", order=2, bytes=len(other))
        self.assertEqual(len(self.scan()), 2)
        self.data["images"][1] = dict(shared, crop=self.row["crop"], normalized_crop=self.row["normalized_crop"])
        self.scan(False)
        self.data["images"][1] = dict(shared, source_title="Different source")
        self.scan(False)
        self.data.pop("image_count")
        self.data["images"] = [self.row]*513
        self.scan(False)
        for raw in (b" "*(1024**2+1), b'{"images":[],"images":[]}', b'['*2000, b'\xff'):
            self.meta.write_bytes(raw)
            self.invoke("catalog", ok=False)
        self.data.update(images=[], mission="Other")
        self.scan(False)

    def test_unsafe_files(self):
        self.scan()
        for path in (self.meta, self.image, self.image.parent, self.preview.parent):
            backup = path.with_suffix(".bak")
            path.rename(backup)
            path.symlink_to(backup)
            self.invoke("catalog", ok=False)
            path.unlink()
            backup.rename(path)
        self.preview.symlink_to(self.image)
        self.invoke("catalog", ok=False)
        self.preview.unlink()
        os.mkfifo(self.preview)
        self.invoke("catalog", ok=False)
        self.preview.unlink()
        for path, limit in ((self.preview, 8), (self.image, 32)):
            with path.open("wb") as f:
                f.truncate((limit << 20)+1)
            self.invoke("catalog", ok=False)
            path.unlink()

    def test_bad_webp(self):
        for data in (b"not an image", header(1, 1), header(3840, 2160)[:-1]):
            self.image.write_bytes(data)
            self.row["sha256"] = hashlib.sha256(data).hexdigest()
            self.scan(False)

    def test_twinkle_intensity(self):
        for value, expected in [(0, 0), (1, 1), (2, 2), (3, 3), (0.1, 0.1),
                                (1.24, 1.2), (1.25, 1.3), (2.99, 3)]:
            self.invoke("write", json.dumps(dict(version=1, twinkleIntensity=value)).encode())
            self.assertEqual(self.invoke("read")["twinkleIntensity"], expected)
        for value in (True, False, None, "1", [], {}, -0.01, 3.01, float("nan"), float("inf"), -float("inf")):
            self.invoke("write", json.dumps(dict(version=1, twinkleIntensity=value)).encode(), False)
        self.invoke("write", b'{"version":1,"twinkleIntensity":1e999}', False)

    def test_twinkle_preset_reload(self):
        saved = self.invoke("read")
        for level, pace, bloom in [(0.3, 1.8, 0.8), (3, 0.5, 0.6), (1, 1, 1)]:
            saved.update(twinkleIntensity=level, twinklePace=pace, twinkleBloom=bloom)
            self.invoke("write", json.dumps(saved).encode())
            self.assertEqual(self.invoke("read"), saved)

    def test_twinkle_multipliers(self):
        for version in (0, 1):
            self.invoke("write", json.dumps(dict(version=version, twinkleIntensity=2.3)).encode())
            saved = self.invoke("read")
            self.assertEqual(saved["twinkleIntensity"], 2.3)
            self.assertEqual((saved["twinklePace"], saved["twinkleBloom"]), (1, 1))
        for key, low, high in (("twinklePace", 0.5, 1.8), ("twinkleBloom", 0.6, 1)):
            for value, expected in ((low, low), (high, high), (0.74, 0.7), (0.75, 0.8)):
                saved[key] = value
                self.invoke("write", json.dumps(saved).encode())
                saved[key] = expected
                self.assertEqual(self.invoke("read"), saved)
            for value in (True, False, None, "1", [], {}, low - 0.01, high + 0.01,
                          float("nan"), float("inf"), -float("inf")):
                self.invoke("write", json.dumps({"version": 1, key: value}).encode(), False)
            self.invoke("write", ('{"version":1,"%s":1e999}' % key).encode(), False)

    def test_twinkle_migration(self):
        for version in (0, 1):
            for legacy in (False, True):
                data = dict(version=version, showTwinkle=legacy)
                self.invoke("write", json.dumps(data).encode())
                saved = self.invoke("read")
                self.assertNotIn("showTwinkle", saved)
                self.assertEqual(saved["twinkleIntensity"], int(legacy))
                self.assertIsNot(type(saved["twinkleIntensity"]), bool)
        self.invoke("write", b'{"version":0}')
        self.assertEqual(self.invoke("read")["twinkleIntensity"], 1)

    def test_state_and_migration(self):
        self.assertFalse(self.invoke("read")["pins"])
        self.assertEqual(self.invoke("read")["twinkleIntensity"], 1)
        self.assertFalse(self.state.exists())
        self.invoke("write", b'{"version":1,"showCaption":false}')
        self.assertEqual(self.invoke("read")["twinkleIntensity"], 0)
        old = dict(intervalSec=180, fitMode="fit", enabled=False, wallpaperDir="/tmp",
                   cooldownMinutes=0, lastShownAt={"/old": 1})
        self.invoke("write", json.dumps(old).encode())
        saved = self.invoke("read")
        self.assertEqual(saved["intervalSec"], 180)
        self.assertEqual(saved["fitMode"], "fit")
        self.assertFalse(saved["enabled"])
        self.assertEqual(saved["twinkleIntensity"], 1)
        self.assertFalse(saved["lastShownAt"])
        self.assertNotIn("wallpaperDir", saved)
        self.assertNotIn("cooldownMinutes", saved)
        saved.update(enabled=True, favorites=["roman-01"], favoritesOnly=True, showCaption=False, twinkleIntensity=1.7, pins={"DP-1": "roman-01"},
                     current={"DP-1": "roman-01"}, lastShownAt={"previous": 1234})
        self.invoke("write", json.dumps(saved).encode())
        self.assertEqual(saved, self.invoke("read"))
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o600)
        for data in (dict(pins={"__proto__": "x"}), dict(favorites=["x", "x"]),
                     dict(lastShownAt={"x": -1}), dict(enabled=1), dict(intervalSec=1), dict(favoritesOnly="true"), dict(showCaption=1),
                     dict(showTwinkle=1), dict(showTwinkle="false"), dict(showTwinkle=None),
                     dict(lastShownAt={"roman-01": 1}), dict(outgoing={"missing": "other"}),
                     dict(current={"DP-1": "a", "DP-2": "a"})):
            self.invoke("write", json.dumps(dict(saved, **data)).encode(), False)
        self.invoke("write", b"x"*262145, False)
        self.assertEqual(saved, self.invoke("read"))

    def test_hostile_state_read(self):
        self.state.parent.mkdir()
        for raw in (b"x"*262145, b'{"version":1,"pins":{"DP-1":"../a"}}',
                    b'{"enabled":true,"enabled":false}', b'{"version":2}', b'[]'):
            self.state.write_bytes(raw)
            self.invoke("read", ok=False)
        self.state.write_bytes(b"{}")
        self.state.chmod(0o666)
        self.invoke("read", ok=False)
        self.invoke("write", b"{}", False)

    def test_state_paths(self):
        self.state.parent.mkdir()
        victim = self.root / "victim"
        victim.write_bytes(b"{}")
        self.state.symlink_to(victim)
        for mode in ("link", "fifo", "hardlink", "parent"):
            if mode == "fifo":
                os.mkfifo(self.state)
            elif mode == "hardlink":
                os.link(victim, self.state)
            elif mode == "parent":
                self.state.parent.rmdir()
                self.state.parent.symlink_to(self.root)
            self.invoke("read", ok=False)
            self.invoke("write", b"{}", False)
            if mode != "parent":
                self.state.unlink()
        self.assertEqual(victim.read_bytes(), b"{}")
