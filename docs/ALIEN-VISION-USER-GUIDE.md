# ALIEN VISION — Guia de utilização

## Definições

Interface: preferências de visualização e monitor. Configuração global: valores comuns e perfis. Câmaras: lista, adição, configuração e diagnóstico por câmara. IA: motores e bibliotecas. Sistema: streams, rede, MQTT e serviços. Integrações: NEXO e ligações externas. Utilizadores: contas e permissões. Notificações: configuração global. Manutenção: desempenho e Update Center.

## Adicionar câmaras

Em Definições → Câmaras → Adicionar câmara, usa a descoberta ou o teste manual de vídeo. Para RTSP/ONVIF, usa a opção manual. Para TP-Link/Tapo Direct, testa o vídeo, escolhe Adicionar câmara e valida a credencial. Câmaras a bateria devem usar preferencialmente vídeo a pedido. Os testes não ativam gravação nem deteção. Um stream válido não confirma PTZ, áudio ou outros controlos.

## Encontrar uma passagem

Os menus **Veículos** e **Objetos** existem desde a versão 0.1.99. As opções de diagnóstico, confirmação de leituras e calibração descritas a seguir fazem parte da proposta 0.1.101. Confirma a versão no ALIEN UPDATE CENTER.

1. Abre a galeria, escolhe a câmara e o período. A primeira página atualiza-se a cada 30 segundos quando está visível e sem pormenores ou diagnóstico abertos. A pesquisa por texto, nome ou matrícula atua sobre a página atual.
2. Escolhe um evento para ver a imagem, hora, câmara, confiança e informação disponível. Se existir vídeo, reproduz o excerto original. Se o navegador não suportar o formato, usa a ligação ao evento ou descarrega o excerto.
3. Se a passagem não aparecer, abre **Verificar uma passagem**. Introduz a data e hora local do dispositivo. A consulta inclui os 60 segundos antes e depois, com até 100 eventos e 100 segmentos de Review. A consulta por hora ignora o período e a categoria selecionados.

O resultado distingue um segmento gravado naquele instante de um evento iniciado na janela. Quando houver uma ligação por identificador, abre o evento pelo botão. Uma resposta indisponível, uma página cheia ou a retenção expirada limitam a conclusão. Os FPS, classes, filtros e zonas apresentados são atuais. Para uma ocorrência antiga, guarda o horário e compara com o registo da altura.

Se os FPS de entrada estiverem a zero numa câmara ativa, verifica a origem de vídeo. Com entrada normal e sem deteções, verifica movimento, resolução de deteção, máscaras, área e mapa de classes. Alguns modelos juntam automóveis e carrinhas em `car`. Confirma a classe antes de mudar os filtros.

## Rever uma matrícula

A galeria mostra o evento mesmo sem leitura. O reconhecimento nativo e o OCR NEXO são identificados separadamente. Se discordarem, confere as duas leituras na fotografia. Encontrar uma matrícula na biblioteca só fornece o nome associado.

Em **Definições → IA → Biblioteca de matrículas**, usa **Confirmar leitura** no histórico do OCR NEXO para registar a tua conferência daquela passagem. Podes usar **Retirar confirmação**. Uma confirmação não prolonga a retenção do candidato nem altera a matrícula guardada no NVR. O encaminhamento exige autorização e configuração próprias e não é ativado por estas operações.

## Analisar um vídeo ou imagem no Linux

1. Abre **Definições → IA → Analisar vídeo e calibrar velocidade**. Captura uma imagem de uma câmara ou seleciona um MP4 até 24 MiB.
2. Mantém **Vídeo completo** ou escolhe um intervalo em segundos. O início é incluído e o fim é excluído. Carrega em **Analisar**.
3. Consulta o resultado e verifica a primeira e última imagens analisadas, a taxa e a cobertura. As caixas assinalam candidatos. O mesmo veículo pode receber vários identificadores de seguimento.

O limite de 300 imagens distribui-se pelo período escolhido. Num vídeo longo, a taxa efetiva pode baixar. Para observar melhor uma passagem rápida ou se o tempo se esgotar, seleciona um intervalo curto que inclua a entrada e a saída. Uma lacuna relevante ou uma taxa planeada inferior a duas imagens por segundo impede a estimativa de velocidade. Os tempos do relatório referem-se ao início do vídeo original.

Os modelos, a taxa e a confiança estão nas opções avançadas. Os ensaios de desempenho, deteção em direto e testes faciais encontram-se em **Ferramentas técnicas**. A análise pontual não altera as classes nem o detetor permanente.

## Calibrar uma câmara fixa

Uma medição depende de uma vista imóvel, sem alteração de zoom, e de distâncias reais no mesmo plano da estrada. Usa as unidades métricas do NVR. Uma câmara com ronda, seguimento automático ou perfil de movimento incompatível não deve ser usada.

1. Em **Câmaras → Geral**, escolhe a câmara e confirma o **Tipo físico** como **Fixa** se corresponder ao equipamento. Verifica as definições de PTZ e rondas.
2. Em **Analisar vídeo e calibrar velocidade**, captura uma imagem atual da mesma câmara. Em **Velocidade e sentido de passagem**, usa **Usar imagem da câmara**.
3. Marca os cantos de um retângulo medido no solo. Os pontos 1 e 2 atravessam a largura. Do ponto 2 para o 3 mede o comprimento ao longo da estrada. O ponto 4 fecha o lado oposto. Numa imagem com duas vistas, mantém os quatro pontos numa única vista.
4. Introduz a largura e o comprimento em metros. Confirma as medições e a imobilidade. Só depois de escolheres **Guardar zona nesta câmara** e confirmares é que o VISION pede ao NVR para criar ou atualizar a zona de velocidade dessa câmara.
5. Verifica a mensagem de releitura da zona. Se houver erro depois do envio, consulta a zona antes de repetir. Uma zona existente em conflito ou um perfil ativo exige revisão. Valida novas passagens nos dois sentidos com uma referência independente.

A marcação num MP4 serve apenas para testar esse vídeo. Os pontos azuis indicam o centro da base dos veículos seguidos. Se ficarem fora da área, revê a vista, o intervalo e os limites medidos. Se a trajetória for demasiado curta, usa um intervalo mais pequeno. A direção é relativa à imagem. A velocidade é uma estimativa sem certificação. Se a posição da câmara mudar, deixa de usar a calibração e repete a medição.

## Validar classes no NEXO

Em **Definições → IA → NEXO CLASSIFY**, consulta os exemplos em falta, acertos internos e testes independentes. Um teste avulso devolve uma classe candidata ou um resultado inconclusivo. Para registar uma validação, usa o NEXO com fotografias autorizadas que não tenham entrado no treino. Indica a classe correta e inclui objetos desconhecidos. Verifica os erros por classe e as aceitações indevidas. Os testes manuais não criam duplicados na galeria nem ativam o envio de imagens.

## Atualizar

Em Manutenção → ALIEN UPDATE CENTER, procura uma release estável e assinada. Confirma a versão candidata e a integridade antes de instalar. A troca do serviço pode interromper temporariamente o vídeo e a gravação. Não substituas a chave de confiança por uma chave desconhecida.

## Motor de vídeo

ALIEN VISION utiliza atualmente Frigate como motor de vídeo e deteção, go2rtc e FFmpeg. Os créditos e as licenças de terceiros permanecem aplicáveis. Para detalhes técnicos específicos do motor, consulta [a documentação upstream do Frigate](https://docs.frigate.video/).

[Instalação e atualizações](ALIEN-UPDATE-CENTER.md) · [Publicação Linux](ALIEN-LINUX-AUTOMATIC-RELEASES.md)


## CLASSIFY — preparar um plano de referências públicas

No painel **Modelos de objetos**, abre **Preparar referências públicas · verificar plano**. O seletor recebe apenas um manifesto JSON local (até 256 KiB e 200 exemplos); funciona mesmo sem NEXO registado. Não descarrega ficheiros, não importa exemplos, não altera os modelos e não envia o manifesto ao servidor.

O manifesto descreve **um modelo** de categoria car, truck, motorcycle, bicycle, dog, cat, bird, package ou other. Campos obrigatórios de cada exemplo: label (classe verdadeira verificada; null apenas para um desconhecido de validação), split (train ou validation), source_page, file_url (ficheiro original do Wikimedia Commons correspondente à página File:), author, license, license_url, sha256 (64 hexadecimais minúsculos), group (mesmo objeto/sessão/origem), reviewed (true após revisão humana), contains_people e readable_plate (false), reviewed_on (data ISO da revisão).

Exemplo exclusivamente sintético de formato, **não é uma referência real, nem prova de licença ou hash**:

```json
{
  "version": 1,
  "model": "Tipos de veículos",
  "category": "car",
  "examples": [
    {
      "label": "furgão",
      "split": "train",
      "source_page": "https://commons.wikimedia.org/wiki/File:Synthetic_example.jpg",
      "file_url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Synthetic_example.jpg",
      "author": "Autor fictício",
      "license": "CC-BY-4.0",
      "license_url": "https://creativecommons.org/licenses/by/4.0/",
      "sha256": "0000000000000000000000000000000000000000000000000000000000000000",
      "group": "objeto-sessao-001",
      "reviewed": true,
      "contains_people": false,
      "readable_plate": false,
      "reviewed_on": "2025-01-01"
    }
  ]
}
```

O verificador aceita nesta fase apenas os identificadores CC0-1.0, CC-BY-4.0 e CC-BY-SA-4.0 com o URL de licença correspondente. É uma lista conservadora de formatos admitidos, não uma verificação jurídica. Consulta a página de cada ficheiro, confirma a autoria e a licença aplicável, as obrigações de atribuição e de partilha quando aplicáveis, e calcula o hash sobre os bytes reais. Não declares que houve revisão se não a efetuaste. Não uses imagens de pessoas, rostos ou matrículas legíveis.

São rejeitados hashes, páginas ou URLs repetidos e grupos declarados em ambos os conjuntos. Os avisos indicam classes sem cobertura em treino e validação, ou falta de desconhecidos. O verificador não compara visualmente fotografias: objetos repetidos com proveniência diferente ou quase duplicados podem escapar. A independência dos conjuntos tem de ser confirmada antes de treino. Uma estrutura válida não significa que o modelo esteja pronto. O importador de manifestos e a execução supervisionada no NEXO são etapas futuras.

**Conferência local dos ficheiros:** após aceitar a estrutura do manifesto, seleciona os ficheiros originais já obtidos legalmente. O browser calcula SHA-256 através de Web Crypto num contexto seguro, sem transferir dados. Limites: 200 ficheiros, 15 MiB por ficheiro e 256 MiB no lote. Compara os bytes com os hashes declarados; distingue correspondentes por treino/validação, referências em falta, ficheiros inesperados e duplicados no lote. Mudar o manifesto invalida a conferência anterior. O resultado não autentica a origem, licença, autoria, conteúdo visual, tipo de imagem ou independência dos objetos. Não importa nem treina. Testes usam exclusivamente bytes sintéticos; integração com NEXO requer autorização e implementação próprias.
