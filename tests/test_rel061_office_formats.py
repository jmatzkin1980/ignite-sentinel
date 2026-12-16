"""REL-061 (D-1 = B): `.xlsx` and `.pptx` read with the stdlib zip/XML reader, like `.docx`."""
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from sentinel import source_formats
from sentinel.source_formats import (SUPPORTED_SUFFIXES, PptxError, SourceFormatError, XlsxError, read_pptx,
                                     read_source, read_xlsx, target_suffix)

NS_S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
REL_T = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"


def _rels(items):
    body = "".join(f'<Relationship Id="{i}" Type="{REL_T}{t}" Target="{target}"/>' for i, t, target in items)
    return f'<Relationships xmlns="{NS_REL}">{body}</Relationships>'


def _write(path: Path, parts: dict[str, str]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in parts.items():
            archive.writestr(name, data)
    return path


def make_xlsx(path: Path) -> Path:
    sheet1 = (f'<worksheet xmlns="{NS_S}"><sheetData>'
              '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="inlineStr"><is><t>Moneda</t></is></c></row>'
              '<row r="2"/>'
              '<row r="3"><c r="A3" t="s"><v>2</v></c><c r="B3"><v>1250.5</v></c><c r="D3" t="b"><v>1</v></c></row>'
              '</sheetData></worksheet>')
    sheet2 = (f'<worksheet xmlns="{NS_S}"><sheetData>'
              '<row r="1"><c r="A1" t="s"><v>3</v></c><c r="B1"><v>42</v></c></row></sheetData></worksheet>')
    return _write(path, {
        "xl/workbook.xml": (f'<workbook xmlns="{NS_S}" xmlns:r="{NS_R}"><sheets>'
                            '<sheet name="Proveedores" sheetId="1" r:id="rId1"/>'
                            '<sheet name="Ordenes" sheetId="2" r:id="rId2"/></sheets></workbook>'),
        "xl/_rels/workbook.xml.rels": _rels([("rId1", "worksheet", "worksheets/sheet1.xml"),
                                              ("rId2", "worksheet", "/xl/worksheets/sheet2.xml")]),
        "xl/sharedStrings.xml": (f'<sst xmlns="{NS_S}"><si><t>Proveedor</t></si><si><t>Monto</t></si>'
                                 '<si><r><t>Acme </t></r><r><t>SA</t></r></si><si><t>Total</t></si></sst>'),
        "xl/worksheets/sheet1.xml": sheet1,
        "xl/worksheets/sheet2.xml": sheet2,
        "xl/media/image1.png": "not extracted",
    })


def make_pptx(path: Path) -> Path:
    def slide(*texts):
        shapes = "".join(f'<p:sp><p:txBody><a:p><a:r><a:t>{t}</a:t></a:r></a:p></p:txBody></p:sp>' for t in texts)
        return f'<p:sld xmlns:p="{NS_P}" xmlns:a="{NS_A}"><p:cSld><p:spTree>{shapes}</p:spTree></p:cSld></p:sld>'

    notes = (f'<p:notes xmlns:p="{NS_P}" xmlns:a="{NS_A}"><p:cSld><p:spTree>'
             '<p:sp><p:nvSpPr><p:nvPr><p:ph type="sldNum"/></p:nvPr></p:nvSpPr><p:txBody><a:p><a:r><a:t>2</a:t></a:r></a:p></p:txBody></p:sp>'
             '<p:sp><p:nvSpPr><p:nvPr><p:ph type="body"/></p:nvPr></p:nvSpPr><p:txBody><a:p><a:r><a:t>Confirmar con Compras</a:t></a:r></a:p></p:txBody></p:sp>'
             '</p:spTree></p:cSld></p:notes>')
    return _write(path, {
        # ids deliberately out of file order: presentation order must win
        "ppt/presentation.xml": (f'<p:presentation xmlns:p="{NS_P}" xmlns:r="{NS_R}"><p:sldIdLst>'
                                 '<p:sldId id="256" r:id="rId5"/><p:sldId id="257" r:id="rId4"/></p:sldIdLst></p:presentation>'),
        "ppt/_rels/presentation.xml.rels": _rels([("rId4", "slide", "slides/slide1.xml"),
                                                   ("rId5", "slide", "slides/slide2.xml")]),
        "ppt/slides/slide1.xml": slide("Cierre de cuentas por pagar"),
        "ppt/slides/slide2.xml": slide("Alta de proveedores", "Aprobacion de orden de compra"),
        "ppt/slides/_rels/slide1.xml.rels": _rels([("rId1", "notesSlide", "../notesSlides/notesSlide1.xml")]),
        "ppt/notesSlides/notesSlide1.xml": notes,
        "ppt/media/image1.png": "not extracted",
    })


class OfficeFormatsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_suffixes_supported_and_workspace_copy_is_markdown(self):
        self.assertIn(".xlsx", SUPPORTED_SUFFIXES)
        self.assertIn(".pptx", SUPPORTED_SUFFIXES)
        self.assertEqual(target_suffix(Path("a.XLSX")), ".md")
        self.assertEqual(target_suffix(Path("a.pptx")), ".md")

    def test_xlsx_sheets_shared_inline_and_numbers(self):
        result = read_source(make_xlsx(self.dir / "prov.xlsx"), extracted_at="2026-01-01")
        self.assertEqual(result.kind, "xlsx")
        self.assertEqual(result.images, [])
        text = result.text
        self.assertLess(text.index("## Proveedores"), text.index("## Ordenes"))
        self.assertIn("| Proveedor | Monto | Moneda |", text)
        self.assertIn("| Acme SA | 1250.5 |  | TRUE |", text)
        self.assertIn("| Total | 42 |", text)
        self.assertNotIn("not extracted", text)
        self.assertNotIn("| --- | --- | --- | --- |\n|  |", text)  # the empty row is skipped

    def test_pptx_slides_in_presentation_order_with_notes(self):
        result = read_source(make_pptx(self.dir / "deck.pptx"), extracted_at="2026-01-01")
        self.assertEqual(result.kind, "pptx")
        text = result.text
        self.assertLess(text.index("## Slide 1"), text.index("## Slide 2"))
        self.assertLess(text.index("Alta de proveedores"), text.index("Cierre de cuentas por pagar"))
        self.assertIn("Notes: Confirmar con Compras", text)
        self.assertEqual(text.count("Notes:"), 1)
        self.assertNotIn("Notes: 2", text)

    def test_deterministic(self):
        for maker, reader in ((make_xlsx, read_xlsx), (make_pptx, read_pptx)):
            path = maker(self.dir / f"d{maker.__name__}.zip")
            self.assertEqual(reader(path, extracted_at="x").text, reader(path, extracted_at="x").text)

    def test_corrupt_and_not_office_refused_naming_the_file(self):
        bad = self.dir / "roto.xlsx"
        bad.write_bytes(b"this is not a zip")
        with self.assertRaises(XlsxError) as ctx:
            read_source(bad)
        self.assertIn("roto.xlsx", str(ctx.exception))
        wrong = _write(self.dir / "otro.pptx", {"hello.txt": "x"})
        with self.assertRaises(PptxError) as ctx:
            read_source(wrong)
        self.assertIn("otro.pptx", str(ctx.exception))
        self.assertTrue(issubclass(PptxError, SourceFormatError))
        broken = _write(self.dir / "xml.xlsx", {"xl/workbook.xml": "<workbook"})
        with self.assertRaises(XlsxError):
            read_xlsx(broken)

    def test_size_and_entry_limits(self):
        xlsx, pptx = make_xlsx(self.dir / "big.xlsx"), make_pptx(self.dir / "big.pptx")
        with mock.patch.object(source_formats, "MAX_UNCOMPRESSED_BYTES", 10):
            with self.assertRaisesRegex(XlsxError, "too large"):
                read_source(xlsx)
            with self.assertRaisesRegex(PptxError, "too large"):
                read_source(pptx)
        with mock.patch.object(source_formats, "MAX_ENTRIES", 2):
            with self.assertRaisesRegex(XlsxError, "too large"):
                read_source(xlsx)


if __name__ == "__main__":
    unittest.main()
