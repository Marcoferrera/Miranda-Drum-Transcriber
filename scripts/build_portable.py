"""Empacota a candidata Windows x64 sem instalador e testa o executável extraído."""
import hashlib
from importlib import metadata
import io
import json
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from time import monotonic, sleep
from urllib.request import Request, urlopen
import wave
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "Miranda-Studio"
DATA = ("studio/index.html","studio/studio.js","studio/studio.css",
        "examples/quatro-compassos.csv","fontes/NotoMusic-Regular.ttf")
DOCS = ("LICENSE","ABRIR-PRIMEIRO.md","fontes/LICENCA-NOTO.txt","licencas/bitstream-vera-license.txt",
        "docs/DECISAO-PLATAFORMA.md","docs/ROTEIRO-STUDIO.md")
HELP = """Miranda Drum Transcriber Studio | Candidato Windows x64
Extraia todo o ZIP. Execute Abrir-Miranda.cmd ou Miranda-Studio.exe --open.
O navegador abre o Studio local. Mantenha o terminal aberto; Ctrl+C encerra.
Python não é necessário para usar este pacote já compilado.
O executável não é assinado. Mantenha as proteções do Windows ativas.
Os testes de compilação usam dados sintéticos; não provam a precisão acústica.
"""


def check_cli(args, cwd):
    with tempfile.TemporaryDirectory() as td:
        log = Path(td) / "startup.log"
        with log.open("wb") as out:
            p = subprocess.Popen(args, cwd=cwd, stdout=out, stderr=subprocess.STDOUT)
            try:
                deadline = monotonic() + 45
                while monotonic() < deadline:
                    startup = log.read_text(encoding="utf-8", errors="replace")
                    found = re.search(r"http://127\.0\.0\.1:[0-9]+", startup)
                    if found:
                        break
                    if p.poll() is not None:
                        raise RuntimeError(startup)
                    sleep(.1)
                else:
                    raise RuntimeError("O executável não informou um endereço local.")

                origin = found.group()

                def get(path):
                    with urlopen(origin + path, timeout=15) as res:
                        return res.read()

                html = get("/")
                assert b"/studio.js" in html and get("/studio.js") and get("/studio.css")
                caps = json.loads(get("/api/info"))
                assert all(caps[k] for k in ("wav","midi","pdf")), caps
                token = re.search(rb'<meta name="studio-token" content="([^"]+)">', html)
                assert token and token[1] != b"__STUDIO_TOKEN__"

                def post(path, blob, content_type="application/octet-stream"):
                    req = Request(origin + path, blob, {
                        "Origin": origin, "X-Studio-Token": token[1].decode(),
                        "Content-Type": content_type,
                    })
                    from urllib.error import HTTPError
                    try:
                        with urlopen(req, timeout=40) as res:
                            return res.read()
                    except HTTPError as exc:
                        detail = exc.read(2048).decode("utf-8", "replace")
                        raise RuntimeError(f"{path}: HTTP {exc.code} {ascii(detail)}") from exc

                wav = io.BytesIO()
                with wave.open(wav, 'wb') as stream:
                    stream.setparams((1,2,44100,0,'NONE','not compressed'))
                    stream.writeframes(bytes(2*44100*2))
                data = json.loads(post("/api/wav?bpm=120&compassos=1", wav.getvalue()))
                assert data["duracao"] == 2 and not data["rows"], data
                sample = json.loads(post("/api/example", b""))
                assert len(sample["rows"]) == 33, sample
                body = json.dumps({**sample["config"],"rows":sample["rows"],"pdf":True}).encode()
                blob = post("/api/export", body, "application/json")
                with zipfile.ZipFile(io.BytesIO(blob)) as z:
                    midi = z.read("batidas.mid")
                    assert midi.startswith(b"MThd")
                    assert b"<score-partwise" in z.read("partitura.musicxml")
                    assert z.read("partitura.pdf").startswith(b"%PDF-")
                    assert z.read("tablatura.pdf").startswith(b"%PDF-")
                reopened = json.loads(post("/api/midi", midi))
                assert len(reopened["rows"]) == 33 and reopened["config"]["bpm"] == 120
                print("Executável extraído OK: WAV silencioso, 33 eventos, MIDI reimportado, MusicXML e dois PDFs.")
            finally:
                if p.poll() is None:
                    p.terminate()
                    try:
                        p.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        p.kill()
                        p.wait()


def licenses(stage):
    for rel in DOCS:
        dst = stage / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel,dst)
    notices = stage / "avisos-dependencias"
    notices.mkdir()
    for dist in sorted(metadata.distributions(), key=lambda d: d.metadata["Name"].casefold()):
        name = re.sub(r"[^A-Za-z0-9_.-]","_",dist.metadata["Name"])
        selected = sorted(f for f in (dist.files or ()) if "licenses" in f.parts or
                          f.name.lower().startswith(("license","copying","notice")))
        for idx, rel in enumerate(selected,1):
            src = dist.locate_file(rel)
            if src.is_file():
                dest = notices / name
                dest.mkdir(exist_ok=True)
                shutil.copy2(src,dest / f"{idx:03d}-{rel.name}")


def archive_folder(stage,dest):
    with zipfile.ZipFile(dest,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in sorted(stage.rglob("*")):
            if not path.is_file():
                continue
            info = zipfile.ZipInfo(f"{NAME}/{path.relative_to(stage).as_posix()}",(1980,1,1,0,0,0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            with path.open("rb") as src, z.open(info,"w",force_zip64=True) as dst:
                shutil.copyfileobj(src,dst)


def freeze(work):
    work = Path(work)
    cmd = [sys.executable,"-m","PyInstaller","--onedir","--noconfirm","--clean","--noupx",
           "--name",NAME,"--workpath",str(work/"build"),"--specpath",str(work),
           "--distpath",str(work/"dist"),"--paths",str(ROOT),"--collect-data","reportlab",
           "--collect-all","scipy"]
    for rel in DATA:
        cmd += ["--add-data", f"{ROOT/rel}:{Path(rel).parent.as_posix()}"]
    for module in ("mido","midi_import"):
        cmd += ["--hidden-import",module]
    subprocess.run(cmd+[str(ROOT/"studio.py")],cwd=ROOT,check=True)
    return work/"dist"/NAME


def main():
    if sys.platform != "win32" or struct.calcsize("P") != 8 or platform.machine().lower() not in {"amd64","x86_64"}:
        raise SystemExit("Empacotamento Windows: exige Windows x64 e Python x64.")
    with tempfile.TemporaryDirectory(prefix="miranda-portable-") as tmp:
        work=Path(tmp)
        stage=freeze(work)
        licenses(stage)
        (stage/"LEIA-ME.txt").write_text(HELP,encoding="utf-8")
        (stage/"Abrir-Miranda.cmd").write_text('@echo off\n"%~dp0Miranda-Studio.exe" --open\nif errorlevel 1 pause\n',encoding="ascii")
        local_archive=work/"candidate.zip"
        archive_folder(stage,local_archive)
        extracted=work/"teste da candidata"
        with zipfile.ZipFile(local_archive) as z:
            assert z.testzip() is None
            z.extractall(extracted)
        check_cli([str(extracted/NAME/(NAME+".exe"))],work)
        out=ROOT/"artifacts"
        out.mkdir(exist_ok=True)
        artifact=out/"Miranda-Studio-Windows-x64.zip"
        with local_archive.open("rb") as f:
            digest=hashlib.file_digest(f,"sha256").hexdigest()
        shutil.copy2(local_archive,artifact)
        with artifact.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest() != digest:
                raise RuntimeError("SHA-256 divergente na copia do ZIP")
        print(f"SHA256 verificado: {digest}  {artifact.name}")
        (out/"SHA256SUMS.txt").write_text(f"{digest}  {artifact.name}\n",encoding="ascii")


if __name__=="__main__":
    main()
