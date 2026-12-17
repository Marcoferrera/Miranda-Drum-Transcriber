# Miranda Drum Transcriber

Protótipo local para transformar gravações de bateria em **MIDI editável e partitura convencional**. Primeiro foco: bumbo, caixa e chimbal. A main contém a prévia Studio para Windows, a demo HTML histórica e a bancada experimental em Python.

![Quatro compassos de referência: envelope ilustrativo, eventos MIDI e pauta esquemática](docs/imagens/fluxo-quatro-compassos.svg)

*A imagem representa um gabarito sintético de 33 ataques. Não é captura do aplicativo nem resultado de detecção em uma música.*

## Comece aqui

- **[Continue o desenvolvimento](docs/CONTINUAR.md)** - estado atual, acesso ao código, último build e próxima tarefa. Assistentes de código devem ler [AGENTS.md](AGENTS.md).
- **[Abra o Studio](ABRIR-PRIMEIRO.md)** - execução da versão de código completo. O [build Windows x64 validado](https://github.com/Marcoferrera/Miranda-Drum-Transcriber/actions/runs/50180040318) está em Actions (artefato temporário, não release).
- **Código-fonte completo:** use Code > Download ZIP, `git clone https://github.com/Marcoferrera/Miranda-Drum-Transcriber.git` ou [editar no navegador](https://github.dev/Marcoferrera/Miranda-Drum-Transcriber).

## Experimente

- **[Demo no navegador](demo/Miranda.html):** baixe o HTML e abra localmente. A demo inicial usa notas programadas. Também aceita WAV/MP3 de bateria isolada (até 60 segundos de análise, BPM manual), com exportação MIDI. O GitHub exibe o arquivo-fonte; não é um site publicado.
- **Bancada Python:** gera MIDI, MusicXML e tablatura a partir de [eventos conhecidos](examples/quatro-compassos.csv), sem instalar bibliotecas para esse caminho. Pode gerar PDF com dependências opcionais.
- **REAPER:** importe o MIDI em uma sessão de teste e use um instrumento de bateria General MIDI no canal 10. Esta edição pública não inclui as ações Lua nem instala plugins.

### Teste rápido

Na pasta do repositório, com Python 3.10 ou superior (no Windows também pode usar `py`):

```sh
python gerar.py --eventos examples/quatro-compassos.csv --bpm 120 --compassos 4 --saida exemplo-miranda
python -m unittest discover -s tests -v
```

Confira `batidas.mid`, `partitura.musicxml`, `tablatura.txt`, `revisao.csv` e `relatorio.json` na saída. O gabarito tem 16 chimbais, 8 caixas e 9 bumbos em 4/4. Use uma pasta de saída nova a cada execução. Para PDF, instale `reportlab` e `fonttools` no ambiente virtual e acrescente `--partitura-pdf`. Para processar WAV de bateria isolada, instale `numpy` e `scipy` e substitua `--eventos ...` por `--wav caminho/do/arquivo.wav`; informe BPM e número de compassos.

## Limites atuais

- **A escrita pode ser verificada com entradas conhecidas.** A precisão de transcrição de músicas mixadas ainda não foi validada em escuta.
- A bancada usa grade de semicolcheias, 4/4 e BPM fixo. Não separa stems, não acompanha mapa de andamento e não oferece classificação confiável de todas as articulações.
- Próximo marco: rotular quatro compassos à mão e medir acertos, faltas e extras por peça. Incluir uma entrada tardia da bateria e caixa + chimbal ao mesmo tempo.

## Licenças

O código Python da bancada está sob [Apache-2.0](LICENSE). A demo HTML é disponibilizada para avaliação nesta edição; a licença da bancada não é declarada para ela. A fonte Noto Music tem licença [SIL OFL](fontes/LICENCA-NOTO.txt). O aviso da fonte Bitstream Vera, fornecida pelo ReportLab quando instalado separadamente, está em [licencas/](licencas/bitstream-vera-license.txt). O gabarito é sintético. Não há gravações privadas, pesos de modelos nem sessões REAPER neste repositório.

## Prévia unificada: Miranda Studio

Para desenvolver a prévia, abra [ABRIR-PRIMEIRO.md](ABRIR-PRIMEIRO.md).
O Studio usa o motor Python local para revisar e exportar; a demo HTML original continua independente.
O guia de [decisão de plataforma](docs/DECISAO-PLATAFORMA.md) separa o produto Windows,
o adaptador REAPER e a futura opção Android.

A prévia reimporta MIDI GM no canal 10 em 4/4 e BPM constante. Consulte o [roteiro](docs/ROTEIRO-STUDIO.md) e a [bancada](docs/BANCADA-CANDIDATA.md) para distinguir o que foi construído do que está planejado.
