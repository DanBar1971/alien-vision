# ALIEN VISION — Guia de utilização

## Definições

Interface: preferências de visualização e monitor. Configuração global: valores comuns e perfis. Câmaras: lista, adição, configuração e diagnóstico por câmara. IA: motores e bibliotecas. Sistema: streams, rede, MQTT e serviços. Integrações: NEXO e ligações externas. Utilizadores: contas e permissões. Notificações: configuração global. Manutenção: desempenho e Update Center.

## Adicionar câmaras

Em Definições → Câmaras → Adicionar câmara, usa a descoberta ou o teste manual de vídeo. Para RTSP/ONVIF, usa a opção manual. Para TP-Link/Tapo Direct, testa o vídeo, escolhe Adicionar câmara e valida a credencial. Câmaras a bateria devem usar preferencialmente vídeo a pedido. Os testes não ativam gravação nem deteção. Um stream válido não confirma PTZ, áudio ou outros controlos.

## Atualizar

Em Manutenção → ALIEN UPDATE CENTER, procura uma release estável e assinada. Confirma a versão candidata e a integridade antes de instalar. A troca do serviço pode interromper temporariamente o vídeo e a gravação. Não substituas a chave de confiança por uma chave desconhecida.

## Motor de vídeo

ALIEN VISION utiliza atualmente Frigate como motor de vídeo e deteção, go2rtc e FFmpeg. Os créditos e as licenças de terceiros permanecem aplicáveis. Para detalhes técnicos específicos do motor, consulta [a documentação upstream do Frigate](https://docs.frigate.video/).

[Instalação e atualizações](ALIEN-UPDATE-CENTER.md) · [Publicação Linux](ALIEN-LINUX-AUTOMATIC-RELEASES.md)
