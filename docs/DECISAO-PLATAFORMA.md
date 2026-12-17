# Decisão proposta · Windows primeiro, REAPER como integração, Android depois

## Escolha

O produto principal deve ser um **app local para Windows**. O REAPER continua
útil como ambiente de revisão e audição, não como requisito para gerar
partitura. Android é uma etapa posterior, inicialmente para abrir e revisar
saídas, não para rodar separação de áudio no telefone.

| Opção | Serve bem para | Custo ou limite |
| --- | --- | --- |
| Script para REAPER | Inserir MIDI em pista nova, testar com o instrumento da DAW, preservar posição no projeto e ler o mapa de tempo. | Exige REAPER; não melhora por si só o detector; não substitui a exportação de pauta. |
| App local Windows | Fluxo único WAV → revisão → MIDI e pauta, sem depender da DAW; espaço para comparação e acessibilidade. | Precisa empacotar Python/motor/fontes e testar instalação, permissões, CPU e memória. |
| App Android | Visualizar pauta e importar/salvar arquivos de revisão usando seletor de documentos do sistema. | Adiar detector/separador até medir memória, térmica e experiência de arquivos grandes no telefone. |

## Divisão do código

- **Núcleo comum.** Trabalhe com evento absoluto (segundo, peça, intensidade, origem da detecção), decisão e posição quantizada. A posição editada não deve apagar o tempo original. Use MIDI ou MusicXML como interfaces de troca, sem reescrever o detector para cada plataforma.
- **Motor de áudio.** Análise de candidatos em processo separável. A separação de stems, quando for implementada, é um módulo anterior e opcional. Registre o alinhamento com o áudio original. Não prometa identificação de articulação antes de medir.
- **Editor e exportação.** Revisão humana, colisões e estados explícitos. Renderize MIDI e notação a partir dos mesmos eventos confirmados. O Studio local atual chama o motor Python pela interface de revisão já usada na CLI.
- **Adaptador REAPER.** Fase seguinte: Lua lê seleção e offsets, dispara o motor em processo separado (sem travar a interface), converte posições do projeto para PPQ e insere MIDI em pista nova. Não altere a pista WAV. Compare início da seleção, tempo 1 e mapa de tempo. Nas primeiras entregas, o fluxo manual de importar o MIDI já funciona como ponte; nenhum script Lua é instalado nesta prévia.
- **Android.** Primeira entrega móvel sugerida: seleção pelo Storage Access Framework e visualização/revisão de uma sessão existente. Detector móvel ou conversão completa ficam para avaliação separada.

## Critérios antes de avançar de fase

1. **Escrita:** 33/33 no gabarito, pauta e tablatura legíveis, PDF sem sobreposição, MIDI preservando simultâneos e revisão sem chimbal incerto.
2. **Detecção:** quatro compassos isolados com anotações por peça, entrada tardia, simultâneos e pelo menos outro áudio mantido fora da calibração. Compare faltas/extras/acertos por peça antes da quantização (tolerância inicial ±50 ms). Compare stem e mix/separação em conjunto separado. Não tome a bancada sintética como um teste de precisão real.
3. **Acer Windows:** meça duração, pico de memória e CPU sustentada primeiro em áudio de 60 s e depois no limite da prévia. Meta de projeto, não medida aqui: interface responsiva, orçamento sustentado de CPU/GPU/RAM abaixo de aproximadamente 50% e, se houver GPU, VRAM sustentada até 2 GiB na RTX 2050. Antes de empacotar, separar trabalho pesado em processo cancelável e medir cancelamento.
4. **Beta:** Windows limpo, abrir pelo menu Iniciar ou atalho, salvar/reabrir sessão fictícia, testar teclado/leitor de tela. Só então empacotar instalador. Android exige ensaio em aparelho real antes de qualquer anúncio de compatibilidade.

Referências: [API ReaScript oficial](https://www.reaper.fm/sdk/reascript/reascripthelp.html)
e [seletor de documentos no Android](https://developer.android.com/training/data-storage/shared/documents-files).
