import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


class PublicExample(unittest.TestCase):
    def test_known_events_make_midi_and_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "result"
            subprocess.run(
                [sys.executable, str(ROOT / "gerar.py"), "--eventos",
                 str(ROOT / "examples/quatro-compassos.csv"), "--bpm", "120",
                 "--compassos", "4", "--saida", str(destination)],
                check=True, capture_output=True, text=True,
            )
            report = json.loads((destination / "relatorio.json").read_text(encoding="utf-8"))
            self.assertEqual(report["compassos"], 4)
            self.assertEqual(report["ataques_exportados"], 33)
            self.assertEqual(report["por_peca"], {"chimbal": 16, "caixa": 8, "bumbo": 9})
            self.assertEqual(report["pendencias_nao_exportadas"], 0)
            self.assertTrue((destination / "batidas.mid").read_bytes().startswith(b"MThd"))
            score = ElementTree.parse(destination / "partitura.musicxml")
            self.assertEqual(len(score.findall(".//measure")), 4)
            self.assertEqual(len(score.findall(".//note/instrument")), 33)
