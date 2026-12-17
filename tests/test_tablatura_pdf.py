from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch
from importlib.util import find_spec

from gerar import KIT, grids, tab_pdf


@skipUnless(find_spec("reportlab"), "PDF requer reportlab")
class TablaturaPDFTest(TestCase):
    def test_linhas_dentro_dos_cartoes_sem_sobreposicao(self):
        from reportlab.lib.pagesizes import A4

        for bars, expected_pages in ((4, 1), (8, 1), (9, 2)):
            with self.subTest(compassos=bars):
                with patch("reportlab.pdfgen.canvas.Canvas") as factory:
                    canvas = factory.return_value
                    canvas.stringWidth.return_value = 0
                    tab_pdf(Path("mock.pdf"), grids([], bars), "Teste", 120)
                self.assertEqual(canvas.showPage.call_count, expected_pages)
                boxes = []
                lines = []
                for name, args, _ in canvas.method_calls:
                    if name == "roundRect":
                        boxes.append(args[:4])
                        lines.append([])
                    if name == "drawString" and args[2] in {kit[3] for kit in KIT.values()}:
                        lines[-1].append(args)
                self.assertEqual(len(boxes), bars)
                for (x, y, w, h), rows in zip(boxes, lines):
                    self.assertGreater(y, 55)
                    self.assertLess(y + h, A4[1] - 143)
                    self.assertLess(x + w, A4[0])
                    self.assertEqual(len(rows), len(KIT))
                    self.assertTrue(all(x < rx < x+w and y+4 < ry < y+h-10 for rx, ry, _ in rows))
                for i, (x, y, w, h) in enumerate(boxes):
                    for xx, yy, ww, hh in boxes[i+1:((i//8)+1)*8]:
                        self.assertTrue(x+w <= xx or xx+ww <= x or y+h <= yy or yy+hh <= y)
