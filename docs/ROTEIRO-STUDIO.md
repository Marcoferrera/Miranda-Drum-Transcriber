# Roteiro de integração do Studio

O desktop Windows é o primeiro produto. A CLI, a demo HTML histórica e o Studio
convivem na mesma main: o Studio reaproveita a bancada Python sem trocar
ou apagar a demo. O laboratório experimental do REAPER continua separado e privado.

## Implementado na main como prévia

- Studio local: WAV mono/estéreo isolado, dados conhecidos por CSV, sessão JSON, revisão, reprodução alinhada, pauta/tablatura em PDF, MusicXML e MIDI.
- Importação de MIDI GM 4/4 de tempo fixo, canal 10. O fluxo pode reabrir o MIDI do Studio ou importar MIDI revisado da DAW sem usar o detector de áudio novamente.
- Chimbal detectado sem articulação fica para revisão; ataque real anterior ao tempo 1 não vira nota no início do compasso; PDF de tablatura com paginação corrigida.
- O exemplo sintético de 33 eventos e a CLI original continuam disponíveis.
- A receita de empacotamento x64 roda os testes e só entrega um artefato Windows se o ZIP extraído executar a rotina de validação. Artefato de CI não é GitHub Release nem instalador assinado.

## Próximas implementações, em ordem

| Ordem | Implementação proposta | Aceitação |
| --- | --- | --- |
| 1 | Bancada de detecção por peça em áudios inéditos | Medir bumbo/caixa/chimbal com referência anotada, sem deslocar notas até encaixar. Separar contagens por áudio e erros em simultâneos. Não alterar padrão só porque um trecho melhora. |
| 2 | Adaptador REAPER sem modificar a faixa original | Converter origem do item e posição para PPQ; inserir MIDI em pista nova; conferir entrada tardia, recorte e mesma posição. Revisão e exportação continuam no Studio. |
| 3 | Andamento e compasso no projeto | Definir contrato de mapa de tempo e provar mudanças de andamento, compasso irregular e anacruse com gabaritos. Sem misturar BPM estimado e confirmado. |
| 4 | Importação por stem + comparação com separador | Comparar áudio isolado anotado com resultado da separação de uma mix; medir latência, acurácia e RAM no Acer. O separador só entra como opção com benefício demonstrado. |
| 5 | Android para revisão/visualização | Abrir MIDI/partitura e sessão com seletor de arquivos do Android; validar uso com tecnologia assistiva e num aparelho real antes de considerar detector móvel. |

## Antes de promover novas etapas

1. Validar o código e o artefato selecionado em branch candidata (a prévia inicial passou; veja [CONTINUAR.md](CONTINUAR.md)).
2. Testar no Windows: extrair, abrir, carregar exemplo, reimportar MIDI, exportar PDF e reabrir sessão.
3. Após sua aprovação, integrar a branch na main sem apagar históricos. Marcar como prévia, não como versão estável.
4. Só lançar versão estável depois de validar instalação, escuta, acessibilidade em dispositivo e limites documentados.
