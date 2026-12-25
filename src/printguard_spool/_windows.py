"""Windows GDI backend. Imported only in a live Windows worker."""

import ctypes as c
from contextlib import contextmanager
from ctypes import wintypes as wt

from ._paper import Paper, PreflightError


class _Doc(c.Structure):
    _fields_ = [
        ("size", c.c_int),
        ("name", wt.LPCWSTR),
        ("output", wt.LPCWSTR),
        ("datatype", wt.LPCWSTR),
        ("flags", wt.DWORD),
    ]


class _Bitmap(c.Structure):
    _fields_ = [
        ("size", wt.DWORD),
        ("width", wt.LONG),
        ("height", wt.LONG),
        ("planes", wt.WORD),
        ("bpp", wt.WORD),
        ("compression", wt.DWORD),
        ("length", wt.DWORD),
        ("xppm", wt.LONG),
        ("yppm", wt.LONG),
        ("used", wt.DWORD),
        ("important", wt.DWORD),
    ]


def _api():
    api = c.WinDLL("gdi32", use_last_error=True)
    dc = wt.HDC
    string = wt.LPCWSTR
    integer = c.c_int
    api.CreateDCW.argtypes = [string, string, string, c.c_void_p]
    api.CreateDCW.restype = dc
    api.GetDeviceCaps.argtypes = [dc, integer]
    api.StartDocW.argtypes = [dc, c.POINTER(_Doc)]
    for func in (api.StartPage, api.EndPage, api.EndDoc, api.AbortDoc, api.DeleteDC):
        func.argtypes = [dc]
    api.SetDIBitsToDevice.argtypes = [
        dc,
        integer,
        integer,
        wt.DWORD,
        wt.DWORD,
        integer,
        integer,
        wt.UINT,
        wt.UINT,
        c.c_void_p,
        c.POINTER(_Bitmap),
        wt.UINT,
    ]
    return api


def _check_queue(name, info):
    # Busy and actively printing queues are normal. Reject reported fault flags,
    # file ports and settings that can silently change the number or size of copies.
    allowed = 0x100 | 0x200 | 0x400 | 0x2000 | 0x4000 | 0x8000 | 0x10000 | 0x1000000
    mode = info["pDevMode"]
    if (
        not name
        or name.casefold() != info["pPrinterName"].casefold()
        or info["Status"] & ~allowed
        or info["Attributes"] & 0x400
        or (info["pPortName"] or "").upper() in ("FILE:", "PORTPROMPT:")
        or not mode
        or mode.Copies != 1
        or mode.Scale != 100
        or mode.Orientation != 1
    ):
        raise PreflightError("queue")


def _geometry(get):
    # HORZRES, VERTRES, LOGPIXELSX/Y, PHYSICALWIDTH/HEIGHT, PHYSICALOFFSETX/Y.
    w, h, dx, dy, pw, ph, x, y = map(get, (8, 10, 88, 90, 110, 111, 112, 113))
    if dx != dy or w <= 0 or h <= 0:
        raise PreflightError("geometry")
    return Paper(pw, ph, dx, x, y, pw - w - x, ph - h - y)


def _send(api, dc, image):
    w, h = image.width, image.height
    # A negative height specifies a top-down, uncompressed 24-bit DIB.
    data = image.data
    bitmap = _Bitmap(c.sizeof(_Bitmap), w, -h, 1, 24, 0, len(data), 0, 0, 0, 0)
    doc = _Doc(c.sizeof(_Doc), "PrintGuard Spool", None, None, 0)
    if api.StartDocW(dc, c.byref(doc)) <= 0:
        raise OSError("start")
    try:
        if api.StartPage(dc) <= 0:
            raise OSError("page")
        rows = api.SetDIBitsToDevice(dc, 0, 0, w, h, 0, 0, 0, h, data, c.byref(bitmap), 0)
        if rows != h or api.EndPage(dc) <= 0 or api.EndDoc(dc) <= 0:
            raise OSError("incomplete")
    except BaseException:
        api.AbortDoc(dc)
        raise


@contextmanager
def printer_context(name):
    import win32print

    handle = win32print.OpenPrinter(name)
    try:
        _check_queue(name, win32print.GetPrinter(handle, 2))
    finally:
        win32print.ClosePrinter(handle)
    api = _api()
    dc = api.CreateDCW("WINSPOOL", name, None, None)
    if not dc:
        raise PreflightError("device")
    try:
        paper = _geometry(lambda index: api.GetDeviceCaps(dc, index))
        yield paper, lambda image: _send(api, dc, image)
    finally:
        api.DeleteDC(dc)
