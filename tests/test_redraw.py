import importlib.util
import json
from pathlib import Path
import subprocess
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
            runner.assert_called_once_with(READ, stdin=subprocess.DEVNULL, capture_output=True, timeout=1)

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
