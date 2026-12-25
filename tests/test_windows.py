"""GDI contract tests. All device handles and functions are fakes."""

import ctypes
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call

from printguard_spool import Paper, PreflightError
from printguard_spool._windows import _api, _Bitmap, _check_queue, _geometry, _send


class AdapterTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows ABI")
    def test_abi(self):
        api = _api()
        self.assertEqual(ctypes.sizeof(_Bitmap), 40)
        self.assertEqual(len(api.SetDIBitsToDevice.argtypes), 12)

    def test_queue(self):
        mode = SimpleNamespace(Copies=1, Scale=100, Orientation=1)
        info = dict(
            pPrinterName="Example", pDevMode=mode, Status=0, Attributes=0, pPortName="Demo"
        )
        _check_queue("example", info)
        for attr, value in (
            ("Status", 128),
            ("Attributes", 0x400),
            ("pPortName", "FILE:"),
            ("pPrinterName", "Other"),
        ):
            with self.assertRaises(PreflightError):
                _check_queue("Example", {**info, attr: value})
        mode.Copies = 2
        with self.assertRaises(PreflightError):
            _check_queue("Example", info)

    def test_geometry(self):
        caps = {8: 180, 10: 170, 88: 200, 90: 200, 110: 200, 111: 200, 112: 10, 113: 20}
        self.assertEqual(_geometry(caps.get), Paper(200, 200, 200, 10, 20, 10, 10))
        caps[90] = 300
        with self.assertRaises(PreflightError):
            _geometry(caps.get)

    def fake_api(self):
        api = Mock()
        for method in (api.StartDocW, api.StartPage, api.EndPage, api.EndDoc):
            method.return_value = 1
        api.SetDIBitsToDevice.return_value = 3
        return api

    def test_success(self):
        api = self.fake_api()
        from printguard_spool import Raster

        _send(api, 42, Raster(2, 3, bytes([0, 0, 255, 0, 0, 255, 0, 0]) * 3))
        self.assertEqual(
            [c[0] for c in api.mock_calls],
            ["StartDocW", "StartPage", "SetDIBitsToDevice", "EndPage", "EndDoc"],
        )
        args = api.SetDIBitsToDevice.call_args.args
        self.assertEqual(args[9][:3], bytes((0, 0, 255)))
        self.assertEqual(api.EndDoc.call_args, call(42))

    def test_incomplete(self):
        for stage in ("StartDocW", "StartPage", "SetDIBitsToDevice", "EndPage", "EndDoc"):
            api = self.fake_api()
            getattr(api, stage).return_value = 0
            with self.subTest(stage=stage), self.assertRaises(OSError):
                from printguard_spool import Raster

                _send(api, 42, Raster(2, 3, bytes(24)))
            self.assertEqual(api.AbortDoc.call_count, int(stage != "StartDocW"))
