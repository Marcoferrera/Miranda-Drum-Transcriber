"""Dois detectores provisórios de bateria WAV mono/estéreo, sem treinamento.
O modo multibanda é experimental e não substitui o original automaticamente.
"""
from __future__ import annotations
import argparse
import csv
from math import gcd
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.ndimage import maximum_filter1d, median_filter
from scipy.signal import find_peaks, resample_poly

RATE = 22050


def load_wav(path, start=0, duration=None, max_seconds=180):
    if Path(path).stat().st_size > 96 * 1024 * 1024:
        raise ValueError("Arquivo excede 96 MiB. Exporte um trecho WAV no seu DAW.")
    try:
        sample_rate, raw = wavfile.read(str(path), mmap=True)
    except ValueError:
        # WAV PCM 24 bit não pode ser mapeado diretamente.
        sample_rate, raw = wavfile.read(str(path))
    if raw.ndim not in (1,2) or raw.ndim==2 and not 1<=raw.shape[1]<=2 or not 8000<=sample_rate<=192000:
        raise ValueError("Use WAV mono ou estéreo, 8 a 192 kHz.")
    first = round(start*sample_rate)
    if not 0 <= first < len(raw):
        raise ValueError("O início informado está fora do WAV.")
    last = len(raw) if duration is None else min(len(raw), first+round(duration*sample_rate))
    if last <= first or last-first > sample_rate*max_seconds:
        raise ValueError(f"O WAV precisa ter áudio e respeitar o limite de {max_seconds/60:g} minutos.")
    raw = raw[first:last]
    if raw.dtype.kind == "u":
        x=(raw.astype(np.float64)-128)/128
    elif raw.dtype.kind == "i":
        scale=float(max(abs(np.iinfo(raw.dtype).min),np.iinfo(raw.dtype).max))
        x=raw.astype(np.float64)/scale
    elif raw.dtype.kind == "f":
        x=raw.astype(np.float64)
    else:
        raise ValueError("Formato PCM não reconhecido.")
    if x.ndim==2: x=x.mean(axis=1)
    if not np.isfinite(x).all():
        raise ValueError("O áudio contém amostras inválidas.")
    if sample_rate != RATE:
        g=gcd(sample_rate,RATE)
        x=resample_poly(x,RATE//g,sample_rate//g)
    return x


def baseline(x):
    hop=round(RATE*.005); n=len(x)//hop
    rms=np.sqrt(np.mean(x[:n*hop].reshape(n,hop)**2,axis=1))
    bins=np.fft.rfftfreq(882,1/RATE); window=np.hanning(882)
    events=[];last=-100
    for i in range(1,n-8):
        if i-last<22 or rms[i]<max(.042,rms[i-1]*1.45): continue
        hit=x[i*hop:i*hop+882]
        if len(hit)!=882: continue
        last=i; pow=np.abs(np.fft.rfft(hit*window))**2
        total=pow.sum()
        if not total:continue
        for piece,band,threshold in (
            ("bumbo",bins<145,.13),("caixa",(bins>=150)&(bins<280),.15),("chimbal",bins>5000,.075)):
            if pow[band].sum()/total>threshold:
                events.append((i*hop/RATE,piece))
    return sorted(events)


def multiband(x):
    # Três curvas de novidade independentes permitem ataques simultâneos e
    # substituem a espera global de ~110 ms por separação de 55 ms por peça.
    size,hop=768,110
    if len(x)<size: return []
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(x,(size//2,size//2)),size)[::hop]
    # Reduz pico de RAM: preserva só a energia útil para cada uma das três peças.
    bins=np.fft.rfftfreq(size,1/RATE)
    freqbands=[(35,10000),(35,140),(150,300),(4800,10000)]
    energies=np.empty((len(frames),len(freqbands)))
    window=np.hanning(size)
    for j in range(0,len(frames),256):
        power=np.abs(np.fft.rfft(frames[j:j+256]*window,axis=1))**2
        for i,(lo,hi) in enumerate(freqbands):
            energies[j:j+len(power),i]=power[:,(bins>=lo)&(bins<=hi)].sum(axis=1)
    total=energies[:,0]
    events=[]
    definitions=(("bumbo",35,140,.24),("caixa",150,300,.12),("chimbal",4800,10000,.13))
    for i,(piece,lo,hi,share_min) in enumerate(definitions,1):
        power=energies[:,i]
        if power.max(initial=0) < 1e-8: continue
        floor=max(float(np.percentile(power,92))*.09,1e-7)
        log=np.log1p(power/floor)
        flux=np.maximum(log[2:]-log[:-2],0)
        noise=median_filter(flux,size=43,mode="nearest")
        threshold=np.maximum(.22,noise*2.3+.10)
        peaks,_=find_peaks(flux,height=threshold,prominence=.14,distance=11)
        local_share=maximum_filter1d(power/np.maximum(total,1e-9),size=5)
        for j in peaks+2:
            if power[j]<floor*.45 or local_share[j]<share_min: continue
            # Fluxo espectral precede o pico da pancada; a margem é fixa,
            # não ajustada no trecho de teste acústico.
            events.append((max(0,(j-1)*hop/RATE),piece))
    return sorted(events)


def detect_file(path, mode="baseline", start=0, duration=None):
    return {"baseline":baseline,"multibanda":multiband}[mode](load_wav(path,start,duration))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("wav",type=Path)
    cli.add_argument("--modo",choices=("baseline","multibanda"),default="baseline")
    cli.add_argument("--saida",required=True,type=Path,help="CSV novo; não sobrescreve")
    args=cli.parse_args()
    try:
        result=detect_file(args.wav,args.modo)
        with args.saida.open("x",encoding="utf-8",newline="") as f:
            writer=csv.writer(f)
            writer.writerow(["segundo","peca"])
            writer.writerows((f"{sec:.6f}",piece) for sec,piece in result)
    except (OSError, ValueError) as ex:
        cli.exit(2,f"Erro: {ex}\n")
    print(f"{len(result)} ataques candidatos; confira a classificação por peça.")


if __name__=="__main__": main()
