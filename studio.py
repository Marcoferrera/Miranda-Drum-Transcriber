"""Interface local do Miranda Drum Transcriber. Python 3.10+."""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import io
import json
from pathlib import Path
import re
import secrets
import tempfile
from threading import Lock, Timer
from urllib.parse import parse_qs, urlsplit
import wave
import webbrowser
import zipfile

import gerar

ROOT = Path(__file__).resolve().parent
STATIC = {
    "/studio.css": ("studio.css", "text/css; charset=utf-8"),
    "/studio.js": ("studio.js", "text/javascript; charset=utf-8"),
}
MAX_WAV = 96 * 1024**2
MAX_JSON = 4 * 1024**2
MAX_CSV = 1024**2
MAX_MIDI = 2 * 1024**2
MAX_ROWS = 4096
MAX_SECONDS = 180
NUMBER = re.compile(r"\d{1,4}(?:\.\d{1,6})?\Z")
PIECES = {"bumbo": "Bumbo", "caixa": "Caixa", "chimbal": "Chimbal fechado",
          "aberto": "Chimbal aberto", "pedal": "Chimbal de pedal",
          "chimbal_incerto": "Chimbal incerto", "ride": "Ride", "sino": "Sino", "crash": "Crash"}


def available(*names):
    return all(importlib.util.find_spec(n) is not None for n in names)


def number(value, label):
    value = (format(value, ".6f").rstrip("0").rstrip(".") if isinstance(value, float) and 0 <= value <= 9999 else str(value)).strip()
    if not NUMBER.fullmatch(value):
        raise ValueError(f"{label}: informe um número decimal válido.")
    return gerar.exact(value)


def settings(values, detected_seconds=None):
    bpm = number(values.get("bpm", "120"), "BPM")
    origin = number(values.get("origem", "0"), "Origem")
    raw_bars = str(values.get("compassos", "4"))
    if raw_bars == "auto" and detected_seconds is not None:
        if origin >= detected_seconds:
            raise ValueError("O tempo 1 precisa estar dentro do áudio.")
        from math import ceil
        bars = max(1, ceil((detected_seconds - origin) * bpm / 240))
    elif re.fullmatch(r"\d{1,3}", raw_bars):
        bars = int(raw_bars)
    else:
        raise ValueError("Informe a quantidade de compassos (1 a 256).")
    title = values.get("titulo", "Estudo de bateria")
    if not isinstance(title, str) or not title.strip() or len(title) > 100 or any(ord(c) < 32 for c in title):
        raise ValueError("Informe um título válido, com até 100 caracteres.")
    if not 20 <= bpm <= 400 or not 1 <= bars <= gerar.MAX_BARS or not 0 <= origin <= 900:
        raise ValueError("Use 20–400 BPM, até 256 compassos e origem de 0 a 900 segundos.")
    return {"bpm": float(bpm), "origem": float(origin), "compassos": bars, "titulo": title.strip()}


def pcm_duration(blob):
    try:
        with wave.open(io.BytesIO(blob), "rb") as w:
            channels, hz, width, frames = w.getnchannels(), w.getframerate(), w.getsampwidth(), w.getnframes()
            if channels not in {1, 2} or not 8000 <= hz <= 96000 or width not in {1, 2, 3, 4}:
                raise ValueError("Use WAV PCM mono/estéreo entre 8 e 96 kHz.")
            frame_bytes = width * channels
            if frames < 1 or frames * frame_bytes > len(blob):
                raise ValueError("O WAV está vazio ou incompleto.")
            duration = frames / hz
            if duration > MAX_SECONDS:
                raise ValueError("Esta prévia analisa WAV de até 3 minutos.")
            return duration
    except (wave.Error, EOFError, ZeroDivisionError):
        raise ValueError("Não consegui abrir esse WAV. Use WAV PCM mono ou estéreo.") from None


def csv_rows(blob, cfg):
    if len(blob) > MAX_CSV:
        raise ValueError("CSV acima de 1 MiB.")
    sample = blob.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(sample, newline=""))
    fields = set(reader.fieldnames or [])
    if "segundo" not in fields or not {"peca", "peca_original"}.intersection(fields):
        raise ValueError("Use um CSV de eventos com as colunas segundo e peca.")
    # Limite o arquivo antes de convertê-lo; linhas malformadas não somem silenciosamente.
    for idx, row in enumerate(reader, 1):
        if idx > MAX_ROWS:
            raise ValueError("A prévia comporta até 4.096 eventos por sessão.")
        sec = row.get("segundo")
        if isinstance(sec, str) and "e" in sec.lower():
            raise ValueError("Use segundos decimais no CSV, sem notação científica.")
        if None in row or any(len(v or "") > 100 for v in row.values()):
            raise ValueError(f"Linha {idx + 1} do CSV inválida ou longa demais.")
    with tempfile.TemporaryDirectory(prefix="miranda-") as tmp:
        path = Path(tmp) / "eventos.csv"
        path.write_bytes(blob)
        return gerar.read_detections(path, gerar.exact(cfg["bpm"]), gerar.exact(cfg["origem"]), cfg["compassos"])


def audio_rows(blob, values):
    if not available("numpy", "scipy"):
        raise ValueError("O detector WAV precisa de NumPy e SciPy. Instale as dependências de áudio do guia.")
    duration = pcm_duration(blob)
    cfg = settings(values, duration)
    if cfg["origem"] >= duration:
        raise ValueError("O tempo 1 precisa estar dentro do áudio.")
    mode = values.get("modo", "baseline")
    if mode not in {"baseline", "multibanda"}:
        raise ValueError("Modo de detecção inválido.")
    from detector import detect_file
    with tempfile.TemporaryDirectory(prefix="miranda-") as tmp:
        src = Path(tmp) / "bateria.wav"
        src.write_bytes(blob)
        raw = detect_file(src, mode)
    det = "segundo,peca\n" + "".join(f"{sec:.6f},{'chimbal_incerto' if piece == 'chimbal' else piece}\n" for sec, piece in raw)
    rows = csv_rows(det.encode(), cfg)
    for row in rows:
        # Detecção por áudio é uma sugestão. CSV conhecido mantém seu estado original.
        row["acao"] = "revisar"
    return rows, cfg, duration


def inspect_rows(data):
    if not isinstance(data, list) or len(data) > MAX_ROWS:
        raise ValueError("Sessão inválida: use até 4.096 eventos.")
    rows = []
    for index, item in enumerate(data, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Evento {index} inválido.")
        row = {}
        for key in gerar.REVIEW:
            value = item.get(key, "")
            if isinstance(value, bool) or not isinstance(value, (str, int, float)) or len(str(value)) > 200:
                raise ValueError(f"Evento {index}: campo inválido.")
            value = str(value)
            if value and value[0] in "=+@" and key in {"peca_original", "linha_fonte", "segundo_original"}:
                if key == "segundo_original" and NUMBER.fullmatch(value[1:]):
                    value = value[1:]
                else:
                    value = "'" + value  # não interprete texto de rastreio como fórmula de planilha
            if value.lstrip().startswith(("=", "+", "-", "@")) and not re.fullmatch(
                r"[+-]?\d{1,6}(?:\.\d{1,6})?", value
            ):
                value = "'" + value
            row[key] = value
        decision = row["acao"].strip().lower()
        if decision not in {"manter", "revisar", "remover"}:
            raise ValueError(f"Evento {index}: decisão inválida.")
        row["acao"] = decision
        rows.append(row)
    return rows


def export_zip(payload):
    if not isinstance(payload, dict):
        raise ValueError("Sessão inválida.")
    cfg = settings(payload)
    rows = inspect_rows(payload.get("rows"))
    if not rows:
        raise ValueError("Não há eventos para exportar.")
    due = [r for r in rows if r["acao"] == "revisar" or (r["peca"] == "chimbal_incerto" and r["acao"] == "manter")]
    if due and payload.get("confirmar_parcial") is not True:
        raise ValueError("Autorize explicitamente a exportação sem as batidas pendentes.")
    for r in rows:
        if r["peca"] == "chimbal_incerto" and r["acao"] == "manter":
            r["acao"] = "revisar"
    if not gerar.extract(rows, cfg["compassos"]):
        raise ValueError("Não há batidas confirmadas. Revise ao menos uma antes de exportar.")
    pdf = payload.get("pdf") is True
    if pdf and not available("reportlab", "fontTools"):
        raise ValueError("Para exportar PDF, instale ReportLab e fonttools ou desmarque a opção.")
    with tempfile.TemporaryDirectory(prefix="miranda-") as tmp:
        root = Path(tmp)
        src, out = root / "revisao.csv", root / "exportacao"
        with src.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, gerar.REVIEW)
            writer.writeheader()
            writer.writerows(rows)
        args = ["--revisao", str(src), "--bpm", str(cfg["bpm"]), "--compassos", str(cfg["compassos"]),
                "--origem", str(cfg["origem"]), "--titulo", cfg["titulo"], "--saida", str(out)]
        if pdf:
            args += ["--partitura-pdf", "--pdf"]
        # O servidor é serial por trabalho; a CLI permanece a fonte para todos os formatos.
        with redirect_stdout(io.StringIO()):
            report = gerar.main(args)
        body = io.BytesIO()
        with zipfile.ZipFile(body, "w", zipfile.ZIP_DEFLATED) as bundle:
            for file in sorted(out.iterdir()):
                bundle.write(file, file.name)
        return body.getvalue(), report


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port):
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = "http://" + self.host
        self.token = secrets.token_urlsafe(36)
        self.job = Lock()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(12)

    def log_message(self, *args):
        pass  # Não registre caminhos nem nomes fornecidos pelo usuário.

    def send_data(self, status, body, mime, headers=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def json(self, status, payload):
        self.send_data(status, json.dumps(payload, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.json(403, {"erro": "Use o endereço local mostrado no terminal."})
        path = urlsplit(self.path).path
        if path == "/":
            html = (ROOT / "studio" / "index.html").read_text(encoding="utf-8")
            return self.send_data(200, html.replace("__STUDIO_TOKEN__", self.server.token).encode(), "text/html; charset=utf-8")
        if path in STATIC:
            file, mime = STATIC[path]
            return self.send_data(200, (ROOT / "studio" / file).read_bytes(), mime)
        if path == "/api/info":
            return self.json(200, {"pdf": available("reportlab", "fontTools"), "wav": available("numpy", "scipy"),
                                   "midi": available("mido"), "pecas": PIECES, "max_wav_mib": MAX_WAV // 1024**2})
        return self.json(404, {"erro": "Recurso inexistente."})

    def do_POST(self):
        if (self.headers.get("Host") != self.server.host or self.headers.get("Origin") != self.server.origin
                or not secrets.compare_digest(self.headers.get("X-Studio-Token", ""), self.server.token)):
            return self.json(403, {"erro": "Abra o Studio no endereço local exibido no terminal."})
        url = urlsplit(self.path)
        if url.path not in {"/api/example", "/api/csv", "/api/wav", "/api/midi", "/api/export", "/api/session"}:
            return self.json(404, {"erro": "Recurso inexistente."})
        cap = {"/api/wav":MAX_WAV,"/api/csv":MAX_CSV,"/api/midi":MAX_MIDI}.get(url.path,MAX_JSON)
        try:
            length = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            length = -1
        if not 0 <= length <= cap:
            return self.json(413, {"erro": "Arquivo acima do limite permitido ou sem tamanho declarado."})
        if not self.server.job.acquire(blocking=False):
            return self.json(409, {"erro": "Outra operação está em andamento. Aguarde e tente novamente."})
        try:
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Recebi um arquivo incompleto.")
            values = {k: v[-1] for k, v in parse_qs(url.query, max_num_fields=12).items()}
            if url.path == "/api/example":
                cfg = settings({"titulo": "Quatro compassos de treino"})
                rows = csv_rows((ROOT / "examples" / "quatro-compassos.csv").read_bytes(), cfg)
                return self.json(200, {"rows": rows, "config": cfg, "fonte": "Gabarito sintético"})
            if url.path == "/api/session":
                session = json.loads(body)
                if not isinstance(session, dict) or session.get("formato") != "miranda-studio-1":
                    raise ValueError("Escolha uma sessão JSON salva pelo Studio.")
                if not isinstance(session.get("config"), dict):
                    raise ValueError("Faltam as configurações da sessão.")
                cfg = settings(session["config"])
                rows = inspect_rows(session.get("rows"))
                return self.json(200, {"rows": rows, "config": cfg, "fonte": "Sessão recuperada"})
            if url.path == "/api/csv":
                cfg = settings(values)
                return self.json(200, {"rows": csv_rows(body, cfg), "config": cfg, "fonte": "CSV de eventos"})
            if url.path == "/api/midi":
                if not available("mido"):
                    raise ValueError("Para importar MIDI, instale as dependências opcionais do guia.")
                from midi_import import import_midi
                rows, cfg, ignored = import_midi(body)
                return self.json(200, {"rows": rows, "config": cfg, "fonte": "MIDI GM importado",
                                       "ignoradas": ignored})
            if url.path == "/api/wav":
                rows, cfg, duration = audio_rows(body, values)
                return self.json(200, {"rows": rows, "config": cfg, "fonte": "WAV experimental", "duracao": duration})
            blob, report = export_zip(json.loads(body))
            return self.send_data(200, blob, "application/zip", {
                "Content-Disposition": 'attachment; filename="miranda-exportacao.zip"',
                "X-Eventos-Exportados": report["ataques_exportados"],
            })
        except SystemExit:
            return self.json(422, {"erro": "O motor recusou a revisão. Confira as batidas, posições e dependências."})
        except (ValueError, OSError, ImportError, csv.Error) as exc:
            return self.json(422, {"erro": str(exc)})
        finally:
            self.server.job.release()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--port", type=int, default=0, help="porta local; 0 escolhe uma porta livre")
    cli.add_argument("--open", action="store_true", help="abre no navegador padrão")
    args = cli.parse_args()
    with Server(args.port) as server:
        print("Miranda Drum Transcriber Studio:", server.origin, flush=True)
        print("O app só atende este computador. Pressione Ctrl+C para encerrar.", flush=True)
        if args.open:
            Timer(0.2, webbrowser.open, (server.origin,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
