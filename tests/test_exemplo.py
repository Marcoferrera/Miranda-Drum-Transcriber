import csv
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

    def test_uncertain_hi_hat_waits_for_explicit_articulation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            events = root / "eventos.csv"
            events.write_text("segundo,peca\n0,bumbo\n0.125,chimbal_incerto\n", encoding="utf-8")

            def run(flag, source, folder):
                dest = root / folder
                command = [sys.executable, str(ROOT / "gerar.py"), flag, str(source),
                           "--bpm", "120", "--compassos", "1", "--saida", str(dest)]
                result = subprocess.run(command, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                return dest, json.loads(result.stdout)

            dest, report = run("--eventos", events, "primeira")
            self.assertEqual(report["por_peca"], {"bumbo": 1})
            self.assertEqual(report["pendencias_nao_exportadas"], 1)
            midi = (dest / "batidas.mid").read_bytes()
            self.assertIn(bytes([0x99, 36, 90]), midi)
            self.assertNotIn(bytes([0x99, 42, 90]), midi)
            score = ElementTree.parse(dest / "partitura.musicxml")
            self.assertEqual(len(score.findall(".//note/instrument")), 1)

            review = dest / "revisao.csv"
            with review.open(encoding="utf-8-sig", newline="") as input_file:
                reader = csv.DictReader(input_file)
                rows = list(reader)
                fields = reader.fieldnames
            self.assertEqual(rows[1]["peca_original"], "chimbal_incerto")
            self.assertEqual(rows[1]["acao"], "revisar")
            self.assertIn("chimbal_sem_articulacao_confirmada", rows[1]["aviso"])

            def write_review(label):
                rows[1].update(peca=label, acao="manter")
                with review.open("w", encoding="utf-8-sig", newline="") as output_file:
                    writer = csv.DictWriter(output_file, fieldnames=fields)
                    writer.writeheader()
                    writer.writerows(rows)

            write_review("chimbal_incerto")
            _, report = run("--revisao", review, "ainda_incerto")
            self.assertEqual(report["por_peca"], {"bumbo": 1})
            self.assertEqual(report["pendencias_nao_exportadas"], 1)

            for label, note in (("chimbal", 42), ("pedal", 44), ("aberto", 46)):
                with self.subTest(label=label):
                    write_review(label)
                    dest, report = run("--revisao", review, "confirmado_" + label)
                    self.assertEqual(report["por_peca"], {"bumbo": 1, label: 1})
                    self.assertEqual(report["pendencias_nao_exportadas"], 0)
                    self.assertIn(bytes([0x99, note, 90]), (dest / "batidas.mid").read_bytes())
