import io
import json
import re
from http.client import HTTPConnection
from threading import Thread
import unittest
import wave
import zipfile

from studio import Server, available, settings


def pcm_silence(length=1, rate=22050):
    raw = io.BytesIO()
    with wave.open(raw, "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        w.writeframes(bytes(2 * rate * length))
    return raw.getvalue()


class StudioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = Server(0)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def ask(self, method, path, body=b"", added=None):
        headers = {"Origin": self.server.origin, "X-Studio-Token": self.server.token}
        headers.update(added or {})
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=6)
        try:
            conn.request(method, path, body=body, headers=headers)
            res = conn.getresponse()
            return res.status, res.read(), dict(res.getheaders())
        finally:
            conn.close()

    def example(self):
        code, out, _ = self.ask("POST", "/api/example")
        self.assertEqual(code, 200)
        return json.loads(out)

    def test_page_and_same_origin(self):
        code, page, headers = self.ask("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertIn(self.server.token.encode(), page)
        self.assertEqual(self.ask("GET", "/", added={"Host": "example.invalid"})[0], 403)
        self.assertEqual(self.ask("POST", "/api/example", added={"Origin": "http://example.invalid"})[0], 403)
        self.assertEqual(self.ask("POST", "/api/example", added={"X-Studio-Token": "outro"})[0], 403)

    def test_example_exports_all_expected_files(self):
        data = self.example()
        cfg, rows = data["config"], data["rows"]
        self.assertEqual(len(rows), 33)
        with_pdf = available("reportlab","fontTools")
        code, body, headers = self.ask("POST", "/api/export", json.dumps({**cfg, "rows": rows, "pdf": with_pdf}))
        self.assertEqual(code, 200, body[:200])
        self.assertEqual(headers["X-Eventos-Exportados"], "33")
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            report = json.loads(z.read("relatorio.json"))
            self.assertEqual(report["por_peca"], {"bumbo":9,"caixa":8,"chimbal":16})
            self.assertTrue(z.read("batidas.mid").startswith(b"MThd"))
            self.assertIn(b"score-partwise", z.read("partitura.musicxml"))
            self.assertIn("revisao.csv", z.namelist())
            if with_pdf:
                for name in ("partitura.pdf","tablatura.pdf"):
                    self.assertTrue(z.read(name).startswith(b"%PDF"))

    def test_uncertain_hihat_does_not_disappear_and_needs_consent(self):
        data = self.example()
        r = data["rows"][0]
        r.update(peca="chimbal_incerto", acao="manter")
        payload = {**data["config"], "rows": data["rows"]}
        code, _, _ = self.ask("POST","/api/export",json.dumps(payload))
        self.assertEqual(code,422)
        payload["confirmar_parcial"] = True
        code, zip_body, _ = self.ask("POST","/api/export",json.dumps(payload))
        self.assertEqual(code,200,zip_body[:100])
        with zipfile.ZipFile(io.BytesIO(zip_body)) as bundle:
            report = json.loads(bundle.read("relatorio.json"))
            self.assertEqual(report["ataques_exportados"],32)
            self.assertEqual(report["pendencias_nao_exportadas"],1)
            self.assertIn("chimbal_incerto",bundle.read("revisao.csv").decode("utf-8-sig"))

    def test_session_roundtrip_and_invalid_inputs(self):
        data = self.example()
        data["rows"][0]["acao"]="remover"
        status, body, _ = self.ask("POST","/api/session",json.dumps({"formato":"miranda-studio-1",**data}))
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body)["rows"][0]["acao"],"remover")
        self.assertEqual(self.ask("POST","/api/session",'{"formato":"miranda-studio-1"}')[0],422)
        self.assertEqual(self.ask("POST","/api/csv",b"outra_coluna\n1\n")[0],422)
        self.assertEqual(settings({"origem":0.000001})["origem"],0.000001)

    def test_no_export_of_silent_session(self):
        data = self.example()
        self.assertEqual(self.ask("POST","/api/export",json.dumps({**data["config"],"rows":[]}))[0],422)

    @unittest.skipUnless(available("numpy","scipy"),"Detector WAV opcional")
    def test_silence_not_invented(self):
        status, body, _ = self.ask("POST","/api/wav?bpm=120&compassos=auto",pcm_silence(5))
        self.assertEqual(status,200,body)
        self.assertEqual(json.loads(body)["rows"],[])
        self.assertEqual(json.loads(body)["config"]["compassos"],3)

    @unittest.skipUnless(available("numpy","scipy"),"Detector WAV opcional")
    def test_audio_candidates_review_and_generic_hat(self):
        import numpy as np
        from scipy.io import wavfile
        rate=22050
        x=np.zeros(rate*2,dtype=np.int16)
        n=800
        onset=11000
        x[onset:onset+n]=(25000*np.sin(2*np.pi*7200*np.arange(n)/rate)).astype(np.int16)
        blob=io.BytesIO();wavfile.write(blob,rate,x)
        status,body,_=self.ask("POST","/api/wav?bpm=120&compassos=auto",blob.getvalue())
        self.assertEqual(status,200,body)
        rows=json.loads(body)["rows"]
        self.assertTrue(rows)
        self.assertIn("chimbal_incerto",[r["peca"] for r in rows])
        self.assertTrue(all(r["acao"]=="revisar" for r in rows))
