# Miranda Drum Transcriber | instruções para continuidade

Este é o repositório público e a fonte de verdade do projeto. Leia primeiro [docs/CONTINUAR.md](docs/CONTINUAR.md), [docs/ROTEIRO-STUDIO.md](docs/ROTEIRO-STUDIO.md) e [docs/BANCADA-CANDIDATA.md](docs/BANCADA-CANDIDATA.md). Confirme o HEAD remoto e as alterações locais antes de editar. Atualize CONTINUAR.md ao encerrar uma etapa relevante com o que mudou, SHA/links verificáveis, testes, limites e o próximo passo.

- Trabalhe em português do Brasil, explicando decisões técnicas ao Marcos como tutor. Priorize ferramentas gratuitas e processamento local.
- A main contém uma prévia funcional; novas funcionalidades começam em branch separada. Antes de promover à main, valide a candidata e obtenha aprovação do responsável. Não publique release nem acesse o laboratório privado REAPER sem autorização.
- Preserve a CLI, a demo HTML histórica e os formatos de entrada/saída. Não substitua arquivos de áudio originais. Não versione gravações particulares, sessões reais, segredos ou artefatos de build.
- Use gabaritos sintéticos em testes. Diferencie teste de escrita, detecção acústica, navegador e binário Windows extraído. Não anuncie precisão só por usar o gabarito de 33 eventos.
- Motor padrão: baseline. Multibanda fica experimental até demonstrar vantagem em áudios inéditos com métricas por peça. Chimbal incerto permanece em revisão.
- Produto Windows primeiro, integração REAPER como adaptador que escreve MIDI em pista nova, Android inicialmente para revisão. Mapa de tempo/compasso e separação opcional dependem de validação.
- Rode a suíte Python e, para mudanças de interface, o teste de navegador. Valide o ZIP no runner Windows para alterações de empacotamento; registre resultados e skips reais. Use `docs/CONTINUAR.md` como ponto de retomada, não dependa da memória de conversas.
