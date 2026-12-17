# Miranda Drum Transcriber Studio · Prévia de desenvolvimento

Esta pasta contém o código completo da edição pública, incluindo a prévia Studio. O [registro de continuidade](docs/CONTINUAR.md) aponta o último pacote Windows validado e como recriá-lo.
Não é um instalador, um plugin REAPER ou um APK. Nenhum arquivo é enviado à internet pelo aplicativo.

## Teste rápido no Windows

1. Extraia o ZIP inteiro para uma pasta de teste. Você precisa ter **Python 3.10 ou mais novo** já instalado; fontes e exemplos vêm no ZIP.
2. Abra **Abrir-Studio.cmd**. Se preferir o PowerShell nessa pasta, rode `py -3 studio.py --open`. Deixe o terminal aberto.
3. No navegador que abriu em `127.0.0.1`, escolha **Abrir exemplo**. O esperado são quatro compassos e 33 batidas (9 bumbos, 8 caixas, 16 chimbais). O exemplo não tem áudio.
4. Adicione uma batida para revisão, confira que o aplicativo avisa na exportação e depois use **Desfazer edição**. Baixe o ZIP. MusicXML abre num editor de partitura, e `batidas.mid` pode ser importado no REAPER usando instrumento General MIDI de bateria no canal 10.
5. Para continuar depois, baixe **Salvar sessão JSON**. Ao reabrir, você pode vincular o mesmo áudio somente para escuta. O áudio original não está no JSON. Pressione Ctrl+C no terminal para fechar o servidor.

## Ativar análise de WAV, importação MIDI e PDFs (opcional, sem instalar globalmente)

No PowerShell nesta pasta:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-studio.txt
```

Abra novamente **Abrir-Studio.cmd**. A instalação das bibliotecas precisa de internet uma vez;
o uso do aplicativo continua local. Para testar sem instalar nada além do Python,
use o exemplo sintético ou um CSV e deixe o PDF desmarcado.

## Fluxo com WAV de bateria isolada

- Escolha **Bateria isolada · WAV**. Use WAV PCM mono ou estéreo, 8–96 kHz, até 96 MiB e 3 minutos. O modo **Cobrir o WAV inteiro** calcula quantos compassos cabem depois da origem; não detecta BPM nem o início do compasso.
- Informe o BPM, depois **Tempo 1 (s)**. Uma entrada tardia da bateria não altera a divisão dos compassos. O modelo atual é 4/4 com semicolcheias e andamento fixo.
- **Processar entrada** roda o detector local. No modo multibanda, são possíveis mais candidatos e também mais batidas erradas. Não há detecção validada de caixa/bumbo numa faixa mixada. Exporte a bateria isolada da sua DAW quando possível.
- As sugestões de áudio começam em **Revisar**. O chimbal chega **incerto** até você escolher fechado, aberto ou pedal. Confira a batida com a escuta, ajuste peça/compasso/posição/intensidade e marque **Exportar**. Confirme em lote apenas o compasso ouvido; batidas com alerta, colisão e chimbal incerto ficam de fora do lote.
- O áudio original fica intacto. **Espaço** toca/pausa fora dos campos de formulário e dos controles nativos; a grade acompanha o áudio quando a opção está marcada. Você pode pular para outro compasso. A grade é rítmica; a pauta de cinco linhas fica no PDF.
- Baixe o ZIP de saída com `batidas.mid`, `partitura.musicxml`, `tablatura.txt`, `revisao.csv` e `relatorio.json`. Se PDF estiver ativado, inclui `partitura.pdf` (pauta) e `tablatura.pdf`. A exportação parcial exige autorização explícita e preserva pendências no CSV sem convertê-las em notas.

## Fluxo MIDI editado → pauta

Escolha **Bateria GM · MIDI** para abrir um MIDI do Studio ou da DAW. Use o canal GM 10,
4/4, BPM constante e MIDI tipo 0 ou 1 (PPQ). O BPM vem do arquivo; sem um evento de andamento,
o padrão MIDI é 120 BPM. As notas da bateria conhecidas podem ser exportadas; as desconhecidas,
colisões da mesma peça e desvios maiores que 25 ms ficam em revisão. Notas de outros canais
não viram bateria. Se faltar um desses requisitos, o Studio informa o motivo em vez de adivinhar.

## Validação e limites

- `python -m unittest discover -s tests -v` executa a bancada e o servidor local com dados fictícios, incluindo áudio sintético e silêncio se NumPy/SciPy estiverem disponíveis.
- `python tests/browser_studio.py` é um teste opcional: exige Playwright e um Chromium compatível (defina `CHROMIUM_EXE` para usar um executável já disponível).
- Resultados de escrita são separados de acurácia acústica. Não há teste físico no Acer, REAPER sincronizado com a DAW, microfone, aparelho Android ou leitor de tela nesta prévia. Não substitua o seu projeto real pelo exemplo.
- Leia `docs/DECISAO-PLATAFORMA.md` antes de escolher REAPER/Windows/Android.

Veja também o [roteiro da candidata](docs/ROTEIRO-STUDIO.md) e a [bancada](docs/BANCADA-CANDIDATA.md).

Base histórica do código público: `a193f7964230fcad0c0f185ef04291e385fbb50d`.
A main recebeu a prévia validada `ad2cd42` e contém a correção funcional de chimbal pendente. O PR #1 tem histórico próprio. A demo HTML antiga permanece
intacta e com seus termos originais. Veja o LICENSE e os avisos de fontes em seus diretórios.
