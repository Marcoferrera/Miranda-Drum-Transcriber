import io
import json
import unittest
import zipfile

from studio import available, export_zip
import gerar


@unittest.skipUnless(available("mido"), "Importação MIDI é opcional")
class MidiImportTest(unittest.TestCase):
    @staticmethod
    def as_blob(mid):
        buf = io.BytesIO()
        mid.save(file=buf)
        return buf.getvalue()

    def test_known_33_export_import_export_same_midi(self):
        import mido
        from pathlib import Path
        from midi_import import import_midi
        root = Path(__file__).resolve().parents[1]
        hits = gerar.extract(gerar.read_detections(root / "examples/quatro-compassos.csv", gerar.exact(120), gerar.exact(0), 4), 4)
        first = gerar.midi_bytes(hits, gerar.exact(120), 4)
        rows, config, ignored = import_midi(first)
        self.assertEqual(len(rows), 33)
        self.assertEqual((config["compassos"],ignored,config["bpm"]), (4,0,120))
        result, report = export_zip({**config,"rows":rows,"pdf":False})
        self.assertEqual(report["ataques_exportados"], 33)
        with zipfile.ZipFile(io.BytesIO(result)) as z:
            self.assertEqual(z.read("batidas.mid"),first)
            self.assertIn(b"score-partwise",z.read("partitura.musicxml"))
            self.assertEqual(json.loads(z.read("relatorio.json"))["ataques_exportados"],33)

    def test_type1_preserves_late_simultaneous_and_review(self):
        import mido
        from midi_import import import_midi
        file=mido.MidiFile(type=1,ticks_per_beat=480)
        t=file.add_track()
        t.append(mido.MetaMessage("set_tempo",tempo=750000))
        t.append(mido.MetaMessage("time_signature",numerator=4,denominator=4))
        t.append(mido.MetaMessage("end_of_track",time=3840))
        drums=file.add_track()
        drums.extend([
            mido.Message("note_on",note=36,channel=9,velocity=110,time=1920),
            mido.Message("note_on",note=38,channel=9,velocity=90,time=0),
            mido.Message("note_on",note=44,channel=9,velocity=72,time=0),
            mido.Message("note_on",note=29,channel=9,velocity=50,time=120),
            mido.Message("note_on",note=38,channel=0,velocity=100,time=0),
            mido.Message("note_on",note=38,channel=9,velocity=0,time=120),
        ])
        rows,config,ignored=import_midi(self.as_blob(file))
        self.assertEqual(config["bpm"],80)
        self.assertEqual(config["compassos"],2)
        self.assertEqual(ignored,1)
        self.assertEqual([(r["compasso"],r["semicolcheia"],r["peca"],r["velocidade"]) for r in rows[:3]],
                         [(2,1,"bumbo",110),(2,1,"caixa",90),(2,1,"pedal",72)])
        self.assertEqual(rows[3]["acao"],"revisar")
        self.assertIn("nota_midi_nao_mapeada",rows[3]["aviso"])

    def test_rejects_variable_tempo_non44_and_no_channel10(self):
        import mido
        from midi_import import import_midi
        for choice,message in [("bpm","muda de andamento"),("meter","diferente de 4/4"),("channel","canal GM 10")]:
            with self.subTest(choice=choice):
                file=mido.MidiFile(type=0)
                t=file.add_track()
                if choice=="bpm":
                    t.append(mido.MetaMessage("set_tempo",tempo=750000,time=48))
                if choice=="meter":
                    t.append(mido.MetaMessage("time_signature",numerator=3,denominator=4))
                t.append(mido.Message("note_on",note=38,velocity=95,channel=0 if choice=="channel" else 9))
                with self.assertRaisesRegex(ValueError,message):
                    import_midi(self.as_blob(file))

    def test_collision_stays_in_review(self):
        import mido
        from midi_import import import_midi
        file=mido.MidiFile(type=0)
        t=file.add_track()
        t.append(mido.Message("note_on",note=35,velocity=80,channel=9))
        t.append(mido.Message("note_on",note=36,velocity=90,channel=9,time=5))
        rows,_,_=import_midi(self.as_blob(file))
        self.assertTrue(all(r["acao"]=="revisar" and "colisao" in r["aviso"] for r in rows))
