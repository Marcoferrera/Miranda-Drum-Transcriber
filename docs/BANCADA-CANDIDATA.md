# Bancada da candidata unificada

Base histórica da `main` pública: `a193f79`; o commit `d0f90e7` do Studio já descende dela.
A candidata agrega correções/testes nessa cadeia, preservando a demo antiga e a CLI.
A candidata validada `ad2cd42` foi promovida à main como prévia. O [registro de continuidade](CONTINUAR.md) contém os logs, identificação do artefato e checksum do build aprovado. O roteiro não transforma a prévia em versão estável.

## Testes reproduzíveis

- `python -m unittest discover -s tests -v`: 15 testes com as dependências opcionais instaladas.
- `python tests/browser_studio.py`: Chromium, entrada por teclado, foco/edição/desfazer, consentimento de exportação parcial, ZIP, salvar/reabrir, reimportar MIDI, sincronizar áudio e adaptar a 390 px. Axe é opcional, não certificação.
- Gabarito de quatro compassos: 33 eventos (9 bumbos, 8 caixas, 16 chimbais). Importar e exportar esse MIDI devolve os mesmos bytes no teste. Não é teste de precisão de áudio.
- Caso de fronteira: tempo 1 em 1 s, evento em 0,950 s não entra no primeiro tempo; eventos simultâneos de peças diferentes são preservados. CSV de origem e pasta de saída preexistente vencem a regressão sem sobrescrita.
- Recompilação Linux com PyInstaller em ambiente isolado: extraí o ZIP e conferi WAV silencioso, gabarito de 33 eventos, reimportação MIDI, MusicXML e dois PDFs pelo binário. Não comprova Windows.
- Build Windows: o CI só deve publicar como artefato de teste se o executável do ZIP extraído abrir a interface e processar o WAV sintético, reimportar o MIDI e salvar MusicXML e PDFs. Consulte o status real de Actions; a receita, sozinha, não é evidência de compilação.

## Ensaio com áudio real já gravado, sem equipamento físico

Amostras isoladas [MDB Drums](https://github.com/CarlSouthall/MDBDrums), usadas fora do repositório,
sem arquivos de áudio ou anotações dentro do pacote. Licença do dataset: CC BY-NC-SA 4.0.
Comparação por peça antes da quantização, janela de ±50 ms, pareamento cronológico 1:1.
Chimbal aberto/fechado/pedal foram agrupados na referência. Não ajustamos o detector nesses ensaios.

| Amostra / modo | Bumbo A/F/E | Caixa A/F/E | Chimbal A/F/E |
| --- | --- | --- | --- |
| Rock, 13,091 s / padrão | 12 / 0 / 0 | 12 / 0 / 12 | 1 / 47 / 0 |
| Rock / multibanda | 11 / 1 / 14 | 12 / 0 / 22 | 34 / 14 / 1 |
| Punk, 28,763 s / padrão | 73 / 0 / 22 | 33 / 9 / 10 | 0 / 50 / 4 |
| Punk / multibanda | 73 / 0 / 145 | 34 / 8 / 76 | 21 / 29 / 36 |

A/F/E = acertos, faltas, extras. O modo multibanda melhora a cobertura de chimbal,
mas no segundo áudio dispara muitos extras nas três peças. **Não deve substituir o padrão.**
No Studio, as candidatas de áudio ficaram como pendências, confrontadas com a contagem
produzida pelo detector. Não foi validado em mistura completa, nem medida precisão por
articulação. Testes de equipamento, Windows do usuário e REAPER ficam separados.
