import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
import wave
import zipfile

from studio import audio_rows, available, export_zip


class FluxoAvancado(unittest.TestCase):
    @unittest.skipUnless(available("numpy", "scipy"), "WAV requer numpy/scipy")
    def test_wav_origem_colisao_e_simultaneidade(self):
        cfg = {"bpm": "120", "origem": "1", "compassos": "1"}
        hits = [(0.950, "bumbo"), (1.000, "bumbo"), (1.001, "caixa"),
                (1.002, "chimbal"), (1.250, "bumbo"), (1.251, "bumbo"),
                (2.870, "caixa"), (2.999, "caixa"), (3.000, "bumbo")]
        raw = io.BytesIO()
        with wave.open(raw, "wb") as wav:
            wav.setparams((1, 2, 22050, 0, "NONE", "PCM"))
            wav.writeframes(bytes(22050 * 2 * 4))
        original = raw.getvalue()
        with patch("detector.detect_file", return_value=hits):
            rows, config, duration = audio_rows(original, cfg)
        self.assertEqual(raw.getvalue(), original)
        self.assertEqual(duration, 4)
        self.assertTrue(all(r["acao"] == "revisar" for r in rows))
        self.assertIn("fora_dos_compassos", rows[0]["aviso"])
        self.assertNotIn("colisao", rows[1]["aviso"])
        self.assertTrue(all(r["semicolcheia"] == 1 for r in rows[1:4]))
        self.assertTrue(all("colisao" in r["aviso"] for r in rows[4:6]))
        self.assertEqual(rows[6]["semicolcheia"], 16)
        self.assertTrue(all("fora_dos_compassos" in r["aviso"] for r in rows[7:9]))
        for i in (1, 2, 3, 6):
            rows[i]["acao"] = "manter"
        rows[3]["peca"] = "aberto"
        with self.assertRaisesRegex(ValueError, "explicitamente"):
            export_zip({**config, "rows": rows})
        blob, report = export_zip({**config, "rows": rows, "confirmar_parcial": True})
        self.assertEqual(report["por_peca"], {"bumbo": 1, "caixa": 2, "aberto": 1})
        self.assertEqual(report["pendencias_nao_exportadas"], 5)
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            xml = ET.fromstring(z.read("partitura.musicxml"))
            self.assertEqual(len(xml.findall(".//unpitched")), 4)
            self.assertEqual(len(xml.findall(".//chord")), 1)
            self.assertTrue(z.read("batidas.mid").startswith(b"MThd"))

    def test_cli_preserva_arquivo_e_saida_existente(self):
        repo = Path(__file__).resolve().parents[1]
        src = repo / "examples" / "quatro-compassos.csv"
        original = src.read_bytes()
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "resultado"
            cmd = [sys.executable, str(repo / "gerar.py"), "--eventos", str(src),
                   "--bpm", "120", "--compassos", "4", "--saida", str(out)]
            subprocess.run(cmd, capture_output=True, check=True)
            saved = {p.name: p.read_bytes() for p in out.iterdir()}
            self.assertEqual(json.loads(saved["relatorio.json"])["ataques_exportados"], 33)
            err = subprocess.run(cmd, capture_output=True)
            self.assertEqual(err.returncode, 2)
            self.assertIn("não sobrescrever".encode(), err.stderr)
            self.assertEqual(saved, {p.name: p.read_bytes() for p in out.iterdir()})
        self.assertEqual(src.read_bytes(), original)
