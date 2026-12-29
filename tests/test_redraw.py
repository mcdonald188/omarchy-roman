import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

spec = importlib.util.spec_from_file_location("roman", Path(__file__).resolve().parents[1] / "bin/roman.py")
roman = importlib.util.module_from_spec(spec)
spec.loader.exec_module(roman)
READ = ("/usr/bin/hyprctl", "-j", "getoption", "debug:damage_tracking")


def response(raw, code=0):
    return subprocess.CompletedProcess([], code, raw, b"")


def mode(value):
    return response(json.dumps({"option": READ[-1], "int": value, "set": True}).encode())


class Redraw(unittest.TestCase):
    def test_read_only(self):
        for n in (0, 1, 2):
            runner = Mock(return_value=mode(n))
            self.assertEqual(roman.redraw(["redraw-read"], runner), {"status": "ok", "mode": n})
            runner.assert_called_once_with(READ)

    def test_invalid(self):
        runner = Mock()
        for args in (["redraw-read", "0"], ["redraw-switch"], ["redraw-switch", "1", "0", "1"]):
            self.assertRaises(ValueError, roman.redraw, args, runner)
        for value in ("00", "+1", " 1", "3", "1.0", "1;exit", 1, True, None):
            for pair in ((value, "0"), ("0", value)):
                self.assertRaises(ValueError, roman.redraw, ["redraw-switch", *pair], runner)
        for pair in ("00", "11", "22", "12", "21"):
            self.assertRaises(ValueError, roman.redraw, ["redraw-switch", *pair], runner)
        runner.assert_not_called()

    def test_refuse_unknown(self):
        raw = mode(1).stdout
        for bad in (mode(True), mode(False), mode(1.0), mode("1"), mode(3), mode(-1), mode(None),
                    response(b"{"), response(b"\xff"), response(raw + b" " * 4096),
                    response(raw.replace(b"debug", b"other")), response(raw.replace(b"true", b"1")),
                    response(b'{"int":1,' + raw[1:]), response(b'{"extra":1,' + raw[1:]),
                    response(raw, 1), subprocess.TimeoutExpired(READ, 1), FileNotFoundError()):
            runner = Mock(side_effect=[bad])
            self.assertEqual(roman.redraw(["redraw-switch", "1", "0"], runner),
                             {"status": "error", "mode": None})
            self.assertEqual(runner.call_args.args, (READ,))

    def test_conflict(self):
        for expected, target, actual in ((1, 0, 0), (2, 0, 1), (0, 2, 1)):
            runner = Mock(side_effect=[mode(actual)])
            result = roman.redraw(["redraw-switch", str(expected), str(target)], runner)
            self.assertEqual(result, {"status": "conflict", "mode": actual})
            self.assertEqual(runner.call_args.args, (READ,))

    def test_verified(self):
        for before, after in ((1, 0), (2, 0), (0, 1), (0, 2)):
            runner = Mock(side_effect=[mode(before), response(b"ok\n"), mode(after)])
            result = roman.redraw(["redraw-switch", str(before), str(after)], runner)
            self.assertEqual(result, {"status": "ok", "mode": after})
            command = ("/usr/bin/hyprctl", "eval", "hl.config({ debug = { damage_tracking = %d } })" % after)
            self.assertEqual([c.args[0] for c in runner.call_args_list], [READ, command, READ])

    def test_unverified(self):
        for command, final, actual in ((response(b"", 1), mode(0), 0),
                                       (response(b"error"), mode(0), 0),
                                       (subprocess.TimeoutExpired([], 1), mode(1), 1),
                                       (response(b"ok"), mode(2), 2),
                                       (response(b"ok"), response(b""), None)):
            runner = Mock(side_effect=[mode(1), command, final])
            self.assertEqual(roman.redraw(["redraw-switch", "1", "0"], runner),
                             {"status": "error", "mode": actual})
            self.assertEqual(runner.call_args.args, (READ,))


class RedrawCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        fake = self.root / "hyprctl"
        fake.write_bytes(Path(__file__).with_name("fake_hyprctl.py").read_bytes())
        fake.chmod(0o700)
        # Exercise the isolated CLI with only the fixed executable path replaced.
        self.helper = self.root / "roman.py"
        source = Path(roman.__file__).read_text()
        source = source.replace(json.dumps(READ[0]), repr(str(fake)))
        self.assertNotIn(READ[0], source)
        self.helper.write_text(source)

    def invoke(self, case, action, expected):
        log = self.root / "calls"
        log.write_text("")
        result = subprocess.run(["/usr/bin/python3", "-I", self.helper, *action],
                                cwd=self.root, env={"CASE": case}, timeout=5,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(result.returncode, int(expected is None), result.stderr)
        self.assertEqual(json.loads(result.stdout),
                         {"status": "error" if expected is None else "ok", "mode": expected})
        return [json.loads(line) for line in log.read_text().splitlines()]

    def test_invalid_pre_read_never_sets(self):
        for case in ("stdout", "stderr", "both", "over", "partial", "warning", "nonzero",
                     "pending", "closed"):
            with self.subTest(case=case):
                calls = self.invoke(case, ["redraw-switch", "1", "0"], None)
                self.assertEqual(calls, [list(READ[1:])])
                self.assertFalse((self.root / (case + ".drained")).exists())
                if case in ("pending", "closed"):
                    with self.assertRaises(ProcessLookupError):
                        os.kill(int((self.root / "pid").read_text()), 0)

    def test_limit_switch_and_restore(self):
        read = list(READ[1:])
        self.assertEqual(self.invoke("limit", ["redraw-read"], 1), [read])
        for before, after in ((1, 0), (0, 1)):
            calls = self.invoke("normal", ["redraw-switch", str(before), str(after)], after)
            self.assertEqual(calls, [read, list(roman.REDRAW_SET[after][1:]), read])
