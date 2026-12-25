"""Check physical geometry before handing a bitmap to the printer."""

from dataclasses import dataclass, field
from math import ceil, isfinite
from threading import Lock

MAX_BYTES = 16 * 1024 * 1024
MAX_PIXELS = 20_000_000
_pdf_lock = Lock()


class PreflightError(ValueError):
    """A short, document-independent reason for rejecting a page."""


@dataclass(frozen=True)
class Paper:
    """All measurements are device pixels, except the square-pixel DPI."""

    width: int
    height: int
    dpi: int
    left: int = 0
    top: int = 0
    right: int = 0
    bottom: int = 0

    def __post_init__(self):
        if any(type(v) is not int or v < 0 for v in vars(self).values()):
            raise PreflightError("geometry")
        if (
            not 72 <= self.dpi <= 1200
            or self.left + self.right >= self.width
            or self.top + self.bottom >= self.height
            or self.width * self.height > MAX_PIXELS
            or max(self.width, self.height) > 32767
        ):
            raise PreflightError("geometry")

    @property
    def printable(self) -> tuple[int, int, int, int]:
        return self.left, self.top, self.width - self.right, self.height - self.bottom


def validate_pdf(pdf: bytes) -> None:
    if not isinstance(pdf, bytes) or len(pdf) > MAX_BYTES or not pdf.startswith(b"%PDF-"):
        raise PreflightError("input")


@dataclass(frozen=True)
class Raster:
    """Top-down BGR pixels with rows padded to a four-byte boundary."""

    width: int
    height: int
    data: bytes = field(repr=False)

    @property
    def stride(self):
        return (self.width * 3 + 3) & ~3

    def __post_init__(self):
        if self.width <= 0 or self.height <= 0 or len(self.data) != self.height * self.stride:
            raise PreflightError("raster")


def _crop(bitmap, paper):
    x0, y0, x1, y1 = paper.printable
    w, h = x1 - x0, y1 - y0
    stride = (3 * w + 3) & ~3
    target = bytearray(b"\xff") * (stride * h)
    if (
        bitmap.stride < 3 * bitmap.width
        or abs(bitmap.width - paper.width) > 1
        or abs(bitmap.height - paper.height) > 1
    ):
        raise PreflightError("size")
    pixels = memoryview(bitmap.buffer).cast("B")
    ink = False
    for y in range(bitmap.height):
        start = y * bitmap.stride
        row = bytes(pixels[start : start + 3 * bitmap.width])
        if not row.strip(b"\xff"):
            continue
        ink = True
        if not y0 <= y < y1 or row[: 3 * x0].strip(b"\xff") or row[3 * x1 :].strip(b"\xff"):
            raise PreflightError("overflow")
        visible = row[3 * x0 : 3 * x1]
        offset = (y - y0) * stride
        target[offset : offset + len(visible)] = visible
    if not ink:
        raise PreflightError("blank")
    return Raster(w, h, bytes(target))


def _render(pdf: bytes, paper: Paper) -> Raster:
    import pypdfium2 as pdfium
    import pypdfium2.raw as raw

    with pdfium.PdfDocument(pdf) as doc:
        if len(doc) != 1:
            raise PreflightError("pages")
        page = doc[0]
        try:
            scale = paper.dpi / 72
            w, h = (value * scale for value in page.get_size())
            if not all(isfinite(x) and x > 0 for x in (w, h)):
                raise PreflightError("size")
            if (
                abs(w - paper.width) > 1
                or abs(h - paper.height) > 1
                or ceil(w) * ceil(h) > MAX_PIXELS
            ):
                raise PreflightError("size")
            bitmap = page.render(scale=scale, force_bitmap_format=raw.FPDFBitmap_BGR)
            try:
                return _crop(bitmap, paper)
            finally:
                bitmap.close()
        finally:
            page.close()


def preflight(pdf: bytes, paper: Paper) -> Raster:
    """Return the printable BGR rectangle without stretching or shrinking content."""
    validate_pdf(pdf)
    try:
        # PDFium calls in this module are serialized even for separate documents.
        with _pdf_lock:
            return _render(pdf, paper)
    except PreflightError:
        raise
    except Exception:
        raise PreflightError("decode") from None
