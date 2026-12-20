# ALIEN VISION · Roteiro para a versão 1.0

Revisão de 20 de dezembro de 2026. A [0.1.100](https://github.com/DanBar1971/alien-vision/releases/tag/av-linux-v0.1.100) foi publicada pelo [processo protegido](https://github.com/DanBar1971/alien-vision/actions/runs/50603190298). A entrega seguinte está no [PR #28](https://github.com/DanBar1971/alien-vision/pull/28). As versões posteriores na matriz são metas de planeamento. Cada uma depende dos testes indicados.

O percurso diário começa nas câmaras e termina no evento original. Veículos, Objetos e Faces consultam os resultados existentes. A falta de uma leitura de matrícula, de classificação ou de velocidade nunca deve ocultar uma passagem. As experiências com outros detetores ficam separadas do NVR permanente.

## Estados da entrega

| Versão | Código | Testes | Compilação | Publicação assinada | Instalação no Dell | Validação no Dell |
| --- | --- | --- | --- | --- | --- | --- |
| 0.1.99 | Integrado | Ensaios de galeria | AMD64 | [Publicada](https://github.com/DanBar1971/alien-vision/releases/tag/av-linux-v0.1.99) | Por confirmar | Pendente |
| 0.1.100 | [#27](https://github.com/DanBar1971/alien-vision/pull/27) integrado | Release e galeria aprovadas | Linux e HAOS AMD64, 23 camadas por imagem | Três ficheiros verificados | Por confirmar | Pendente |
| 0.1.101 | #28 integrado | Testes aprovados | Linux e HAOS AMD64 | [Publicada](https://github.com/DanBar1971/alien-vision/releases/tag/av-linux-v0.1.101) | Por confirmar | Pendente |
| 0.1.102 | Candidato em desenvolvimento | A executar | A verificar | Pendente | Pendente | Pendente |

A versão 0.18.3 identifica o motor Frigate. A versão do produto deve ser lida no ALIEN UPDATE CENTER. O instalador fixa o código de origem e o antecessor. Preservar autenticação, assinatura, SHA-256, cópia anterior à aplicação, reversão e limite de 100 camadas. Testar com dados sintéticos e rede isolada. Qualquer instalação, reinício ou intervenção física exige autorização prévia.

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
