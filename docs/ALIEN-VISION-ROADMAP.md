# ALIEN VISION — Roadmap funcional e critérios de aceitação

Auditoria de 20/12/2026. Base de produção analisada: 0.1.99. Este documento consolida o plano anterior, os pedidos de utilização e as verificações de código e diagnósticos; não é uma certificação de todas as funcionalidades. A versão exata instalada no Dell deve ser confirmada no Update Center (a versão 0.18.3 reportada pelo motor não é a versão do produto).

## Regra de produto

Câmaras → eventos reais → Veículos / Objetos / Faces → informação e vídeo. Não adicionar novos laboratórios enquanto a deteção permanente, o enriquecimento e a navegação não estiverem validados. Um evento sem matrícula ou velocidade deve continuar visível. Não inventar resultados. Não confundir compilação, teste sintético, instalação e validação no local.

## Estado

| Área | Estado | Evidência / limite |
| --- | --- | --- |
| Produto e navegação | Em correção | 0.1.99 mantém traduções e textos visíveis da marca upstream; candidato 0.1.100 corrige valores de interface, menu, diálogo e cache. Preservar licença e compatibilidade. |
| Update Center Linux | Implementado / publicado | 0.1.99 tem release assinada; pipeline com builds AMD64 Linux e HAOS e rollback. Confirmar instalação no Dell. |
| Câmaras, gravações, Review, Explore | Implementado | Diagnóstico atual: seis de sete entradas com FPS positivo, Lavandaria 0 FPS na amostra. Confirmar recuperação e reprodução contínua. |
| Monitor Mode, histórico de vídeo | Implementado | Leitor de segmentos originais e H.264 compatível; validar playback e navegação real. |
| Veículos e Objetos | Implementado em 0.1.99 / validação real pendente | API, imagens e MP4 testados em NVR isolado com dados sintéticos; galerias mostram eventos existentes, sem criar novas deteções. |
| Deteção permanente | Prioridade P0 | Coral TPU ativo. Camera-Norte: classe truck ausente, car min_area=5000, threshold=.8. Não prova a causa de uma passagem perdida. Validar com vídeo de referência, comparar filtros e preservar gravação. |
| OCR de matrículas | Parcial | LPR nativo ativo; motor NEXO disponível, encaminhamento desativado. Biblioteca NEXO tem histórico limitado a candidatos de carros, 24 h. Unificar leituras por evento, distinguir candidata de confirmada. |
| Velocidade | Parcial | Speed Tracker offline, campos nativos de velocidade no evento. Nenhuma das sete câmaras tem zona de velocidade calibrada. Calibrar uma câmara fixa com medições reais, guardar perfil e testar passagens. |
| Classificação personalizada | Parcial | Zero modelos personalizados configurados no NVR; NEXO tem cinco de sete treinados, 43 exemplos, zero testes independentes. Integrar classificação automática apenas após avaliação independente e rejeição de desconhecidos. |
| Reconhecimento facial existente | Parcial | Reconhecimento nativo ativo; NEXO anuncia motor instalado mas face não pronta. HD/fallback requer teste real, distinguir rosto não localizado de reconhecimento inconclusivo. Manter autorizações. |
| RF-DETR / Intel / Neural | Experimental | Modelos e benchmark implementados; não são detetor permanente. Validar desempenho e precisão, não criar outro LAB. |
| MQTT e NEXO | Operacional na amostra / cadeia por validar | NEXO live, MQTT ligado e subscrito; GPU Intel 3,66% nos stats do motor. Confirmar publicação MQTT e apresentação final no HIVE. Contadores Sentinel 24 h: 382 pessoas, 0 veículos, 0 animais; não equivalem necessariamente aos totais do NVR. |
| OSD e Home Assistant | Implementado / teste de campo | OSD web e RTSP adicional, associação HA, cartões e controlos; validar Norte/Sul e recuperação das restantes câmaras. |
| PTZ, rondas, áudio bidirecional, Tuya/Tapo/Xiaomi | Parcial | UI e controlos dependentes das capacidades dos modelos; testar hardware, sem presumir suporte por stream válido. |
| Migração, NAS e arquivo | Implementado em parte / validar | Importação/exportação cifrada, configuração e preferências; confirmar backup e restauro efetivo, retenção e arquivo HomeNAS. Não presumir migração de todos os dados históricos. |
| Gateway remoto / HAOS ARM64 | Por validar | Não inferir funcionamento remoto ou compatibilidade ARM64 de um build AMD64. |

## Ordem de execução

1. P0: branding e regressão de reinício, sem alterar API, MQTT ou licença.
2. P0: recuperar a câmara Lavandaria se a falha persistir; teste real de passagens Norte e Sul com classes, filtros, zonas, evento, foto e vídeo.
3. P1: Veículos e Objetos — filtros, pesquisa e detalhe, reprodução, atualização e ausência de informação explícita.
4. P1: velocidade nativa por câmara fixa e matrícula no mesmo evento; melhorar biblioteca e retenção.
5. P1: validação independente dos modelos e integração de resultados com evento existente; não enviar imagens a serviços externos sem autorização.
6. P2: validar reconhecimento facial existente, MQTT ponta a ponta, OSD, controlos físicos, áudio, gateway e restauro NAS.

## Critério de conclusão

Uma passagem real gera um evento com vídeo/fotografia; aparece no menu correto sem intervenção manual. Matrícula, tipo e velocidade são apresentados apenas quando medidos ou classificados, com origem e incerteza. Testes no Dell e confirmação de Daniel fecham a tarefa. Cada versão deve passar testes, build, assinatura e rollback; não instalar remotamente sem autorização.

## Referências técnicas

- [Guia de utilização](ALIEN-VISION-USER-GUIDE.md)
- [Código dos eventos](../alien_vision/alien-vision-events.html)
- [Encaminhamento OCR](../alien_vision/av_dispatch.py) e [biblioteca](../alien_vision/av_plates.py)
- [Classificação manual](../alien_vision/av_objects.py) e [Speed Tracker offline](../alien_vision/av_speed_lab.py)
- [Publicação assinada](../.github/workflows/alien-vision-linux-release.yml)
- [Release 0.1.99](https://github.com/DanBar1971/alien-vision/releases/tag/av-linux-v0.1.99)
