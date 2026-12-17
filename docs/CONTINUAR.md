# Continue daqui

**Estado em 17/12/2026:** prévia Studio promovida à main com autorização do proprietário. Base validada: [ad2cd42](https://github.com/Marcoferrera/Miranda-Drum-Transcriber/commit/ad2cd42a77894e09bd485d7e060d027cfe62cecd). Os commits posteriores de documentação registram este marco. Nenhuma release publicada nesta etapa.

## Acesso ao código de qualquer computador

- [Código completo no GitHub](https://github.com/Marcoferrera/Miranda-Drum-Transcriber): Code > Download ZIP baixa o snapshot da branch selecionada. Para editar no navegador, abra [github.dev](https://github.dev/Marcoferrera/Miranda-Drum-Transcriber) com sua conta GitHub. A edição web não executa a suíte Python por si só.
- Para desenvolver com histórico e branches: `git clone https://github.com/Marcoferrera/Miranda-Drum-Transcriber.git`. Em cópia existente, confira `git status -sb`, depois atualize com `git pull --ff-only` se estiver na main limpa. Use `git switch -c feat/nome-da-etapa` para uma nova implementação.
- Em um novo chat com assistente de código, basta dizer **"Continue o Miranda-Drum-Transcriber seguindo o AGENTS.md e docs/CONTINUAR.md do GitHub."** Conceda acesso ao repositório quando necessário. Sem acesso a GitHub, disponibilize o ZIP atualizado. O contexto, limites e roteiro estão versionados aqui.

## Último marco verificado

- Main anterior a193f79, prévia d0f90e7, candidata 91718e8, correção Windows 33cf2e6, empacotamento 639154f, navegador no CI ad2cd42. A main avançou na mesma cadeia, sem duplicar merges.
- [Actions 50180040318](https://github.com/Marcoferrera/Miranda-Drum-Transcriber/actions/runs/50180040318): Windows 2022 x64, Python 3.12, 15/15 testes, PyInstaller, ZIP extraído executado, WAV silencioso, ida e volta MIDI com 33 eventos, MusicXML, partitura PDF, tablatura PDF e Chromium (teclado, revisão, sessão e viewport 390 px).
- ZIP interno SHA-256: `38ffc59d21b14d042066561afa97e6fdfdf6e850ba600324de405128e1da808f`. Conferido pelo runner antes de enviar o artefato. A conferência independente após download permanece pendente.
- [Artefato 17173958298](https://github.com/Marcoferrera/Miranda-Drum-Transcriber/actions/runs/50180040318/artifacts/17173958298) tem retenção de 7 dias. Para recriar o pacote, use Actions > Windows portable candidate > Run workflow na main (ou a candidata em teste). O build só envia o ZIP após testes. Não é release.
- CI anterior 50178955512: 15 testes passaram, porém o executável devolveu HTTP 422 em WAV. 639154f inclui SciPy integralmente, detalha HTTP e verifica SHA-256. CI 50179871854 e o CI final passaram.
- Local: a pasta de trabalho não tinha .git e DNS impediu clone/instalação. A cópia local parcial executou 8 testes, 7 pulos; o Chromium local também pulou recursos opcionais. O runner validou o conjunto completo.
- PR #1: ainda aberto na verificação anterior; os dois testes isolados passaram contra a candidata. A correção funcional já integra a cadeia da prévia. Não mescle de novo apenas para fechar o PR.

## Próxima implementação

**Bancada de precisão reproduzível em WAV**, antes de trocar o detector. A ferramenta deve ler referências CSV/MIDI e medir detecções brutas por peça usando pareamento 1:1 com janela explícita (inicialmente ±50 ms). Reportar acertos, faltas, extras, precisão, cobertura, F1, desvios temporais e colisões, por áudio e modo. Cobrir silêncio, ataques simultâneos, entrada tardia e notas próximas. Usar dados sintéticos e amostras públicas permitidas em ambiente de teste, sem incluir músicas privadas no repo. Usar gabaritos inéditos para comparar baseline/multibanda; manter baseline até comprovar benefício. O protótipo local avaliar.py produzido em sessão anterior não foi integrado à main, portanto verificar o código existente antes de criar a versão mantida no repositório.

## Mapa de código

| Arquivo | Papel |
| --- | --- |
| studio.py | Servidor HTTP local, validação de entradas, revisão, sessão e ZIP |
| studio/index.html, studio/studio.css, studio/studio.js | Interface, grade, edição e reprodução |
| detector.py | Candidatos de ataque em WAV isolado, baseline e multibanda |
| gerar.py | Leitura CSV, quantização, revisão, MIDI e tablatura/CLI |
| midi_import.py | Entrada GM canal 10, PPQ, 4/4 e BPM fixo |
| partitura.py | MusicXML e pauta PDF |
| scripts/build_portable.py | PyInstaller, testes do ZIP extraído e checksum |
| tests/ | Testes unitários, regressão e navegador |
| examples/quatro-compassos.csv | Gabarito 33 ataques |
| demo/Miranda.html | Demo original preservada |

## Roteiro e execução

Leia [ABRIR-PRIMEIRO.md](../ABRIR-PRIMEIRO.md), [ROTEIRO-STUDIO.md](ROTEIRO-STUDIO.md), [BANCADA-CANDIDATA.md](BANCADA-CANDIDATA.md) e [DECISAO-PLATAFORMA.md](DECISAO-PLATAFORMA.md). Windows primeiro, REAPER sem tocar o WAV, mapa temporal, separação opcional medida e Android para revisão. Os testes físicos, acessibilidade assistiva, qualidade de transcrição real e instalação assinada continuam pendentes.
