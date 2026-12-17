# Validação da prévia local

Resultado deste pacote, em ambiente isolado Linux/Python 3.12:

| Teste | Resultado |
| --- | --- |
| Suite Python | 9 testes passaram: exemplo público, preservação de chimbal incerto, sessão, limites de entrada, silêncio e candidato sintético, limites da interface local e geometria do PDF. |
| Gabarito | 33 eventos em 4 compassos: 9 bumbos, 8 caixas e 16 chimbais. ZIP continha MIDI, MusicXML, revisão, relatório, tablatura e os dois PDFs. |
| PDF de tablatura | Regressão em 4, 8 e 9 compassos. Layout de 8 compassos conferido por renderização; não sobrepõe os cartões. |
| Chromium | Fluxo completo: exemplo por teclado, foco na sessão, mudança de compasso, editar/desfazer, alerta de pendência, ZIP, salvar/reabrir, tocar/pausar com Espaço e cursor da grade. Sem rolagem horizontal da página a 390 px. |
| Acessibilidade | Axe sem violações na tela do exemplo nas regras automatizadas WCAG A/AA selecionadas. Não é certificado de conformidade; faltam leitura por tecnologia assistiva e teste manual no Windows. |
| WAV | Silêncio sintético não produziu batidas. Um sinal agudo de teste gerou sugestão de chimbal incerto, sem promover a aberto/fechado. Não mede a qualidade do detector em áudio real. |

Ainda não testado: Windows/Acer, instalador, Android, plugin do REAPER, áudio real de bateria e mix com outros instrumentos, BPM automático, separador de stems e mapa irregular. O limite de 3 minutos é da prévia; a meta de consumo leva medição separada no PC. Veja [a decisão de plataforma](DECISAO-PLATAFORMA.md).

Cliques de revisão podem mudar a classificação, e as origens detectadas continuam no CSV.
Arquivos de entrada são lidos, não sobrescritos; a exportação usa pasta temporária e entrega um novo ZIP.
