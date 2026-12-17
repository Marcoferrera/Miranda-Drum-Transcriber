"""Gerador revisável para bateria. Python 3.10+, CSV, 4/4 e semicolcheias."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from partitura import xml_bytes as musicxml, pdf as score_pdf

# Nome em português, número MIDI GM (0–127), posição na pauta e símbolo da tab.
KIT = {
    "bumbo": (36, "F", "4", "BD", "o"),
    "caixa": (38, "C", "5", "SD", "o"),
    "chimbal": (42, "G", "5", "HH", "x"),
    "aberto": (46, "G", "5", "HA", "o"),
    "pedal": (44, "D", "4", "HP", "x"),
    "chimbal_incerto": (42, "G", "5", "H?", "?"),
    "ride": (51, "F", "5", "RD", "x"),
    "sino": (53, "F", "5", "RB", "d"),
    "crash": (49, "A", "5", "CR", "x"),
}
ALIASES = {"kick": "bumbo", "snare": "caixa", "hi_hat_closed": "chimbal"}
REVIEW = ["linha_fonte", "segundo_original", "peca_original", "compasso", "semicolcheia",
          "peca", "velocidade", "acao", "aviso", "desvio_ms"]
PPQ = 480
MAX_BARS = 256


@dataclass(frozen=True)
class Hit:
    step: int
    piece: str
    velocity: int


def exact(raw):
    try:
        number = Decimal(str(raw).strip())
        if not number.is_finite():
            raise ValueError
        return Fraction(number)
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"Número inválido: {raw!r}") from None


def read_detections(path, bpm, origin, bars, allow_negative=False):
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = set(reader.fieldnames or [])
        if "segundo" not in fields or not ({"peca", "peca_original"} & fields):
            raise ValueError("O CSV exige segundo e peca (ou peca_original).")
        for line, raw in enumerate(reader, 2):
            piece = (raw.get("peca") or raw.get("peca_original") or "").strip().lower()
            mapped = ALIASES.get(piece, piece)
            velocity = raw.get("velocidade")
            row = dict.fromkeys(REVIEW, "")
            row.update(linha_fonte=line, segundo_original=raw.get("segundo"), peca_original=piece,
                       peca=mapped if mapped in KIT else "", velocidade=velocity if velocity not in (None, "") else 90,
                       acao="manter")
            warnings = []
            step = None
            try:
                sec = exact(raw.get("segundo"))
                if sec < 0 and not allow_negative:
                    raise ValueError
                relative = (sec - origin) * bpm / 15
                step = (relative + Fraction(1, 2)).__floor__()  # empate na posição seguinte
                deviation = 1000 * (sec - (origin + Fraction(15 * step, 1) / bpm))
                row["desvio_ms"] = f"{float(deviation):+.3f}"
                if abs(deviation) > 25:
                    warnings.append("desvio_maior_25ms")
                if not 0 <= relative < bars * 16 or not 0 <= step < bars * 16:
                    warnings.append("fora_dos_compassos")
                else:
                    row.update(compasso=step // 16 + 1, semicolcheia=step % 16 + 1)
            except (ValueError, OverflowError):
                warnings.append("tempo_invalido")
            if mapped == "chimbal_incerto":
                warnings.append("chimbal_sem_articulacao_confirmada")
            elif mapped not in KIT:
                warnings.append("peca_nao_suportada")
            try:
                if not 1 <= int(row["velocidade"]) <= 127:
                    raise ValueError
            except (ValueError, TypeError):
                warnings.append("velocidade_invalida")
            if any(w != "desvio_maior_25ms" for w in warnings):
                row["acao"] = "revisar"
            row["aviso"] = "|".join(warnings)
            rows.append(row)
    # Não escolhe silenciosamente entre duas detecções do mesmo instrumento na mesma célula.
    groups = defaultdict(list)
    for row in rows:
        if row["acao"] == "manter":
            groups[(row["compasso"], row["semicolcheia"], row["peca"])].append(row)
    for group in groups.values():
        if len(group) > 1:
            for row in group:
                row["aviso"] = "|".join(filter(None, [row["aviso"], "colisao"]))
                row["acao"] = "revisar"
    return rows


def read_review(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not set(REVIEW).issubset(reader.fieldnames or []):
            raise ValueError("Use o cabeçalho do arquivo revisao.csv gerado pelo programa.")
        rows = [{field: row[field] or "" for field in REVIEW} for row in reader]
    for row in rows:
        if row["peca"].strip().lower() == "chimbal_incerto" and row["acao"].strip().lower() == "manter":
            row["acao"] = "revisar"
            warning = "chimbal_sem_articulacao_confirmada"
            warnings = list(filter(None, row["aviso"].split("|")))
            if warning not in warnings:
                row["aviso"] = "|".join([*warnings, warning])
    return rows


def extract(rows, bars):
    out = {}
    for line, row in enumerate(rows, 2):
        action = row["acao"].strip().lower()
        if action in {"revisar", "remover"}:
            continue
        if action != "manter":
            raise ValueError(f"Linha {line}: ação deve ser manter, revisar ou remover.")
        try:
            b, s, v = (int(row[key]) for key in ("compasso", "semicolcheia", "velocidade"))
            p = row["peca"].strip().lower()
            if not (1 <= b <= bars and 1 <= s <= 16 and 1 <= v <= 127 and p in KIT):
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError(f"Linha {line}: compasso, posição, peça ou velocidade inválidos.") from None
        step = (b - 1) * 16 + s - 1
        if (step, p) in out:
            raise ValueError(f"Linha {line}: mesma peça no compasso {b}, posição {s}; corrija ou remova uma linha.")
        out[(step, p)] = Hit(step, p, v)
    return sorted(out.values(), key=lambda e: (e.step, KIT[e.piece][0]))


def vlen(n):
    buf = [n & 127]
    while n > 127:
        n >>= 7
        buf.insert(0, (n & 127) | 128)
    return bytes(buf)


def midi_bytes(hits, bpm, bars):
    microseconds = round(Fraction(60000000) / bpm)
    events = [(0, 0, b"\xff\x51\x03" + microseconds.to_bytes(3,"big")),
              (0, 1, b"\xff\x58\x04\x04\x02\x18\x08")]
    for h in hits:
        t, n = h.step * (PPQ // 4), KIT[h.piece][0]
        events.extend([(t, 3, bytes([0x99, n, h.velocity])), (t + 48, 2, bytes([0x89, n, 0]))])
    last = 0
    track = bytearray()
    for t, _, message in sorted(events):
        track.extend(vlen(t - last) + message)
        last = t
    track.extend(vlen(bars * PPQ * 4 - last) + b"\xff\x2f\x00")
    return b"MThd" + struct.pack(">IHHH", 6, 0, 1, PPQ) + b"MTrk" + struct.pack(">I", len(track)) + track


def grids(hits, bars):
    marked = {(h.step, h.piece) for h in hits}
    return [{p: [KIT[p][4] if (16*b+s, p) in marked else "-" for s in range(16)]
             for p in reversed(KIT)} for b in range(bars)]


def tabs(grid, title, bpm):
    lines = [title, f"{float(bpm):g} BPM · 4/4 · 16 subdivisões por compasso",
             "HH fechado | HA aberto | HP pedal | H? a revisar | RD ride | RB sino | CR crash | SD caixa | BD bumbo | - sem ataque", ""]
    for i, voices in enumerate(grid, 1):
        lines += [f"Compasso {i:03}", "      1e+a 2e+a 3e+a 4e+a"]
        for piece, marks in voices.items():
            lines.append(f"{KIT[piece][3]}    " + " ".join("".join(marks[j:j+4]) for j in range(0, 16, 4)))
        lines.append("")
    return "\n".join(lines)


def tab_pdf(path, grid, title, bpm):
    import reportlab
    from reportlab.lib import colors
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen.canvas import Canvas
    fonts = Path(reportlab.__file__).parent / 'fonts'
    pdfmetrics.registerFont(TTFont('TabRegular', str(fonts / 'Vera.ttf')))
    pdfmetrics.registerFont(TTFont('TabBold', str(fonts / 'VeraBd.ttf')))
    c = Canvas(str(path), pagesize=A4)
    w, h = A4
    pages = (len(grid) + 7) // 8
    c.setTitle(title + " | Tablatura de bateria")
    for page in range(pages):
        c.setFillColor(colors.HexColor("#102d29"))
        c.rect(0, h - 143, w, 143, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#bbef9e"))
        c.setFont("TabBold", 9)
        c.drawString(40, h - 36, "BATERIA / GUIA DE LEITURA")
        c.setFillColor(colors.white)
        size = 23
        while size > 10 and c.stringWidth(title, "TabBold", size) > w - 80:
            size -= 1
        c.setFont("TabBold", size)
        c.drawString(40, h - 72, title)
        c.setFont("TabRegular", 12)
        c.drawString(40, h - 103, f"{float(bpm):g} BPM    /    Compasso 4/4    /    Grade de semicolcheias")
        c.setFont("TabRegular", 10)
        c.drawString(40, h - 123, "HH: chimbal fechado     SD: caixa     BD: bumbo")
        for k, cell in enumerate(grid[page*8:(page+1)*8]):
            x, y = 40 + (k % 2) * 263, h - 183 - (k // 2) * 144
            c.setFillColor(colors.HexColor("#edf4ef"))
            c.roundRect(x, y - 112, 251, 136, 8, stroke=0, fill=1)
            c.setFillColor(colors.HexColor("#153d33"))
            c.setFont("TabBold", 11)
            c.drawString(x + 10, y + 7, f"COMPASSO {page*8 + k + 1:02}")
            c.setStrokeColor(colors.HexColor("#aec8b7"))
            for beat in range(5):
                px = x + 43 + beat * 48
                c.line(px, y - 106, px, y - 5)
            c.setFont("TabBold", 9)
            c.setFillColor(colors.HexColor("#35564b"))
            for s, label in enumerate("1e+a2e+a3e+a4e+a"):
                c.drawCentredString(x + 49 + s * 12, y - 15, label)
            for line, (piece, marks) in enumerate(cell.items()):
                yy = y - 28 - line * 9
                c.setFont("TabBold", 8)
                c.setFillColor(colors.HexColor("#35564b"))
                c.drawString(x + 10, yy, KIT[piece][3])
                for s, mark in enumerate(marks):
                    c.setFillColor(colors.HexColor("#143c31" if mark != "-" else "#648578"))
                    c.drawCentredString(x + 49 + s*12, yy, mark)
        c.setFillColor(colors.HexColor("#35564b"))
        c.setFont("TabRegular", 10)
        c.drawString(40, 46, "x / o = ataque    - = sem ataque     |     Saída para revisão, não transcrição validada.")
        c.drawRightString(w - 40, 26, f"{page + 1} / {pages}")
        c.showPage()
    c.save()


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    inp = cli.add_mutually_exclusive_group(required=True)
    inp.add_argument("--eventos", type=Path, help="CSV de detecções em segundos")
    inp.add_argument("--revisao", type=Path, help="revisao.csv editado")
    inp.add_argument("--wav", type=Path, help="WAV de bateria isolada (detecção experimental)")
    cli.add_argument("--modo-detector", choices=("baseline","multibanda"), default="baseline")
    cli.add_argument("--bpm", required=True)
    cli.add_argument("--compassos", type=int, required=True)
    cli.add_argument("--origem", default="0", help="segundo do início do primeiro compasso")
    cli.add_argument("--titulo", default="Estudo de bateria")
    cli.add_argument("--saida", required=True, type=Path)
    cli.add_argument("--pdf", action="store_true", help="gera PDF da tablatura (requer reportlab)")
    cli.add_argument("--partitura-pdf", action="store_true", help="pauta convencional PDF (requer reportlab e fonttools)")
    a = cli.parse_args(argv)
    try:
        bpm, origin = exact(a.bpm), exact(a.origem)
        if not 20 <= bpm <= 400 or not 1 <= a.compassos <= MAX_BARS or origin < 0:
            raise ValueError("Informe 20–400 BPM, 1–256 compassos e origem não negativa.")
        if not a.titulo.strip() or len(a.titulo) > 100 or any(ord(c) < 32 for c in a.titulo):
            raise ValueError("Informe um título válido de até 100 caracteres.")
        if a.pdf or a.partitura_pdf:
            import reportlab  # verifica antes de criar saída
        if a.partitura_pdf:
            import fontTools
        if a.saida.exists():
            raise ValueError("A saída já existe; use uma pasta nova para não sobrescrever.")
        detector_csv = None
        if a.wav:
            from detector import detect_file
            raw = detect_file(a.wav, a.modo_detector)
            detector_csv = "segundo,peca\n" + "".join(f"{sec:.6f},{p}\n" for sec,p in raw)
            with TemporaryDirectory() as tmp:
                source = Path(tmp) / "deteccoes.csv"
                source.write_text(detector_csv, encoding="utf-8")
                rows = read_detections(source, bpm, origin, a.compassos)
        else:
            rows = read_detections(a.eventos, bpm, origin, a.compassos) if a.eventos else read_review(a.revisao)
        hits = extract(rows, a.compassos)
        xml = musicxml(hits, bpm, a.compassos, a.titulo)
        midi = midi_bytes(hits, bpm, a.compassos)
        grid = grids(hits, a.compassos)
        a.saida.mkdir(parents=True, exist_ok=False)
        if detector_csv is not None:
            (a.saida / "deteccoes.csv").write_text(detector_csv, encoding="utf-8")
        (a.saida / "partitura.musicxml").write_bytes(xml)
        (a.saida / "batidas.mid").write_bytes(midi)
        (a.saida / "tablatura.txt").write_text(tabs(grid, a.titulo, bpm), encoding="utf-8")
        with (a.saida / "revisao.csv").open("w", encoding="utf-8-sig", newline="") as f:
            wr = csv.DictWriter(f, REVIEW)
            wr.writeheader()
            wr.writerows(rows)
        if a.pdf:
            tab_pdf(a.saida / "tablatura.pdf", grid, a.titulo, bpm)
        if a.partitura_pdf:
            score_pdf(a.saida / "partitura.pdf", hits, bpm, a.compassos, a.titulo)
        report = {
            "compasso": "4/4", "bpm": str(float(bpm)), "origem_segundo": str(float(origin)),
            "compassos": a.compassos, "linhas": len(rows), "ataques_exportados": len(hits),
            "por_peca": dict(Counter(h.piece for h in hits)),
            "pendencias_nao_exportadas": sum(r["acao"].strip().lower() == "revisar" for r in rows),
            "removidas": sum(r["acao"].strip().lower() == "remover" for r in rows),
            "avisos_incluindo_historico": dict(Counter(w for r in rows for w in r["aviso"].split("|") if w)),
        }
        if a.wav:
            report["detector"] = a.modo_detector
            report["arquivo_wav"] = a.wav.name
        (a.saida / "relatorio.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (ValueError, OSError, ImportError) as ex:
        cli.exit(2, f"Erro: {ex}\n")
    print(json.dumps(report, ensure_ascii=False))
    return report


if __name__ == "__main__":
    main()
