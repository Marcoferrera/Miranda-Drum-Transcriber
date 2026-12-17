"""Importa eventos GM sem interpretar música ou reescrever o arquivo MIDI."""
from collections import defaultdict
from fractions import Fraction
import io
from math import ceil

import gerar

GM = {int(meta[0]): piece for piece, meta in gerar.KIT.items() if piece != "chimbal_incerto"}
GM.update({35: "bumbo", 40: "caixa", 57: "crash"})
MAX_BYTES = 2 * 1024**2
MAX_MESSAGES = 40_000
MAX_HITS = 4096


def import_midi(blob):
    """Retorna configuração 4/4, eventos de revisão e contagem de outras notas."""
    import mido

    if len(blob) > MAX_BYTES or not blob.startswith(b"MThd"):
        raise ValueError("Escolha um arquivo MIDI padrão válido com até 2 MiB.")
    try:
        source = mido.MidiFile(file=io.BytesIO(blob))
    except (ValueError, OSError, EOFError, IndexError, KeyError):
        raise ValueError("Não consegui ler a estrutura do arquivo MIDI.") from None
    if source.type not in (0, 1) or not 1 <= source.ticks_per_beat <= 32767:
        raise ValueError("Use MIDI tipo 0 ou 1 com divisão de tempo PPQ.")
    if len(source.tracks) > 256 or sum(len(t) for t in source.tracks) > MAX_MESSAGES:
        raise ValueError("O MIDI tem trilhas ou mensagens demais para esta prévia.")
    ppq = source.ticks_per_beat
    tempo = 500_000  # padrão SMF de 120 BPM
    initial_tempos = set()
    temporal = []
    notes = []
    ignored = 0
    tick = 0
    for msg in mido.merge_tracks(source.tracks):
        tick += msg.time
        if tick > gerar.MAX_BARS * 4 * ppq:
            raise ValueError("Esta prévia aceita MIDI de até 256 compassos.")
        if msg.type == "set_tempo":
            if tick == 0:
                initial_tempos.add(msg.tempo)
            else:
                temporal.append(msg.tempo)
        elif msg.type == "time_signature" and (msg.numerator, msg.denominator) != (4, 4):
            raise ValueError("Este MIDI usa compasso diferente de 4/4. A prévia ainda não importa esse mapa.")
        elif msg.type == "note_on" and msg.velocity:
            if msg.channel != 9:
                ignored += 1
                continue
            notes.append((tick, msg.note, msg.velocity))
            if len(notes) > MAX_HITS:
                raise ValueError("Este MIDI excede 4.096 batidas no canal 10.")
    if len(initial_tempos) > 1:
        raise ValueError("O MIDI declara mais de um andamento no início.")
    if initial_tempos:
        tempo = initial_tempos.pop()
    if any(v != tempo for v in temporal):
        raise ValueError("O MIDI muda de andamento. Esta prévia aceita somente BPM constante.")
    try:
        bpm = Fraction(60_000_000, tempo)
    except ZeroDivisionError:
        raise ValueError("O andamento do arquivo MIDI é inválido.") from None
    if not 20 <= bpm <= 400:
        raise ValueError("Use um andamento MIDI de 20 a 400 BPM.")
    if not notes:
        raise ValueError("Não encontrei batidas no canal GM 10. Exporte a pista como bateria GM no canal 10.")
    bars = max(1, ceil(Fraction(max(tick, notes[-1][0] + 1), ppq * 4)))
    if bars > gerar.MAX_BARS:
        raise ValueError("Esta prévia aceita MIDI de até 256 compassos.")
    by_slot = defaultdict(list)
    rows = []
    for idx, (note_tick, note, velocity) in enumerate(notes, 1):
        rel = Fraction(note_tick * 4, ppq)
        step = (rel + Fraction(1, 2)).__floor__()
        sec = Fraction(note_tick * tempo, ppq * 1_000_000)
        delta_ms = (rel - step) * tempo / 4000
        piece = GM.get(note, "")
        warnings = []
        if not piece:
            warnings.append("nota_midi_nao_mapeada")
        if abs(delta_ms) > 25:
            warnings.append("desvio_maior_25ms")
        if step >= bars * 16:
            warnings.append("fora_dos_compassos")
        row = dict.fromkeys(gerar.REVIEW, "")
        row.update(linha_fonte=idx, segundo_original=f"{float(sec):.6f}",
                   peca_original=f"MIDI GM {note}", peca=piece,
                   velocidade=velocity, acao="revisar" if warnings else "manter",
                   aviso="|".join(warnings), desvio_ms=f"{float(delta_ms):+.3f}")
        if step < bars * 16:
            row.update(compasso=step // 16 + 1, semicolcheia=step % 16 + 1)
            if piece:
                by_slot[(step, piece)].append(row)
        rows.append(row)
    for group in by_slot.values():
        if len(group) > 1:
            for row in group:
                row["aviso"] = "|".join(filter(None, (row["aviso"], "colisao")))
                row["acao"] = "revisar"
    return rows, {"bpm": round(float(bpm), 6), "origem": 0, "compassos": bars,
                  "titulo": "MIDI de bateria"}, ignored
