"""Exercise a real PDF render and two ledger sessions without accessing any printer."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import pypdfium2 as pdfium
import pypdfium2.raw as raw

from printguard_spool import Outcome, Paper, PrintGuard


def main():
    stream = BytesIO()
    with pdfium.PdfDocument.new() as doc:
        page = doc.new_page(144, 216)
        box = raw.FPDFPageObj_CreateNewRect(18, 20, 108, 124)
        raw.FPDFPageObj_SetFillColor(box, 20, 80, 140, 255)
        raw.FPDFPath_SetDrawMode(box, raw.FPDF_FILLMODE_WINDING, 0)
        raw.FPDFPage_InsertObject(page, box)
        page.gen_content()
        page.close()
        doc.save(stream)
    data = stream.getvalue()
    paper = Paper(600, 900, 300, 12, 12, 12, 12)
    with TemporaryDirectory() as temp:
        path = Path(temp) / "demo.db"
        first = PrintGuard(path, create=True).simulate("demo-1", data, paper=paper)
        second = PrintGuard(path).simulate("demo-1", data, paper=paper)
        print("Simulation only. No printer access.")
        print("Initial submission", first.outcome, "attempts", first.attempts)
        print("Same ID after reopening", second.outcome, "previous", second.previous)
        if (
            first.outcome != Outcome.QUEUED
            or second.outcome != Outcome.DUPLICATE
            or second.previous != Outcome.QUEUED
            or second.attempts != 0
        ):
            raise SystemExit("Unexpected simulation result")


if __name__ == "__main__":
    main()
