"""Teste opcional da interface: pip install playwright; use Chromium do sistema."""
from pathlib import Path
import os
import sys
import tempfile
from threading import Thread
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import expect, sync_playwright
from studio import Server, available
from test_studio import pcm_silence

with Server(0) as server, tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXE","/usr/bin/chromium"),args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":1366,"height":950})
        errors=[]
        page.set_default_timeout(8000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        if os.environ.get("STUDIO_AXE"):
            page.add_init_script(path=os.environ["STUDIO_AXE"])
        page.goto(server.origin)
        page.get_by_role("button",name="Abrir exemplo").focus()
        page.keyboard.press("Enter")
        expect(page.locator("#count-keep")).to_have_text("33")
        expect(page.locator("#bar-number")).to_have_text("1 / 4")
        expect(page.locator("#session-title")).to_be_focused()
        if os.environ.get("STUDIO_AXE"):
            findings=page.evaluate("""async()=>{const r=await axe.run({runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});return r.violations.map(v=>[v.id,v.nodes.map(n=>n.target)]);}""")
            assert not findings, findings
            print("Axe WCAG A/AA (regras automatizadas; não substitui revisão manual): sem violações na tela do exemplo.")
        if os.environ.get("STUDIO_SCREENSHOT"):
            page.screenshot(path=os.environ["STUDIO_SCREENSHOT"],full_page=True)
        page.get_by_role("button",name="Próximo compasso").click()
        expect(page.locator("#bar-number")).to_have_text("2 / 4")
        page.get_by_role("button",name="Adicionar batida").click()
        expect(page.locator("#count-review")).to_have_text("1")
        expect(page.get_by_label("Peça da batida 34")).to_be_focused()
        page.get_by_role("button",name="Baixar ZIP").click()
        expect(page.get_by_role("alert")).to_contain_text("Há batidas pendentes")
        page.get_by_role("checkbox",name="Entendo que as pendências não serão exportadas como notas").check()
        if available("reportlab","fontTools"):
            page.get_by_role("checkbox",name="Incluir pauta e tablatura em PDF").check()
        with page.expect_download() as d:
            page.get_by_role("button",name="Baixar ZIP").click()
        with zipfile.ZipFile(d.value.path()) as z:
            assert "batidas.mid" in z.namelist()
            midi_file=Path(tmp)/"retorno.mid"; midi_file.write_bytes(z.read("batidas.mid"))
            if available("reportlab","fontTools"):
                assert "partitura.pdf" in z.namelist()
        page.get_by_role("button",name="Desfazer edição").click()
        expect(page.locator("#count-review")).to_have_text("0")
        with page.expect_download() as d:
            page.get_by_role("button",name="Salvar sessão JSON").click()
        session=Path(tmp)/"sessao.json";d.value.save_as(session)
        page.get_by_label("Tipo de entrada").select_option("session")
        page.locator("#file").set_input_files(session)
        page.get_by_role("button",name="Processar entrada").click()
        expect(page.locator("#source")).to_contain_text("Sessão recuperada")
        expect(page.locator("#count-keep")).to_have_text("33")
        if available("mido"):
            page.get_by_label("Tipo de entrada").select_option("midi")
            page.locator("#file").set_input_files(midi_file)
            page.get_by_role("button",name="Processar entrada").click()
            expect(page.locator("#source")).to_contain_text("MIDI GM importado")
            expect(page.locator("#count-keep")).to_have_text("33")
            expect(page.locator("#bar-number")).to_have_text("1 / 4")
        silent=Path(tmp)/"bateria-teste.wav";silent.write_bytes(pcm_silence(5))
        page.get_by_text("Vincular áudio para escuta (opcional)").click()
        page.get_by_label("WAV original desta sessão").set_input_files(silent)
        page.locator("#conteudo").focus()
        page.keyboard.press("Space")
        page.wait_for_function("!document.querySelector('audio').paused")
        page.wait_for_function("document.querySelectorAll('.active-step').length > 0")
        page.keyboard.press("Space")
        page.wait_for_function("document.querySelector('audio').paused")
        if available("numpy","scipy"):
            page.get_by_label("Tipo de entrada").select_option("wav")
            page.locator("#file").set_input_files(silent)
            page.get_by_role("button",name="Processar entrada").click()
            expect(page.locator("#bar-number")).to_have_text("1 / 3")
            expect(page.locator("#count-keep")).to_have_text("0")
            expect(page.locator("#export")).to_be_disabled()
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "A página inteira rolou horizontalmente"
        assert not errors,errors
        if os.environ.get("STUDIO_MOBILE"):
            page.screenshot(path=os.environ["STUDIO_MOBILE"],full_page=True)
        print("Fluxo Chromium: teclado + gabarito + revisão + ZIP + sessão + áudio + largura 390 px.")
    finally:
        server.shutdown()
        thread.join()
