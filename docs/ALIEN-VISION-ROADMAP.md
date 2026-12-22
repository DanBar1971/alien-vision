# ALIEN VISION · Roteiro para a versão 1.0

Revisão de 21 de dezembro de 2026. A versão 0.1.118 THE EYES foi publicada e instalada; consultar a auditoria de aceitação abaixo. O histórico anterior é preservado. A [0.1.100](https://github.com/DanBar1971/alien-vision/releases/tag/av-linux-v0.1.100) foi publicada pelo [processo protegido](https://github.com/DanBar1971/alien-vision/actions/runs/50603190298). A entrega seguinte está no [PR #28](https://github.com/DanBar1971/alien-vision/pull/28). As versões posteriores na matriz são metas de planeamento. Cada uma depende dos testes indicados.

O percurso diário começa nas câmaras e termina no evento original. Veículos, Objetos e Faces consultam os resultados existentes. A falta de uma leitura de matrícula, de classificação ou de velocidade nunca deve ocultar uma passagem. As experiências com outros detetores ficam separadas do NVR permanente.

## Estados da entrega

| Versão | Código | Testes | Compilação | Publicação assinada | Instalação no Dell | Validação no Dell |
| --- | --- | --- | --- | --- | --- | --- |
| 0.1.99 | Integrado | Ensaios de galeria | AMD64 | [Publicada](https://github.com/DanBar1971/alien-vision/releases/tag/av-linux-v0.1.99) | Por confirmar | Pendente |
| 0.1.100 | [#27](https://github.com/DanBar1971/alien-vision/pull/27) integrado | Release e galeria aprovadas | Linux e HAOS AMD64, 23 camadas por imagem | Três ficheiros verificados | Por confirmar | Pendente |
| 0.1.101 | #28 integrado | Testes aprovados | Linux e HAOS AMD64 | [Publicada](https://github.com/DanBar1971/alien-vision/releases/tag/av-linux-v0.1.101) | Por confirmar | Pendente |
| 0.1.102 | Candidato em desenvolvimento | A executar | A verificar | Pendente | Pendente | Pendente |

A versão 0.18.3 identifica o motor Frigate. A versão do produto deve ser lida no ALIEN UPDATE CENTER. O instalador fixa o código de origem e o antecessor. Preservar autenticação, assinatura, SHA-256, cópia anterior à aplicação, reversão e limite de 100 camadas. Testar com dados sintéticos e rede isolada. Qualquer instalação, reinício ou intervenção física exige autorização prévia.

## THE EYES 0.1.118 — auditoria e próxima fase

**Base instalada:** [VISION 0.1.118](https://github.com/DanBar1971/alien-vision/releases/tag/av-linux-v0.1.118) e CORE 1.2.22, confirmadas pelo responsável e pelos diagnósticos disponíveis em 21/12/2026. PR #32 integrado em e290fc91f8bd0a88ab2372ed9f5bd94741fadb27; [workflow de produção](https://github.com/DanBar1971/alien-vision/actions/runs/50698875089) aprovado, assinatura Ed25519 e assets verificados. A aceitação física foi explicitamente adiada. Não confundir release publicada com validação completa.

| Área | Estado técnico / observação pós-instalação | Critério de aceitação ainda em falta |
| --- | --- | --- |
| Entrada de vídeo e NVR | Todas as 7 entradas forneciam vídeo na amostra pós-instalação; zero frames descartados nessa amostra. 3 câmaras com deteção ativa, 4 desativadas por configuração. Coral continua em produção. | Estabilidade em intervalos prolongados, recuperação de interrupções, cobertura de gravações. |
| Deteção e seguimento | Correção da confiança YOLOX presente na imagem; RF-DETR/OpenVINO e ByteTrack locais experimentais. | Benchmark no equipamento com conjunto de referência local, mesmas condições, falsos positivos e negativos, carga e continuidade. Não trocar o motor permanente sem aprovação. |
| Veículos e OCR | Galeria existente, filas com isolamento por câmara, candidatos OCR PT e multiframe manual de recortes autorizados; nenhum resultado é confirmação automática. | Em 24h, os dois sensores de ocupação automóvel consultados não registaram estado ativo; não prova ausência de passagens. Observar um percurso real consentido e correlacionar ID, fotografia, gravação, OCR e Sentinel. Explicitar consultas parciais. |
| Pessoas e faces | Diagnóstico manual usa o motor local existente; não envia imagens nem identidade ao NEXO. | Confirmar permissões e funcionamento local sem ampliar reconhecimento de identidade. Protocolo facial remoto não implementado. |
| Velocidade, direção e zonas | Cálculo experimental e contagem de IDs distintos por zona com testes sintéticos e ORM empacotado. | Nenhuma zona de velocidade observada com quatro distâncias configuradas. Requer plano físico medido, câmara fixa, referência e tolerância explícitas. Confirmar autorização HTTP específica da rota zone-counts em ensaio permitido; não contornar bloqueios anteriores. |
| NEXO CLASSIFY | 7 modelos, 5 treinados, 43 exemplos, 12 exemplos em falta para mínimos, 0 ensaios independentes. API holdout integrada. | Validar imagens novas autorizadas sem repetir exemplos de treino, incluindo desconhecidos; resultados por classe. Não automatizar decisões. |
| MQTT e Sentinel | Ligação e subscrição ativas, telemetria recebida; nenhum veículo nos contadores Sentinel das últimas 24h consultadas. | Correlacionar cada evento de teste na origem e destino. Conferir mapeamento: 6 câmaras no NEXO vs 7 no VISION; confirmar se a entrada de teste deve ficar excluída. |
| Update Center | Versão nova visível; captura apresenta pedido pendente sem operação confirmada. | Diagnóstico read-only do controlador, timer, fila e estado do host. Não limpar pedidos, reiniciar ou reconfigurar sem autorização. |
| Backup | Instalação concluída; backup automático SQLite do CORE reporta falha. | Confirmar cópia recente verificável, causa da falha e recuperação; não eliminar backups existentes. |
| HIVE / PhoneBox / OSD / Gateway / HomeNAS | Implementações anteriores e testes parciais; não houve ensaio funcional completo pós-release. | Validar destino, reprodução, autorização e recuperação individualmente. |
| HAOS ARM64 | Não validado; release Linux e HAOS AMD64 testadas. | Compilação e execução ARM64 em ambiente separado antes de anunciar suporte. |

### Entrega de diagnóstico 0.1.119 — candidata

Por pedido de Daniel, consolidar as correções do PR #33 numa atualização direta 0.1.118 → 0.1.119. Não substituir o Coral, alterar configurações de câmaras, ativar reconhecimento facial remoto, nem alterar o protocolo de autorização do host.

- OCR: indicar consultas incompletas por câmara e distinguir zero eventos, janela fora do alcance e amostras desatualizadas.
- Update Center: indicar idade do último estado do host e idade do pedido na fila, sem ler conteúdo do pedido, repetir, cancelar ou desbloquear pedidos. Um pedido pendente continua a bloquear novas operações.
- O controlador Linux instalado não é substituído. Diagnóstico de timer/serviço e reparação de uma fila efetivamente bloqueada continuam a exigir inspeção local autorizada. A atualização não é uma reparação confirmada do host.
- A versão 0.1.119 só pode ser publicada após validação da revisão exata, assinatura Ed25519, integridade dos assets, compilação Linux/HAOS AMD64, testes gerais e instalador com backup/rollback. Ensaios físicos continuam pendentes.

### Próxima fase — produto independente e interface simples

A pedido de Daniel, tornar VISION instalável e compreensível sem NEXO, Home Assistant ou conhecimentos Frigate. O guia inicial começa por câmaras, vídeo e gravação, explica detetores locais, funções opcionais, NEXO na LAN e serviços generativos/API. Não instala motores nem ativa integrações automaticamente. A lista de opções principais tem pesquisa sem acentos e inclui atalhos para configurações técnicas nativas; o modo avançado preserva formulários e permissões existentes. O gestor de câmaras apresenta sete separadores essenciais e um único grupo secundário, sem remover funções.

Critérios: testar instalação limpa sem NEXO (incluindo primeiro arranque e primeira câmara), navegação desktop/móvel, perfis viewer/admin, atalhos nativos, edição pendente e tradução. A nova interface ainda necessita de validação no servidor instalado. Não confundir guia de configuração com instalador universal.

Trabalhos seguintes separados: diagnóstico do motor de deteção, biblioteca facial com fila de treino distinta do reconhecimento e revisão humana, MCP VISION com permissões explícitas e auditoria, referências públicas licenciadas de objetos com validação independente. Sem aprendizagem automática de identidades faciais, envio de imagens privadas ou escrita remota não autorizada.

### MCP VISION — primeira entrega (candidata, apenas leitura)

- Serviço HTTP MCP em `/api/alien-vision/mcp`, integrado no HTTPS e na autenticação nativa Linux. Desativado inicialmente; administrador autoriza/revoga em Definições → Ligações opcionais → MCP — acesso de IA. Sem porta nova, sem exposição externa, sem HA/NEXO obrigatório.
- Compatibilidade JSON-RPC com protocolos 2025-03-26, 2025-06-18 e 2025-11-25; não se declara compatibilidade com clientes remotos modernos antes do ensaio. Rejeita origens de browser e chamadas sem sessão administrativa. Não entregar a sessão administrativa a um serviço cloud. A ligação ChatGPT necessita de autorização dedicada e integração remota segura, ainda por implementar.
- Oito ferramentas: saúde, câmaras, filtros atuais de deteção, motores, configuração facial agregada, OCR agregado, registo NEXO e fila de atualização. Sem imagens, credenciais, matrículas, nomes de pessoas, comandos, escrita de configuração ou pedidos de manutenção. Pontuação e telemetria não equivalem a prova de desempenho ou entrega de eventos.
- Testes unitários de projeção/segurança e testes de navegador de autorização/revogação; teste HTTPS no contentor descartável incluído na futura compilação de distribuição. Nenhuma ativação em produção.
- Fases seguintes: credenciais dedicadas com âmbito, auditoria, propostas validadas e aprovação explícita de alterações específicas, sem reutilizar credenciais de administrador nem expor terminal. Revisão facial continua supervisionada; o filtro de revisão não deve transformar uma pontuação de confiança em confirmação de identidade ou treino automático.

### MCP VISION — segunda entrega (candidata, chave dedicada)

- Chave de leitura aleatória, mostrada uma vez, validade de sete dias, digest SHA-256 guardado com permissões 0600. Rotação e desativação revogam a chave anterior. Geração exige sessão de administrador, CSRF e confirmação explícita.
- A autenticação nativa aceita a chave somente no URI exato /api/alien-vision/mcp, sem query, sem prefixos de caminhos e sem papel admin. O endpoint revalida o mesmo token, autorização ativa e HTTPS; pedidos com Origin são recusados. Sem acesso a configurações nativas, imagens, matrículas, sessões de administrador ou manutenção.
- Novo workflow de desenvolvimento independente da publicação compila um contentor Linux descartável, verifica limite de camadas e testa HTTPS com fixture desativada e rede isolada. Não publica assets, não usa chaves de assinatura e não instala em produção. A prova de integração continua pendente até concluir o workflow real.
- Não se declara OAuth, acesso cloud ou ligação ChatGPT operacional. Uma chave de acesso é apenas a primeira etapa; o acesso remoto e as permissões de escrita continuam separados. Biblioteca facial e CLASSIFY permanecem no roadmap, sem treino automático de identidades.

### Biblioteca facial — revisão prioritária (candidata)

- A imagem Docker usa o frontend nativo pré-compilado. O novo asset av-face-review.js é copiado para a imagem e carregado pelo index.html, sem depender de alterações React não compiladas.
- Na biblioteca facial existente, painel expansível de revisão: contagens por grupo de tentativas, filtros de prioridade/confiança elevada/formato desconhecido/todas e localização do próximo cartão nativo. A confiança elevada exige pontuações existentes válidas e coerentes no grupo, acima do limiar configurado. Formato ambíguo nunca é considerado confiança elevada.
- Leitura local, apenas com sessão de administrador, sem pedidos de novas imagens, sem reconhecimento adicional, sem escrita, ocultação de cartões, alteração de seleções, confirmação ou treino automático. O utilizador continua a abrir e rever o cartão nativo.
- Testes de navegador com dados sintéticos e verificação do asset empacotado. A integração visual com biblioteca real e a redução efetiva do tempo de revisão ainda exigem ensaio local. Motor facial remoto não implementado.

### DETECTION ENGINE — diagnóstico da cadeia de deteção (candidato)

- A ferramenta de leitura vision_detection_settings do MCP mantém o contrato das oito ferramentas e passa a distinguir câmara desativada, deteção desativada, classes de veículos em falta, estatísticas indisponíveis, desativação em runtime, ausência de entrada ou processamento, entrada abaixo do alvo, processamento abaixo da entrada e vídeo ativo com ou sem inferência observada.
- Mostra FPS, contadores de interrupções/reconexões quando fornecidos, resolução de deteção e área dos filtros em fração da imagem. O limite de aviso de 80% é uma heurística operacional, não um limiar de qualidade. Sem alterações aos limiares reais das câmaras.
- Galeria e inspeção de passagem não utilizam estado de runtime antigo como evidência atual; apresentam separadamente ausência de inferência numa amostra e défice de processamento. Nenhuma conclusão sobre passagens físicas, precisão ou entrega Sentinel a partir destes números.
- Testes unitários e de navegador sintéticos; validação física continua pendente. Próximo ensaio: confirmar passagens reais com intervalo conhecido, gravação, evento, Review e receção Sentinel pelo mesmo identificador, sem publicar imagens privadas.

### CLASSIFY — protocolo de referências públicas (planeamento)

A aprendizagem supervisionada de objetos deve ser independente da biblioteca de identidades. Antes de importar um exemplo, registar classe pretendida, origem, URL do ficheiro original e página de autoria/licença, autor, licença e versão, data de consulta, SHA-256 e grupo de proveniência. Admitir apenas imagens de objetos não biométricos com licença adequada à utilização e eventual redistribuição; excluir imagens com pessoas identificáveis, matrículas legíveis e licenças ambíguas. Não usar os rótulos automáticos de um modelo como verdade de treino. Revisão humana antes da inclusão. Separar treino e validação por objeto/sessão/origem, não por fotogramas do mesmo vídeo; rejeitar duplicados e quase duplicados. Medir resultados por classe e rejeição de desconhecidos com amostras independentes, mantendo contagens e incerteza. Comparar antes/depois com o mesmo conjunto de validação congelado e não promover resultados só por melhoria aparente no treino. O NEXO continua autónomo e inalterado; importador, armazenamento e integração de referências exigem trabalho separado, testes e autorização. Nenhuma imagem pública foi importada nesta etapa.

### CLASSIFY — pré-validação local de referências (candidato)

O painel de modelos de objetos inclui um verificador de manifesto JSON de referências Commons, sem download, envio, escrita, armazenamento ou treino. Verifica esquema, limites, declarações de revisão, licença admitida, correspondência do nome do ficheiro original e página, SHA-256 declarado, duplicados e separação dos grupos declarados entre treino e validação. Mostra contagens e avisos de cobertura, incluindo desconhecidos. Testes sintéticos de navegador verificam rejeições e ausência de pedidos adicionais de rede durante a validação. O verificador não autentica metadados, licença, bytes, conteúdo visual, quase duplicados ou independência real: todos continuam a exigir revisão humana. O importador e treino supervisionado no NEXO permanecem pendentes; NEXO 1.2.22 não foi alterado.

### DETECTION ENGINE — evidência agregada de eventos via MCP (candidato)

A ferramenta vision_detection_settings cruza a saúde atual da câmara com uma consulta local à base de dados de eventos nativos. Janela fixa de 24 horas, apenas eventos de classes de veículos iniciados na janela, retidos e não marcados como falso positivo. Consulta limitada a 5000 linhas mais uma para detetar truncamento e até 128 câmaras admitidas; as contagens parciais não são totais completos. Retorna contagens por classe e indicadores de fotografia/vídeo, sem IDs, matrículas, imagens, nomes de pessoas ou dados de eventos individuais. Uma consulta indisponível devolve estado desconhecido, não zero. Não mede passagens físicas, não confirma conteúdo dos ficheiros nem entrega Sentinel. Testes unitários sintéticos e verificação da consulta ORM nativa via HTTPS no contentor descartável incluídos; validação local e resultados da nova revisão ainda pendentes.

### CLASSIFY — conferência de integridade local (candidato)

**Conferência local dos ficheiros:** após aceitar a estrutura do manifesto, seleciona os ficheiros originais já obtidos legalmente. O browser calcula SHA-256 através de Web Crypto num contexto seguro, sem transferir dados. Limites: 200 ficheiros, 15 MiB por ficheiro e 256 MiB no lote. Compara os bytes com os hashes declarados; distingue correspondentes por treino/validação, referências em falta, ficheiros inesperados e duplicados no lote. Mudar o manifesto invalida a conferência anterior. O resultado não autentica a origem, licença, autoria, conteúdo visual, tipo de imagem ou independência dos objetos. Não importa nem treina. Testes usam exclusivamente bytes sintéticos; integração com NEXO requer autorização e implementação próprias.

### Próximas etapas por prioridade

1. **P0 — saúde e recuperação:** resolver com evidência o estado pendente do Update Center; testar fila/status sem executar pedidos; diagnosticar backup CORE separadamente.
2. **P1 — Detection Reliability:** comparar uma passagem conhecida no vídeo e no histórico do evento; localizar a etapa em falta (entrada, filtro, tracking, Review, OCR ou MQTT); apresentar consulta OCR parcial por câmara; medir perda e latência apenas com dados anotados localmente.
3. **P2 — Object Intelligence:** ensaios holdout por classe e desconhecidos com consentimento; verificar resultados e rejeições, sem aumentar o treino automaticamente.
4. **P3 — Calibração e benchmark:** plano de quatro pontos, distâncias reais, referência independente; comparar Coral, YOLOX/OpenVINO e RF-DETR sem perturbar gravação; escolha humana baseada em métricas.
5. **P4 — Integrações e recuperação:** HIVE, PhoneBox, HA/OSD, Gateway, HomeNAS, arquivo e restauro, PTZ/áudio conforme capacidades. Confirmar ausência de regressões e critérios da 1.0.

A nova fase começa numa branch separada da 0.1.118 estável. Não alterar versão, publicar release ou modificar hosts até existir entrega coerente e testes. Não enviar imagens reais, registar identificadores pessoais, nem executar automatismos não validados. Os números acima são amostras operacionais, não métricas de precisão. Dados de instalação detalhados ficam no ambiente privado.

## Matriz de aceitação

| Funcionalidade | Estado real | Evidência | Dependências | Problema identificado | Correção necessária | Teste de aceitação | Versão alvo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Identidade e navegação | Publicada | #27, testes de produto, idiomas e menu | Recursos empacotados e cache | Texto antigo em reinício e diálogos | Manter traduções e ficheiros versionados, preservar licenças | Abrir menu e diálogo em PT/EN numa sessão antiga e cancelar sem reiniciar | 0.1.100 |
| Stream, movimento e recuperação | Parcial | Telemetria agregada regista reconexões e uma entrada a zero FPS | Origem de vídeo, FFmpeg e descodificador | Agregado sem identificação da entrada | Separar FPS de entrada, processamento e deteção por câmara ativa | Correlacionar estatísticas, erros, segmentos e retoma após falha controlada em réplica | 0.1.101 a 0.1.102 |
| Deteção contínua | Investigação prioritária | Histórico HA com classe de veículo numa passagem, sem ID recuperado | Coral, resolução de deteção, mapa de classes e máscaras | Um contador agregado não localiza uma perda | Usar a consulta de passagem e comparar filtros sem alterar a produção | Repetir com e sem veículo, anotar falsos positivos e seguir o mesmo ID até à galeria | 0.1.101 a 0.1.102 |
| Filtros e zonas | Diagnóstico em revisão | Validador nativo, mapa do modelo e ensaio HTTPS | Classes seguidas, área, pontuação inicial e mediana | Alguns mapas agrupam os índices 2 e 7 em car | Verificar o mapa real antes de propor truck, manter os limites de base | Comparar uma variável de cada vez em cópia isolada, medir deteções perdidas e excessivas | 0.1.101 a 0.1.102 |
| Review, Explore, BD e vídeo | Existentes | Eventos e multimédia do NVR de teste | Retenção, zonas, movimento e severidade | Segmento, fotografia e evento podem ter retenções diferentes | Cruzar tempo, ID e indicadores de multimédia | Abrir fotografia e vídeo a partir do mesmo evento e testar ausência por expiração | 0.1.101 a 0.1.102 |
| Veículos e Objetos | Galerias desde 0.1.99 | [Galerias](../alien_vision/alien-vision-events.html) e testes de navegador | API nativa, permissões e atualização | Difícil localizar uma passagem em falta | Pesquisa, diagnóstico por hora e proveniência | Na primeira página, observar atualização automática, detalhe, pesquisa e paginação sem duplicar ficheiros | 0.1.101 |
| OCR e veículos conhecidos | Candidatos e confirmação manual em revisão | [Encaminhamento](../alien_vision/av_dispatch.py) e [biblioteca](../alien_vision/av_plates.py) | Autorização por câmara, evento car terminado e fotografia | Resultados divergentes ou expirados | Associar ID e câmara, distinguir nome, candidato e confirmação | Testar ausência, conflito, confirmação, retirada, permissões e expiração sem prolongar retenção | 0.1.101 a 0.1.102 |
| Vídeo completo e intervalo | Em revisão | [Leitor MP4](../alien_vision/neural/run_job.py) e teste após 30 s | Horários de apresentação válidos e recursos | Corte antigo aos 30 s | Amostrar todo o período até 300 imagens e marcar falhas de cobertura | Verificar início, fim, intervalo, lacuna interna, cancelamento e limite de tempo | 0.1.101 |
| Velocidade e direção | Configuração em revisão | [Cálculo](../alien_vision/av_speed_lab.py) e zona nativa | Vista fixa, plano medido e unidades | Sem referência física validada | Guardar por câmara, reler, impedir conflitos e bloquear vistas móveis | Confirmar persistência e comparar ambas as direções com uma referência independente | 0.1.101 a 0.1.102 |
| IA local, Intel e RF-DETR | Experimental | Ensaios de motores locais em vídeo | CPU, GPU e tempo por imagem | Um modelo excedeu o tempo no vídeo completo | Oferecer intervalo e manter o Coral em produção | Comparar as mesmas imagens anotadas, carga, falsos positivos e continuidade no hardware | 0.1.102 |
| NEXO CLASSIFY | Treino parcial | [Cliente de objetos](../alien_vision/av_objects.py) e contadores separados | Classes suficientes e fotos independentes autorizadas | Treino interno sem validação externa ao conjunto de treino | Mostrar exemplos em falta, acertos e rejeições. Conservar uso manual | Testar cada classe e desconhecidos, aprovar critérios e só depois associar ao ID original | 0.1.101 a 0.1.103 |
| Faces, HD e fallback | Parcial | Testes de fallback e diagnóstico de imagem isolado | Permissões e biblioteca local | Motor remoto sem prontidão confirmada | Manter autorizações, distinguir ausência de rosto de resultado inconclusivo | Testar recusa de acesso, HD indisponível e retorno normal com imagens consentidas | 0.1.103 |
| MQTT, GPU e Sentinel | Estado recebido | [Telemetria](../alien_vision/av_nexo_health.py) e subscrição ativa | Broker, prefixo, mapeamento e relógios | Receção de saúde não comprova receção de cada evento | Correlacionar eventos new/update/end, idade e motivo de rejeição | Seguir um ID em tempo real, confirmar métricas GPU atuais e sinalizar amostra antiga | 0.1.102 a 0.1.103 |
| ALIEN HIVE e PhoneBox | Parcial | Telemetria MQTT de nós | Nó disponível, permissões e cliente | Entrega final sem confirmação | Comparar emissão, receção e apresentação | Confirmar uma ocorrência de teste no destino, sem duplicação após reconexão | 0.1.103 |
| OSD, Home Assistant e Advanced Camera Card | Configuração observada | Recurso e cartões presentes, testes do editor | Associação HA e stream OSD | Configuração não confirma reprodução | Verificar serviço de vídeo e entidades por câmara | Comparar valor, hora e recuperação no VISION e no cartão em PC e telemóvel | 0.1.103 |
| PTZ e rondas | Controlo parcial | Testes de patrulha local e perfis | Capacidades reais, sensores e posição inicial | Movimento invalida uma calibração fixa | Separar perfis, ativação explícita e regresso à posição | Ensaiar parar, retomar e regressar com autorização. Impedir velocidade durante movimento | 0.1.103 |
| ONVIF, Tuya, Tapo, Xiaomi e áudio bidirecional | Dependente do equipamento | Testes simulados dos painéis, adaptadores e HA | Protocolo, microfone, altifalante e credenciais existentes | Vídeo disponível não prova controlo ou áudio | Verificar cada capacidade declarada | Testar comandos físicos autorizados e áudio nos dois sentidos por modelo | 0.1.103 |
| Monitor Mode e ALIEN HISTORY ENGINE | Implementados | Testes de recuperação e [leitor](../alien_vision/av_history_preview.py) | Kiosk e codecs | Retoma e continuidade por provar no LCD | Validar segmentos originais e versão compatível | Procurar, pausar, retomar, mudar de câmara e atravessar uma lacuna | 0.1.104 |
| Arquivo HomeNAS | Cópia verificada localmente | [Arquivo](../alien_vision/av_performance.py) | Montagem, permissões, espaço e suporte a ligações | Sistema de ficheiros remoto por testar | Simular e verificar a cópia sem substituir nem remover a origem | Interromper a montagem numa réplica, verificar conflitos, hash e reprodução restaurada | 0.1.104 |
| Importação, exportação e recuperação | Ensaio sintético | [Migração](../alien_vision/av_migration.py) e instalador | Chave do utilizador, base de dados e cópia íntegra | Pacote portátil cobre apenas a lista de configuração admitida | Testar restauro completo em destino vazio e reversão isolada | Confirmar configuração, preferências, eventos, vídeos e versão anterior saudável | 0.1.104 |
| Gateway | Serviços alcançáveis | Estado do Gateway | Sessão e permissões | Acesso autenticado completo por comprovar | Verificar caminhos relativos e autorização | Entrar pelo Gateway e abrir evento, imagem e vídeo sem abrir portas | 0.1.104 |
| Update Center | Publicação verificada | [Processo de release](../.github/workflows/alien-vision-linux-release.yml) | Ambiente protegido, antecessor e cópia | Restauro no destino por provar | Validar assinatura, preparação, aplicação e reversão em réplica | Rejeitar pacote inválido e recuperar a versão anterior mantendo os dados | Cada versão |
| HAOS ARM64 | Sem validação | Compilações AMD64 | Imagem e dispositivo ARM64 | Sem prova de compatibilidade | Manter a variante separada | Compilar e executar em ARM64 antes de anunciar suporte | A definir |

## Object Intelligence 0.1.104 — primeira integração

Veículos e Objetos apresentam a análise NEXO CLASSIFY no detalhe do evento terminado, com fotografia disponível e categoria suportada pelo motor. O botão consulta apenas os agentes LAN já registados e apresenta modelos da mesma categoria; não é necessário descarregar/importar ficheiros. O recorte nativo é apresentado antes de qualquer envio; é obrigatório confirmar que não contém pessoas e autorizar o envio pela rede local. Não há novos endpoints privilegiados, envio automático, gravação de uma classificação experimental, nem alteração do evento original. Um resultado inconclusivo continua inconclusivo; o resultado candidato fica associado ao ID da ocorrência aberta apenas durante a sessão. A API nativa continua a fornecer a categoria original, fotografia, vídeo, classificação existente e velocidade quando disponível. Testes de browser verificam autorização, seleção do modelo, ausência de envio automático, recorte, ID, ausência de persistência e recusa de acesso; smoke HTTPS verifica o painel empacotado e a autorização do POST. Nenhuma imagem real é enviada pelos testes.

Estado observado em 20 de dezembro: NEXO operacional, 7 modelos, 5 treinados, 43 exemplos, 12 exemplos em falta para o mínimo dos restantes, zero testes independentes. Estes números são uma observação do sistema real, não métricas de precisão do produto. A próxima etapa exige imagens independentes autorizadas, validação por classe e rejeição de desconhecidos, aprovação de critérios de aceitação e só então eventual associação automática persistente. O reconhecimento facial, calibração física, receção de cada evento Sentinel, HomeNAS e Gateway ainda precisam dos respetivos ensaios reais.

## Recuperação 0.1.103

O instalador local 0.1.101/0.1.102 gerava uma configuração de teste diferente da usada pelo CI. O teste de calibração exige car, min_area 5000 e threshold 0.8; a configuração local omitia esses valores. A recuperação parte de 0.1.100, preserva todas as alterações de aplicação das duas versões seguintes e usa um único ficheiro tests/fixtures/av-linux-smoke.yaml no CI e no Dell. O instalador e o CI são verificados por teste de regressão antes da publicação. Após a verificação de todos os assets assinados, 0.1.101 e 0.1.102 deixam de ser oferecidas no canal estável, mantendo tags e assets originais. A recuperação destina-se exclusivamente ao predecessor 0.1.100. Não equivale à conclusão de Object Intelligence; a integração automática e os testes independentes continuam pendentes.

## Entrega incremental 0.1.102

- Todas as traduções instaladas do reinício recebem a marca ALIEN VISION. Atualização do namespace dos módulos JavaScript nativos, fallback de texto compilado e mapa de rótulos antigos; licenças e identificadores técnicos preservados.
- Veículos e Objetos: estado atual por câmara, classes seguidas, FPS de entrada/processamento/deteção e contadores de interrupções. Estatísticas antigas ou ausentes não são apresentadas como falha atual. Atalho para eventos e configuração da câmara existente.
- Verificar passagem: abrir o leitor de histórico original na câmara e instante pesquisados, quando existe gravação, mesmo sem evento. Reprodução continua manual.
- Não se alteram limiares, classes, zonas nem firmware de câmaras. A precisão, deteções perdidas, retoma Lavandaria e receção Sentinel exigem evidência real adicional. Não se considera Detection Engine finalizado.

## Como localizar uma passagem perdida

1. Anotar hora, fuso, câmara e intervalo visível. Confirmar vídeo, entrada e processamento. Zero FPS de deteção pode ocorrer sem movimento.
2. Verificar resolução de deteção, máscaras, mapa de classes, área e limiares. Comparar a estabilidade da trajetória antes de alterar uma regra.
3. Distinguir zonas de Review, fotografias e MQTT. Consultar os eventos nativos, a ligação pelo ID ao Review e a cobertura de gravação. Uma gravação pode existir sem evento.
4. Comparar o ID com a mensagem MQTT e o registo Sentinel enquanto ambos estão disponíveis. Confirmar mapeamento, estado de falso positivo, classe, hora e retenção.
5. Abrir o mesmo ID na galeria. Tratar resultados em falta como desconhecidos e falhas de autorização como indisponibilidade. Guardar os dados da casa exclusivamente no registo privado.

## Registo e critério de saída

O [histórico do PR #28](https://github.com/DanBar1971/alien-vision/pull/28/commits) identifica cada revisão e o instalador correspondente. A [primeira execução](https://github.com/DanBar1971/alien-vision/actions/runs/50604813053) detetou uma zona com uma classe que a câmara sintética não seguia. A [segunda](https://github.com/DanBar1971/alien-vision/actions/runs/50605472561) mostrou uma leitura desatualizada após a escrita. A [terceira](https://github.com/DanBar1971/alien-vision/actions/runs/50606090593) confirmou a zona da câmara desativada no disco e pela API, com leitura atualizada através do proxy. Repetir na revisão final. A verificação separada da descrição do PR apresentou falha de arranque. A conferência local das regras fica registada em separado.

A versão 1.0 requer passagens reais com evento, imagem e vídeo, validação independente dos classificadores, MQTT e NEXO confirmados, navegação simples, recuperação e reversão demonstradas, ausência de regressões e aceitação física pelo responsável. Manter as licenças e os nomes técnicos de compatibilidade.

[Guia de utilização](ALIEN-VISION-USER-GUIDE.md) · [ALIEN UPDATE CENTER](ALIEN-UPDATE-CENTER.md) · [Publicação Linux](ALIEN-LINUX-AUTOMATIC-RELEASES.md)
