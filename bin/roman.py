"""Roman's offline catalog validator and private state store (Linux)."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import selectors
import stat
import subprocess
import sys
import time
from urllib.parse import unquote
from contextlib import contextmanager

ROOT = Path(__file__).absolute().parent.parent
STATE = "roman-wallpapers.json"
STATE_LIMIT = 256 * 1024
META_LIMIT = 1024 * 1024
MAX_IMAGES = 512
HOSTS = {
    "science.nasa.gov", "www.nasa.gov", "roman.gsfc.nasa.gov",
    "svs.gsfc.nasa.gov", "images.nasa.gov", "images-assets.nasa.gov",
    "assets.science.nasa.gov", "roman.stsci.edu", "www.stsci.edu",
    "stsci-opo.org", "assets.stsci.edu", "stsci.edu", "www.versa.stsci.edu",
}
FIELDS = set("""id filename title source_id source_title source_page source_url
source_width source_height crop normalized_crop width height credit notes
license_status sha256""".split())
# Short captions are edited from the verified curator notes for the six
# released WFI mosaics. The full, credited descriptions remain in catalog.json.
CAPTION_CONTEXT = {
    "carina-nebula-complex": "Near-infrared view of gas, dust and Gum 31.",
    "orion-nebula": "Star-forming mosaic of eight fields of view.",
    "fornax-a": "Fornax A and its surrounding deep-space field.",
    "galactic-center": "Dense stellar field toward the Milky Way center.",
    "abell-3128": "Distant galaxies and gravitational lensing.",
    "large-magellanic-cloud": "Millions of stars in the satellite galaxy’s bar.",
}
DIR_FLAGS = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY


def require(ok):
    if not ok:
        raise ValueError("invalid Roman data")


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}", value))
    require(".." not in value and value not in {
        "constructor", "prototype", "toString", "valueOf", "hasOwnProperty",
        "isPrototypeOf", "propertyIsEnumerable", "toLocaleString",
    })
    return value


def official(url):
    require(isinstance(url, str) and len(url) <= 1024)
    match = re.fullmatch(r"https://([a-z0-9.-]+)/((?:[A-Za-z0-9_./~+:-]|%[0-9A-Fa-f]{2})+)", url)
    require(match and match[1] in HOSTS)
    decoded = unquote(match[2], errors="strict")
    require(re.fullmatch(r"[A-Za-z0-9_./~+:-]+", decoded) and ".." not in decoded and "//" not in decoded)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def parse(raw, limit):
    require(len(raw) <= limit)
    obj = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    require(isinstance(obj, dict))
    return obj


def encode(obj, limit):
    data = json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    require(len(data) <= limit)
    return data


@contextmanager
def directory(path, create=False):
    require(path.is_absolute() and ".." not in path.parts)
    fd = os.open("/", DIR_FLAGS)
    try:
        for name in path.parts[1:]:
            if create:
                try:
                    os.mkdir(name, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(name, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def regular(info, limit, private):
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= limit)
    if private:
        require(info.st_uid == os.getuid() and not info.st_mode & 0o022)


def read_at(folder, name, limit, private=False):
    regular(os.stat(name, dir_fd=folder, follow_symlinks=False), limit, private)
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
    with os.fdopen(fd, "rb") as stream:
        regular(os.fstat(fd), limit, private)
        data = stream.read(limit + 1)
        require(len(data) <= limit)
        return data


def little(data):
    return int.from_bytes(data, "little")


def webp(data):
    """Bound decoder dimensions, reject animation and mismatched extended headers."""
    require(data[:4] == b"RIFF" and little(data[4:8]) == len(data)-8 and data[8:12] == b"WEBP")
    pos = 12
    canvas = frame = None
    for _ in range(16):
        if pos == len(data):
            break
        require(pos + 8 <= len(data))
        tag, size = data[pos:pos+4], little(data[pos+4:pos+8])
        head = data[pos+8:pos+8+min(10, size)]
        pos += 8 + size + size % 2
        require(pos <= len(data))
        if tag == b"VP8X":
            require(canvas is None and not frame and size == 10 and not head[0] & 2)
            canvas = little(head[4:7])+1, little(head[7:10])+1
        elif tag == b"VP8 ":
            require(not frame and size > 10 and head[3:6] == b"\x9d\x01\x2a")
            frame = little(head[6:8]) & 16383, little(head[8:10]) & 16383
        elif tag == b"VP8L":
            require(not frame and size > 5 and head[0] == 47)
            bits = little(head[1:5])
            frame = (bits & 16383)+1, ((bits >> 14) & 16383)+1
        else:
            require(tag in (b"ALPH", b"ICCP", b"EXIF", b"XMP "))
    require(pos == len(data) and frame and min(frame) > 0 and (not canvas or canvas == frame))
    return frame


def integer(n, low, high):
    require(type(n) is int and low <= n <= high)


def metadata(row):
    # The curator may include additional provenance fields; only required,
    # validated display fields reach the UI. Full original metadata stays in catalog.json.
    require(isinstance(row, dict) and FIELDS <= row.keys() and len(row) <= 40)
    identifier(row["id"])
    identifier(row["source_id"])
    name = row["filename"]
    require(isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,159}\.webp", name))
    require(".." not in name and re.fullmatch("[0-9a-f]{64}", row["sha256"]))
    for field in ("source_page", "source_url"):
        official(row[field])
    for key, limit in (("title", 256), ("source_title", 512), ("credit", 1024),
                       ("notes", 2048), ("license_status", 512)):
        value = row[key]
        require(isinstance(value, str) and len(value) <= limit and (key == "notes" or value.strip()))
        require(all(c.isprintable() or c in "\n\t" for c in value))
    crop, norm = row["crop"], row["normalized_crop"]
    for rect in (crop, norm):
        require(isinstance(rect, dict) and rect.keys() == {"x", "y", "width", "height"})
    for axis, length, target in (("x", "width", 3840), ("y", "height", 2160)):
        integer(row[length], target, target)
        extent = row["source_" + length]
        integer(extent, 1, 1000000)
        integer(crop[axis], 0, extent-1)
        integer(crop[length], 1, extent-crop[axis])
        for k in (axis, length):
            f = norm[k]
            require(type(f) in (float, int) and 0 <= f <= 1 and abs(f-crop[k]/extent) <= 1e-6)
        require(norm[length] > 0 and norm[axis]+norm[length] <= 1+1e-9)
    require(crop["width"] * 2160 == crop["height"] * 3840)


def star_palette(root):
    # Fixed signature and IHDR including CRC for 128x128 non-interlaced RGBA8.
    header = bytes.fromhex("89504e470d0a1a0a 0000000d 49484452 00000080 00000080 0806000000 c33e61cb")
    result = {}
    with directory(root / "effects") as folder:
        data = parse(read_at(folder, "palette.json", 16 << 10), 16 << 10)
        require(data.keys() == {"schema_version", "colors"})
        integer(data["schema_version"], 1, 1)
        colors = data["colors"]
        require(isinstance(colors, list) and 1 <= len(colors) <= 24)
        for row in colors:
            require(isinstance(row, dict) and row.keys() == {"color", "filename", "sha256"})
            color = row["color"]
            require(isinstance(color, str) and re.fullmatch(r"#[0-9A-F]{6}", color))
            require(color not in result)
            name = f"twinkle-{color[1:].lower()}.png"
            require(row["filename"] == name)
            png = read_at(folder, name, 128 << 10)
            require(hashlib.sha256(png).hexdigest() == row["sha256"])
            require(png.startswith(header) and png.endswith(bytes.fromhex("0000000049454e44ae426082")))
            result[color] = name
    return result


def star_map(root, known_ids):
    try:
        with directory(root) as folder:
            data = parse(read_at(folder, "stars.json", META_LIMIT), META_LIMIT)
    except FileNotFoundError:
        return {}
    required = {"schema_version", "coordinate_system", "images"}
    require(required <= data.keys() <= required | {"reference_width_px", "reference_height_px", "notes"})
    integer(data.get("reference_width_px", 3840), 3840, 3840)
    integer(data.get("reference_height_px", 2160), 2160, 2160)
    if "notes" in data:
        require(isinstance(data["notes"], str) and len(data["notes"]) <= 1024)
    integer(data["schema_version"], 1, 1)
    require(data["coordinate_system"] == "normalized-image-space")
    rows = data["images"]
    require(isinstance(rows, list) and len(rows) <= MAX_IMAGES)
    result = {}
    palette = None
    for row in rows:
        require(isinstance(row, dict) and row.keys() == {"id", "stars"})
        key = identifier(row["id"])
        require(key in known_ids and key not in result)
        stars = row["stars"]
        require(isinstance(stars, list) and len(stars) <= 12)
        colored = any(isinstance(s, dict) and ("ambient" in s or "color" in s) for s in stars)
        require(len(stars) >= 7 if colored else len(stars) <= 7)
        positions = set()
        anchors = []
        for index, star in enumerate(stars):
            fields = {"x", "y", "radius_px"}
            require(isinstance(star, dict))
            if colored:
                require(star.keys() == fields | {"anchor", "ambient", "color"})
                require(star["ambient"] is (index >= 7))
                require(index < 7 or star["anchor"] is False)
                require(isinstance(star["color"], str))
                if palette is None:
                    palette = star_palette(root)
                require(star["color"] in palette)
                star["texture"] = palette[star["color"]]
            else:
                require(fields <= star.keys() <= fields | {"anchor"})
            if "anchor" in star:
                require(type(star["anchor"]) is bool)
                anchors.append(star["anchor"])
            radius_max = 40 if colored and index >= 7 else 160
            for field, low, high in (("x", 0, 1), ("y", 0, 1), ("radius_px", 1, radius_max)):
                value = star[field]
                require(type(value) in (int, float) and low <= value <= high)
            position = (star["x"], star["y"])
            require(position not in positions)
            positions.add(position)
        require(not anchors or len(anchors) == len(stars))
        require(len(stars) < 7 or sum(anchors) == 3)
        result[key] = stars
    return result


def caption_profiles(root, known_ids):
    """Only validated, explicitly curated per-image contrast levels."""
    try:
        with directory(root) as folder:
            data = parse(read_at(folder, "caption-profiles.json", META_LIMIT), META_LIMIT)
    except FileNotFoundError:
        return {}
    require(data.keys() == {"schema_version", "images"})
    integer(data["schema_version"], 1, 1)
    rows = data["images"]
    require(isinstance(rows, list) and len(rows) <= MAX_IMAGES)
    result = {}
    for row in rows:
        require(isinstance(row, dict) and row.keys() == {"id", "profile"})
        key = identifier(row["id"])
        require(key in known_ids and key not in result)
        require(isinstance(row["profile"], str) and row["profile"] in ("light", "medium", "strong"))
        result[key] = row["profile"]
    return result


def catalog(root):
    try:
        with directory(root) as folder:
            raw = read_at(folder, "catalog.json", META_LIMIT)
    except FileNotFoundError:
        return []
    data = parse(raw, META_LIMIT)
    require({"mission", "images", "schema_version"} <= data.keys() and len(data) <= 16)
    integer(data["schema_version"], 1, 1)
    require(data["mission"] == "Nancy Grace Roman Space Telescope")
    rows = data["images"]
    require(isinstance(rows, list) and len(rows) <= MAX_IMAGES)
    if "image_count" in data:
        integer(data["image_count"], len(rows), len(rows))
    seen = {key: set() for key in ("id", "filename", "sha256")}
    sources = {}
    seen_rects = set()
    previews = {}
    result = []
    budget = 1024**3
    for row in rows:
        metadata(row)
        for key, values in seen.items():
            require(row[key] not in values)
            values.add(row[key])
        # Multiple distinct crops may and should share a source. Its identity,
        # dimensions, source image and credits must be consistent.
        source = row["source_id"]
        signature = tuple(row[k] for k in ("source_title", "source_page", "source_url", "source_width", "source_height", "credit"))
        require(source not in sources or sources[source] == signature)
        sources[source] = signature
        rect = (source, *(row["crop"][k] for k in ("x", "y", "width", "height")))
        require(rect not in seen_rects)
        seen_rects.add(rect)
        with directory(root / "wallpapers") as folder:
            image = read_at(folder, row["filename"], 32 << 20)
        budget -= len(image)
        require(budget >= 0 and webp(image) == (3840, 2160))
        require(hashlib.sha256(image).hexdigest() == row["sha256"])
        if source not in previews:
            preview = source + ".webp"
            try:
                with directory(root / "previews") as folder:
                    small = read_at(folder, preview, 8 << 20)
                budget -= len(small)
                w, h = webp(small)
                sw, sh = row["source_width"], row["source_height"]
                require(budget >= 0 and max(w, h) <= 4096 and abs(w*sh-h*sw) <= max(sw, sh))
            except FileNotFoundError:
                preview = ""
            previews[source] = preview
        item = {k: row[k] for k in ("id", "title", "source_title", "notes", "credit", "source_page", "filename", "normalized_crop")}
        # Notes describe the observed scene; use the first factual sentence,
        # before the curator's explicit descriptive-title notice.
        context = row["notes"].split(" The composition title is descriptive,", 1)[0].strip()
        context = context.split(". ", 1)[0].rstrip(".")
        result.append(dict(item, preview=previews[source], context_line=CAPTION_CONTEXT.get(source, (context or row["source_title"]) + "."), caption_profile="strong" if source in {"galactic-center", "large-magellanic-cloud"} else "medium"))
    try:
        stars = star_map(root, seen["id"])
    except (ValueError, RecursionError, OSError):
        print("Roman ignored invalid or inaccessible stars.json", file=sys.stderr)
        stars = {}
    try:
        profiles = caption_profiles(root, seen["id"])
    except (ValueError, RecursionError, OSError):
        print("Roman ignored invalid or inaccessible caption-profiles.json", file=sys.stderr)
        profiles = {}
    for item in result:
        item["stars"] = stars.get(item["id"], [])
        item["caption_profile"] = profiles.get(item["id"], item["caption_profile"])
    return result


def settings(raw):
    data = parse(raw, STATE_LIMIT)
    # Import only compatible scalar preferences from unversioned settings.
    version = data.get("version", 0)
    integer(version, 0, 1)
    enabled = data.get("enabled", True)
    seconds = data.get("intervalSec", 300)
    mode = data.get("fitMode", "crop")
    integer(seconds, 30, 3600)
    require(type(enabled) is bool and mode in ("fit", "crop"))
    show_twinkle = data.pop("showTwinkle", version == 0)
    require(type(show_twinkle) is bool)
    result = dict(version=1, enabled=enabled, intervalSec=seconds, fitMode=mode)
    for key, low, high, default in (("twinkleIntensity", 0, 3, int(show_twinkle)),
                                    ("twinklePace", 0.5, 1.8, 1),
                                    ("twinkleBloom", 0.6, 1, 1)):
        value = data.get(key, default)
        require(type(value) in (int, float) and low <= value <= high)
        result[key] = int(value * 10 + 0.5) / 10
    if not version:
        data = {}
    favorites = data.get("favorites", [])
    require(isinstance(favorites, list) and len(favorites) <= 1024)
    require(len({identifier(v) for v in favorites}) == len(favorites))
    result["favorites"] = favorites
    favorite_only = data.get("favoritesOnly", False)
    require(type(favorite_only) is bool)
    result["favoritesOnly"] = favorite_only
    show_caption = data.get("showCaption", True)
    require(type(show_caption) is bool)
    result["showCaption"] = show_caption
    for key in ("pins", "current", "outgoing", "lastShownAt"):
        values = data.get(key, {})
        history = key == "lastShownAt"
        require(isinstance(values, dict) and len(values) <= (1024 if history else 64))
        for name, value in values.items():
            identifier(name)
            if history:
                integer(value, 0, int(time.time()*1000)+60000)
            else:
                identifier(value)
        if not history:
            require(len(set(values.values())) == len(values))
        result[key] = values
    require(data.keys() <= result.keys())
    current, pins = result["current"], result["pins"]
    for name, value in pins.items():
        require(current.get(name, value) == value)
        require(value not in current.values() or current.get(name) == value)
    outgoing = result["outgoing"]
    require(outgoing.keys() <= current.keys())
    require(not set(outgoing.values()).intersection(set(current.values()) | set(pins.values())))
    require(not set(result["lastShownAt"]).intersection(set(current.values()) | set(outgoing.values())))
    require(enabled or not current)
    return result


def state_io(payload=None):
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local/state")
    target = Path(base) / "omarchy"
    if payload is not None:
        encoded = encode(settings(payload), STATE_LIMIT)
    with directory(target, create=payload is not None) as folder:
        info = os.fstat(folder)
        require(info.st_uid == os.getuid() and not info.st_mode & 0o022)
        if payload is None:
            return settings(read_at(folder, STATE, STATE_LIMIT, True))
        try:
            regular(os.stat(STATE, dir_fd=folder, follow_symlinks=False), STATE_LIMIT, True)
        except FileNotFoundError:
            pass
        name = ".roman-" + secrets.token_hex(16)
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=folder)
        try:
            with os.fdopen(fd, "wb") as stream:
                regular(os.fstat(fd), STATE_LIMIT, True)
                stream.write(encoded)
                stream.flush()
                os.fsync(fd)
            os.replace(name, STATE, src_dir_fd=folder, dst_dir_fd=folder)
            name = None
            os.fsync(folder)
        finally:
            if name:
                os.unlink(name, dir_fd=folder)


REDRAW_LIMIT = 4096
REDRAW_READ = ("/usr/bin/hyprctl", "-j", "getoption", "debug:damage_tracking")
REDRAW_SET = (
    ("/usr/bin/hyprctl", "eval", "hl.config({ debug = { damage_tracking = 0 } })"),
    ("/usr/bin/hyprctl", "eval", "hl.config({ debug = { damage_tracking = 1 } })"),
    ("/usr/bin/hyprctl", "eval", "hl.config({ debug = { damage_tracking = 2 } })"),
)


def run_redraw(argv):
    deadline = time.monotonic() + 1
    output = bytearray()
    with selectors.DefaultSelector() as pipes, subprocess.Popen(
        argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0
    ) as child:
        try:
            for stream in (child.stdout, child.stderr):
                os.set_blocking(stream.fileno(), False)
                pipes.register(stream, selectors.EVENT_READ)
            while pipes.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                for key, _ in pipes.select(remaining):
                    # Probe one byte past the budget to distinguish exact fit from overflow.
                    budget = REDRAW_LIMIT - len(output) if key.fileobj is child.stdout else 0
                    chunk = key.fileobj.read(min(1024, budget + 1))
                    if chunk is None:  # Nonblocking raw pipe would block.
                        continue
                    if len(chunk) > budget:
                        return None
                    if chunk:
                        output.extend(chunk)
                    else:
                        pipes.unregister(key.fileobj)
            # EOF on both pipes does not guarantee the process has exited.
            code = child.wait(timeout=deadline - time.monotonic())
            if time.monotonic() <= deadline:
                return subprocess.CompletedProcess(argv, code, bytes(output), b"")
        finally:
            if child.returncode is None:
                child.kill()  # Popen's context manager closes the pipes and reaps the child.


def redraw_command(argv, runner):
    try:
        result = runner(argv)
        if result and result.returncode == 0 and not result.stderr and len(result.stdout) <= REDRAW_LIMIT:
            return result.stdout
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def redraw_mode(runner):
    raw = redraw_command(REDRAW_READ, runner)
    if raw:
        try:
            data = parse(raw, REDRAW_LIMIT)
            require(data.keys() == {"option", "int", "set"})
            require(data["option"] == "debug:damage_tracking" and type(data["set"]) is bool)
            require(type(data["int"]) is int and data["int"] in (0, 1, 2))
            return data["int"]
        except (ValueError, RecursionError):
            pass
    return None


def redraw(action, runner):
    if action == ["redraw-read"]:
        mode = redraw_mode(runner)
        return {"status": "error" if mode is None else "ok", "mode": mode}
    require(len(action) == 3 and action[0] == "redraw-switch")
    require(tuple(action[1:]) in (("1", "0"), ("2", "0"), ("0", "1"), ("0", "2")))
    expected, target = map(int, action[1:])
    mode = redraw_mode(runner)
    if mode != expected:
        return {"status": "error" if mode is None else "conflict", "mode": mode}
    output = redraw_command(REDRAW_SET[target], runner)
    actual = redraw_mode(runner)
    verified = output is not None and output.strip() in (b"", b"ok") and actual == target
    return {"status": "ok" if verified else "error", "mode": actual}


def main(action):
    if action == ["catalog"]:
        sys.stdout.buffer.write(encode(catalog(ROOT), 2 * META_LIMIT))
    elif action == ["read"]:
        try:
            data = state_io()
        except FileNotFoundError:
            data = settings(b"{}")
        sys.stdout.buffer.write(encode(data, STATE_LIMIT))
    elif action == ["write"]:
        state_io(sys.stdin.buffer.read(STATE_LIMIT+1))
    elif action[:1] in (["redraw-read"], ["redraw-switch"]):
        result = redraw(action, run_redraw)
        sys.stdout.buffer.write(encode(result, 256))
        if result["status"] != "ok":
            sys.exit(1)
    else:
        raise ValueError()


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (ValueError, TypeError, RecursionError, OSError, OverflowError):
        sys.exit("Roman refused invalid or inaccessible data")
