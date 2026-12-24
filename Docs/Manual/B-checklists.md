# Apêndice B — Checklists por etapa

Uma lista por capítulo, com o número do capítulo: a B.9 é a da UV, o Capítulo 9. Cada item é uma pergunta de sim ou não, e só vale com a evidência à mão. Itens marcados com **(rota P)** servem só ao equipamento de jogador.

**O que bloqueia:** o defeito visível na vista inteira, no enquadramento do jogo, ou o que quebra a etapa seguinte. O que só aparece em close vira nota, e a etapa avança (Capítulo 19).

**Três decisões, nenhuma herda da outra:** a checagem técnica passou; quem produziu ou o revisor olhou e aprovou; o dono aceitou.

## B.2 Antes de começar uma criatura

- [ ] O dono respondeu se o equipamento é separado do corpo ou se o modelo é uma peça só, e a rota (C ou P) foi escolhida por essa resposta.
- [ ] Itens de mão, selas e arreios estão listados como peças separadas; cabelo em cards ou groom está fora da geração.
- [ ] A criatura foi iniciada no controlador de produção, com a receita do arquétipo, antes de qualquer geração.
- [ ] O contrato registra altura, classe de tamanho, orçamento de triângulos, texture sets e as contagens que valem: dedos, chifres, tiras, apêndices.
- [ ] O contrato diz o que é cabelo, olho, dente e unha, e se cada um é peça separada ou parte da malha.
- [ ] Só a anatomia visível foi pedida; nenhum corpo oculto será construído.
- [ ] Pelo e penas foram decididos por região e escritos em `Docs/hair.json`, quando a criatura tem.
- [ ] A base rigada foi escolhida quando a rota precisa dela, e a licença serve para cada loja onde o asset será vendido **(rota P)**.
- [ ] Documentos na pasta `Docs/` da criatura e rascunhos no `Temp/` dela.
- [ ] O pacote anterior está terminado: nenhuma outra criatura ficou aberta pela metade.

## B.3 Conceito e referências

- [ ] Itens de mão, selas e arreios têm referência própria.
- [ ] O canônico segue o padrão de imagem do projeto; imagem externa foi refeita nesse padrão e o original está guardado.
- [ ] O pacote tem o canônico e as vistas de descanso (frente, costas, esquerda, direita), mais as mesmas quatro em clay para o gerador.
- [ ] Cada vista tem uma geração e no máximo uma correção, e foi conferida contra o pedido e as vizinhas.
- [ ] Os perfis são verdadeiros, nada foi espelhado, e vistas opostas mostram lados opostos da mão.
- [ ] As mãos estão abertas, com fundo entre todos os dedos.
- [ ] Caudas, asas, tentáculos e corpos de serpente estão retos e abertos, com fundo entre vizinhos.
- [ ] Nenhuma vista de geração mostra cabelo realista, item de mão, sela, brilho ou partícula.
- [ ] Humanoide com base rigada: cada vista nasceu do render da base com o esqueleto, e a sobreposição guardada não tem braço, punho, palma, cabeça ou pé fora da base.
- [ ] O contrato registra altura com ponto de medida, contagens, anatomia visível com margens, classe de tamanho, peças separadas e escolha de cabelo.
- [ ] Equipamento dividido por slot, sem acoplador no cinto, e cada roupa mostra uma construção só, lisa e com bordas fechadas **(rota P)**.
- [ ] Cada par foi preparado com os dois lados nas posições da A-pose **(rota P)**.
- [ ] Capa ou manto tem duas fontes: peça de ombro com a fixação e painel na inclinação de uso **(rota P)**.
- [ ] O dono aprovou as imagens, e o controlador de produção registrou o pacote.
- [ ] O esboço (`Pre-high`) está no UzCatalog, no tamanho real, e levou no máximo 15 minutos.

## B.4 Base rigada e pose de descanso

- [ ] A necessidade de base foi decidida pela tabela do capítulo: equipamento de jogador usa o corpo-base comum.
- [ ] Criatura sem base: a pose de descanso, a altura e as contagens estão no contrato.
- [ ] Corpo, roupas e partes duras serão construídos nessa pose; a pose do conceito fica para o rig.
- [ ] A A-pose tem braços baixos, dedos separados e cotovelos e joelhos levemente dobrados.
- [ ] A licença da base foi conferida contra cada loja de destino e registrada.
- [ ] O recibo de bind está aprovado: raiz na origem, centímetros, coordenadas das juntas.
- [ ] As juntas centrais foram medidas contra a malha real.
- [ ] Olhos e dentes da base saem como malhas separadas.
- [ ] Os ajustes de proporção da base não mudaram a topologia.
- [ ] As cinco vistas da base e as duas cópias com os ossos existiam antes das vistas em A-pose.
- [ ] O FBX, o recibo e os renders estão salvos na pasta da base.

## B.5 Geração do high

- [ ] As imagens enviadas passaram na conferência: proporções com menos de 4% de diferença entre vistas, mãos abertas, apêndices retos, roupa lisa, sem cabelo realista.
- [ ] As quatro vistas em clay têm o contorno das vistas aprovadas, e esquerda e direita são as da criatura.
- [ ] A geração é do personagem inteiro, sem limite de triângulos, no Direct3D-V3; o TRELLIS.2 e, por último, o Meshy só entraram porque o anterior não bastou.
- [ ] Nada pesado rodou ao lado da geração local.
- [ ] No Meshy: o dono soube dos créditos antes, a rede e o saldo foram confirmados, e nenhum envio de resultado incerto foi repetido.
- [ ] As prévias foram comparadas com as referências antes da importação.
- [ ] A altura do contrato foi aplicada, e os originais densos estão preservados.
- [ ] As contagens do high batem com o contrato: dedos em mão humana, dedos dos pés, chifres, tiras, apêndices.
- [ ] G1: um revisor comparou o clay com as referências na vista inteira, sem parte faltando, sobrando, fundida ou furada.
- [ ] Rosto, olhos, furos das orelhas, mãos e cascos foram olhados de perto.
- [ ] Cada olho é uma esfera separada, encaixada na órbita, na mesma altura e no mesmo tamanho do par, sem pele por cima.
- [ ] O high está na pose de descanso das vistas.
- [ ] As notas cosméticas de close foram registradas e não bloquearam.
- [ ] Houve no máximo uma regeneração, com a causa registrada; defeito pequeno foi cortado por script.
- [ ] A roupa foi gerada uma vez na A-pose da base, sem corpo dentro; só peças que cobrem as outras e itens de mão têm geração própria **(rota P)**.
- [ ] O par voltou com um componente por lado e caixas coerentes **(rota P)**.
- [ ] Cada peça separada foi medida nos três eixos, e a profundidade da roupa é plausível para o corpo **(rota P)**.

## B.6 Materiais por região: o ID no high

- [ ] O contrato de features foi escrito da referência: cada friso, tira, rebite, punho, gola, fivela, sola, grafismo do rosto e par esquerdo/direito tem material e faces no high, ou o veredito de geometria ausente ou oculta.
- [ ] As vistas de ID (frente, costas, esquerda, direita e três quartos) têm a mesma silhueta do high, uma cor chapada por material e a legenda gravada junto.
- [ ] O cabelo só está na legenda se for esculpido e fixo.
- [ ] O render com uma cor aleatória por região mostra frisos, placas e rebites separados.
- [ ] Cada região física tem um material só, confirmado na referência, não apenas no voto das vistas.
- [ ] Nenhuma suavização, preenchimento ou limpeza de rótulo cruzou uma dobra.
- [ ] Toda feição com menos de 8 px em 4K veio de uma lista de faces.
- [ ] Cada correção tem lista própria, com rótulo antigo e novo, e a prova de que nenhuma face fora dela mudou.
- [ ] O contorno de cada feição nomeada está a até 2 texels do revisado em 95% dos pontos e a até 4 no pior.
- [ ] Nenhum friso está partido, nenhuma peça de metal sumiu e nenhum pedaço solto sobrou fora da lista de exceções.
- [ ] Peças finas na frente de outra superfície (costelas, garras, tiras) têm rótulo explícito.
- [ ] A área de cada rótulo foi comparada entre os dois lados das feições simétricas.
- [ ] O ID iluminado foi olhado de frente, de costas e em três quartos, ao lado da referência.
- [ ] O high rotulado foi exportado com nome novo, e o que não foi medido está marcado como pendente.
- [ ] Depois do bake, as manchas pequenas do ID foram listadas, e cada uma foi corrigida no high ou aceita.

## B.7 Montagem e encaixe

- [ ] Cada peça está em escala real, medida em metros com a matriz do objeto aplicada, e bate com a régua do crânio na referência.
- [ ] A montagem começou de uma cena vazia, com a referência calibrada, e está na A-pose da base; cabeça e mãos ficam onde a base as tem **(rota P)**.
- [ ] Toda peça é a fonte original sob uma posição, uma rotação e uma escala uniforme; sem deformador, chave de forma, simulação ou escala por eixo.
- [ ] O portão de encaixe rígido passou em cada peça, com uma transformação por lado nos pares e cópias idênticas nas peças repetidas.
- [ ] As peças entraram uma por vez, cada uma com a posição registrada, e foram julgadas de frente, de lado, em três quartos e em close de cada contato.
- [ ] A mão do corpo-base só se moveu por translação até o punho; a mão gerada tem o antebraço dentro do tubo da manga, sem encostar no tecido **(rota P)**.
- [ ] Nenhuma peça foi afastada do seu marco para fugir de um choque.
- [ ] A geometria coberta foi cortada só em cópia derivada, com mapa de índices e margem sob a borda; pescoço, punhos, barra e fendas continuam abertos.
- [ ] Itens de mão têm a origem no centro da empunhadura e itens de cabeça, no centro da faixa que assenta na cabeça, no tamanho equipado.
- [ ] A revisão usou pranchas com a referência ao lado, leu todos os closes e pediu correções em metros e graus.
- [ ] Uma assimetria ou um vão só foi chamado de defeito depois de conferido na referência.
- [ ] Todas as peças foram auditadas juntas, uma cor chapada por peça, sem cruzamento visível, corte antigo ou borda exposta.
- [ ] Toda correção decidida desde a última montagem está numa fonte registrada, não num rascunho.
- [ ] A montagem completa está salva, renderizada nas vistas padrão e aceita antes de qualquer low, UV, bake ou pintura **(rota P)**.

## B.8 Low poly

- [ ] A classe da criatura ou da peça está no contrato, e o low está dentro da faixa de triângulos dela.
- [ ] Dedos, dedos dos pés, chifres e tiras têm a mesma contagem no high e no low, e nenhum corte por altura tem menos seções no low.
- [ ] Silhueta, camadas, aberturas e espessura estão preservadas em frente, costas, lados, três quartos e closes.
- [ ] Nenhuma abertura verdadeira foi fechada para facilitar a UV.
- [ ] Cinto, fivela e tiras foram medidos e reconstruídos, não reduzidos de um sólido fundido.
- [ ] Roupa em camadas veio da superfície inteira, sem corte de camada escondida e sem camadas que se cruzam **(rota P)**.
- [ ] Cada face do low tem o material e a região do high.
- [ ] A distância foi medida do low ao high e do high ao low, com p50, p95, p99 e máximo registrados, e o p95 não passa de 5 mm.
- [ ] A checagem de preservação, quando usada, passou com as tolerâncias congeladas.
- [ ] O low não tem auto-interseção visível.
- [ ] Cada LOD passou de novo nas checagens de UV e geometria, e a troca de nível foi olhada no enquadramento do jogo.
- [ ] Depois do bake, o low com normal map é idêntico ou muito próximo do high, no mesmo material, câmera e luz.

## B.9 UV

- [ ] Numa criatura da rota C, cada peça física tem nome no arquivo de peças, e o UzPainter salvou a folha sem nenhuma medida recusada.
- [ ] O low manteve camadas, aberturas e espessura do high e passou no teste de auto-interseção antes do primeiro corte.
- [ ] Cada peça física é um objeto próprio, todas estão numa folha só, dentro de 0 a 1, e a folha é um texture set, sem UDIM.
- [ ] Um segundo set só existe porque o shader é outro.
- [ ] As costuras seguem a construção e as bordas do ID, caem no lado escondido e nenhuma ilha mistura materiais.
- [ ] Superfície com alças abre em uma ilha por componente, com dardos nas pontas.
- [ ] A roupa segue o molde de costura, e a direção do tecido foi conferida **(rota P)**.
- [ ] Sobreposição exata, triângulos invertidos e triângulos sem área são zero, contando faces vizinhas.
- [ ] A anisotropia p90 está em até 1,3, ou no teto fixado no contrato da criatura; distorção acima de 2 só em dobras e tiras estreitas, com o percentual registrado.
- [ ] Todas as ilhas têm a mesma escala, inclusive as minúsculas, salvo as peças com densidade própria declarada, e a densidade foi registrada e comparada com a referência.
- [ ] Há 40 px entre ilhas e 20 px até a borda em 4096, medidos no resultado, e as ilhas foram empacotadas sem girar.
- [ ] O checker de letras foi olhado de frente, costas, lados, por baixo e nas áreas escondidas, com quadrados de 2 cm nas peças finas.
- [ ] A imagem da folha foi comparada com a UV de um modelo profissional AAA equivalente, e cada peça é reconhecível.
- [ ] As assinaturas da malha e da UV estão registradas para o bake.

## B.10 Bake

- [ ] O low está triangulado, e bake e exportação usam a mesma base tangente (MikkTSpace).
- [ ] O bake saiu em 4096 e 16 bits, na resolução do master.
- [ ] O high ativo foi relido antes de cada bake e é o da peça certa.
- [ ] A fração de acertos passou no piso da etapa, foi lida peça por peça, e as piores foram olhadas em junções, laterais e cavidades.
- [ ] As distâncias dos raios, da mais curta para a mais longa, foram ajustadas à espessura da peça; em tecido, o AO entre a casca e o forro foi examinado.
- [ ] Todo `AO = 0` em superfície usada tem diagnóstico: falha refeita, região escondida ou buraco real.
- [ ] O mapa bruto, a cobertura e as contagens de texels marcados e modificados estão guardados.
- [ ] O ID bakeado tem todos os materiais, sem cor trocada, e foi conferido nas peças finas.
- [ ] O low com normal e o high, no mesmo material neutro, câmera e luz, são idênticos ou muito próximos em vista inteira.
- [ ] Artefatos que só aparecem em close estão registrados e não seguraram a etapa.
- [ ] Os cards de cabelo ficaram fora do bake.
- [ ] Nenhuma malha, UV ou triangulação mudou depois do bake; se mudou, bake e máscaras foram refeitos.

## B.11 Pintura PBR

- [ ] Geometria, UV, bake e ID foram aprovados e olhados antes de começar a pintura.
- [ ] A referência foi lida ampliada 4×, e cada característica está listada com escala em mm, cor, lugar e distribuição.
- [ ] A pilha partiu de uma receita já aceita; criatura com carne partiu da receita de carne molhada.
- [ ] Toda máscara de material vem do ID atual, que bate com os rótulos do high; cada texel fora da faixa de borda tem um único dono.
- [ ] Nenhuma borda foi corrigida na folha de UV; toda máscara local tem nome, limite e imagem de antes e depois.
- [ ] Os materiais estão isolados em BaseColor, Height, Normal, Roughness e Metallic.
- [ ] A cor vem de swatches derivados da referência, projetados em 3D, sem ruído genérico como cor.
- [ ] Cada material tem relevo nas três escalas, com cavidades coerentes em Normal, Height e Roughness.
- [ ] AO e cavidade escurecem a cor em camadas próprias, e a peça lê sob luz chapada.
- [ ] Os ajustes de tom mexem só na cor, e nenhum material que deve variar ficou com um valor único.
- [ ] O brilho emissivo só acende texel que enxerga o núcleo e está preto no resto.
- [ ] O Normal não tem texel com azul até 127, e não há vazamento novo nas costuras.
- [ ] O BaseColor sem luz foi revisado antes do PBR, e os dois foram refeitos com os mapas exportados na malha de entrega: frente, costas, lados e closes.
- [ ] O recibo da exportação foi lido, e as exportações em paralelo couberam na memória livre.
- [ ] Os olhos pintados foram olhados de perto: íris, pupila e brilho úmido, os dois vivos.
- [ ] Os materiais novos ou melhorados têm registro em `SmartMaterials/`.
- [ ] Nenhuma falha visível está aberta no enquadramento do jogo, e projeto, mapas e imagens são da mesma rodada.

## B.12 Cabelo: cards e groom

- [ ] O contrato diz se o cabelo é cards, groom ou esculpido fixo, conforme o uso do modelo.
- [ ] Em bicho com pelo ou penas, o contorno é quebrado por eles, a cor vem da pele pintada embaixo e não há falha nem borda de card à vista.
- [ ] O high não tem cabelo realista: foi gerado das vistas sem cabelo.
- [ ] As curvas-guia estão salvas como fonte, e cards, groom e níveis de detalhe derivam delas.
- [ ] Comprimentos e pontos de saída foram medidos na referência com cabelo.
- [ ] As raízes estão assentadas na malha que vai ser entregue, sobre a versão atual da cabeça e do chapéu.
- [ ] Os cards têm material e conjunto de texturas próprios, com cor, opacidade e gradiente da raiz à ponta vindos do atlas, e ficaram fora do bake.
- [ ] O teste por triângulo deu zero contatos entre cards e corpo.
- [ ] Os níveis de detalhe dos cards mantêm a área coberta e a silhueta.
- [ ] O groom foi reimportado do Alembic com as mesmas contagens e raios, e está preso à cabeça na engine.
- [ ] As raízes não escorregam nem se soltam nas poses de amplitude.
- [ ] O render com opacidade foi visto em frente, costas, perfil, três quartos e closes das raízes, ao lado da referência com cabelo.
- [ ] As raízes estão escondidas, as pontas variam, e não há tira dura, dobra brusca nem caimento de cortina reta.
- [ ] Em cabeleira de pessoa, o topo e as costas foram construídos, não tirados do gerador.
- [ ] De perfil, o ponto mais alto fica sobre o meio do crânio, e o cabelo encosta na nuca e nas costas.
- [ ] Um achado de revisão que a referência contradiz foi contestado com o recorte da mesma vista.

## B.13 Rig, pesos e poses

- [ ] O esqueleto foi escolhido pelo arquétipo: humanoide com nomes e hierarquia do Manny; criatura não humanoide com padrão próprio, sem nada vindo de outro jogo.
- [ ] As pontas dos dedos foram contadas no low antes do rig, e o número bate com o contrato.
- [ ] `root` está na origem, e a contagem de ossos bate com o padrão do arquétipo.
- [ ] Tentáculos, caudas e asas estão retos e abertos na pose de descanso.
- [ ] Nenhum vértice está sem peso, e nenhum passa de 8 influências.
- [ ] Peças duras se movem como sólido; nenhum osso fino puxa a peça vizinha.
- [ ] Pesos transferidos com origem e destino na mesma pose; nenhuma peça foi deformada para caber.
- [ ] Todas as poses do ROM foram renderizadas e medidas: nenhuma face virada, nenhuma interseção nova, no máximo 2% das arestas esticadas acima de 25%.
- [ ] Quem produziu olhou as poses: sem perda de volume, torção em saca-rolha ou peças atravessadas em cotovelos, joelhos, ombros, punhos, dedos e quadris.
- [ ] A criatura com roupa passou também em cotovelo a 120°, passada e chute.
- [ ] Pose feita à mão passou pelo control rig, com a pose de descanso idêntica depois do vínculo (menos de 0,01 mm por osso).
- [ ] Pose por referência: prancha com referência, render e sobreposição na mesma câmera; interseção exata igual a zero; palma e falanges no cabo.
- [ ] Itens de mão e cabeça presos nos três sockets padrão, pela matriz relativa ao osso **(rota P)**.
- [ ] Roupas pesadas só ao núcleo do esqueleto, sem dedos, ossos de torção ou ossos da criatura **(rota P)**.

## B.14 Animação

- [ ] O conjunto inteiro existe: parado, espreguiçada, caminhada, ré, corrida, curvas, giro no lugar, pulo, nado, sono, ataques, sustos, reação, quedas e `death`.
- [ ] Há variedade no que se repete: quatro quebras do parado e cinco ataques ou mais. A locomoção e a morte têm uma versão só.
- [ ] Nos ataques de pata, a garra não encosta na cabeça em nenhum quadro.
- [ ] Todo clipe foi escrito sobre o esqueleto da criatura; nenhuma curva ou chave veio de fora.
- [ ] Cada clipe declara velocidade e taxa de giro (positiva para a esquerda); os de nado declaram a linha d'água.
- [ ] A medição de todos os clipes passou: laços, faixas de ciclo e apoio, velocidade e giro entre 0,90 e 1,10 do declarado, durações.
- [ ] Os clipes avulsos partem da pose inicial do parado e, quando voltam, terminam nela.
- [ ] Partidas, paradas e trocas de passada são clipes próprios, vistos em quadros seguidos, sem tranco.
- [ ] Os marcadores estão no lugar: passos, `contact`, `land`, `takeoff`, `body_fall` e `remove_collidability`.
- [ ] Nenhuma pata é arrastada, declarada apoiada ou não; ela espera e dá um passo (limite de 2,5% da altura).
- [ ] Cadeias erguidas ondulam em S, cada uma na sua fase, inclusive nos clipes avulsos.
- [ ] Cadeias soltas (sono, morte, quedas) deitam sobre o corpo e o chão, cada uma do seu jeito, sem arco apoiado na ponta.
- [ ] As quedas foram simuladas a partir do golpe, sem salto no quadro em que a animação assume.
- [ ] A morte foi animada do golpe ao repouso, sem ragdoll, e conta os cinco tempos; criatura grande desaba no centro.
- [ ] A folha de quadros da morte, da câmera do jogo, foi julgada antes dos números.
- [ ] O corpo caído tem peso: membros meio dobrados, nada parado no ar.
- [ ] As folhas de revisão foram olhadas: peso, intenção e molejo, não só números.
- [ ] Ataques, parado, quedas e sono foram vistos na engine.

## B.15 Engine e entrega

- [ ] A criatura está em `/Game/<Criatura>/`, com as pastas do padrão; nenhuma pasta de teste ficou em `/Game`.
- [ ] O FBX saiu de uma cópia corrigida, e a pose foi conferida dentro da Unreal: `root` na identidade, ossos com erro de até 0,1 cm.
- [ ] Uma malha esquelética só, com altura e orientação corretas e as fontes separadas preservadas.
- [ ] Todos os slots têm a instância certa depois de salvar e reabrir; nenhum material vazio do Interchange.
- [ ] BaseColor, Normal e ORM em 8 bits, da mesma rodada de pintura; sRGB desligado nos mapas de dados; canal verde do Normal invertido.
- [ ] Physics Asset medido na pele: uma cápsula por osso principal, pata 0,5 cm acima da sola, pernas em dobradiça, massa de no máximo 8 para 1 entre corpos ligados, colisão só com o mundo.
- [ ] Ragdoll simulado com a malha atualizando os ossos; ângulos das juntas medidos e pose assentada olhada.
- [ ] O Control Rig está em `Rigs/`, e mover um controle move o osso mais de 5 cm.
- [ ] O Animation Blueprint foi gerado dos clipes existentes, e a criatura vira para o lado certo.
- [ ] Em simulação, parada, ela alterna as quebras do parado; a morte toca inteira e segura a última pose.
- [ ] Os sons, quando há, estão em `Final/Audios/` e tocam pelas animações na engine.
- [ ] G2: quem produz olhou o render da Movie Render Queue em sete poses, no enquadramento do jogo, com identidade, pintura e cobertura da pele aprovadas.
- [ ] Itens com origem na empunhadura encaixam na palma; roupas seguem o corpo sem esticar **(rota P)**.
- [ ] A pasta `Final/` tem low e high em FBX, níveis de detalhe, texturas, animações, projeto de pintura e, em modelo de várias partes, a montagem do Blender.
- [ ] Quando a UzEngine é usada, a pasta `Final/` tem o conjunto dela, com o que ainda não está pronto registrado no manifesto.
- [ ] As ocorrências da criatura foram conferidas antes da entrega.
- [ ] O UzCatalog mostra `finished`, e o `preview.png` está na raiz da pasta da criatura.
- [ ] O projeto foi fechado: `Docs/<Nome>-Learnings.md` escrito, o que tem valor movido, `Temp/` apagada.

## B.17 Ao iniciar e ao fechar um bloco de trabalho

Ao iniciar:

- [ ] A criatura foi inicializada no controlador com a receita do arquétipo, antes de qualquer geração.
- [ ] A consulta de estado foi lida: etapa, tentativas usadas, prazo e comando permitido.
- [ ] As ocorrências abertas da peça foram lidas.
- [ ] O método é o aceito no procedimento da etapa, e o UzToolbox e `Pipeline/` foram consultados antes de escrever um script.
- [ ] A etapa que depende de serviço externo teve a rede testada antes de abrir a tentativa.
- [ ] Uma segunda tentativa tem causa diagnosticada e entrada mudada.

Ao fechar:

- [ ] A etapa aprovada já abriu a seguinte, ou há um trabalho rodando em segundo plano, ou o bloqueio externo foi relatado com a causa.
- [ ] Cada correção ou problema novo está no registro de ocorrências; o UzCatalog mostra o estado de agora.
- [ ] O trabalho terminado foi para um commit só dele, pelos caminhos dos próprios arquivos.
- [ ] A lição do bloco virou cartão ou atualização do procedimento.
- [ ] O que precisa durar saiu do rascunho, e nenhum documento aponta para `_tmp/` ou `Temp/`.
- [ ] A limpeza do rascunho rodou, e as iterações substituídas foram apagadas.
- [ ] Nenhum processo aberto por esta sessão ficou rodando sem dono, e as travas foram liberadas.
- [ ] O relatório diz, em poucas linhas, o que está pronto, onde está, o que falta e o que não foi conferido.

## B.18 Fotos de divulgação

- [ ] A criatura está finalizada, e nenhuma foto usa animação com defeito aberto.
- [ ] O lugar pertence só a ela e cabe numa frase.
- [ ] O cenário foi montado e corrigido no visualizador, não no Blender.
- [ ] As dez fotos têm ângulos e ideias diferentes, com o corpo inteiro no quadro e os olhos para a câmera.
- [ ] Nada claro ou recortado atrás da criatura confunde o contorno dela.
- [ ] Todo fogo tem chama visível e luz em volta, e nenhuma lâmpada aparece como mancha na névoa.
- [ ] As miniaturas da lista mostram o cenário de agora.
- [ ] Os objetos com pintura provisória foram declarados.
- [ ] As fotos em 4K saíram uma por vez, e cada uma foi olhada em tamanho real.

## B.19 Antes de dizer pronto

- [ ] O controlador marcou a etapa como concluída para a versão atual: saídas registradas e checagens aprovadas.
- [ ] O high e a pintura têm o parecer do revisor, uma rodada cada; no G2, o dono viu a primeira criatura ou a amostra.
- [ ] Nas etapas numéricas, quem produziu abriu a imagem da etapa (folha de UV, low com bake, ID iluminado, poses), não só o relatório.
- [ ] Nenhum defeito visível na vista inteira, no enquadramento do jogo, ficou sem correção.
- [ ] Os detalhes que só aparecem em close estão registrados como nota.
- [ ] A referência foi conferida antes de chamar qualquer assimetria ou vão de defeito.
- [ ] Checagem técnica, revisão visual e aceite do dono estão registrados em separado.
- [ ] Projeto de pintura, cena, mapas, modelos e imagens de revisão são da mesma rodada, com os hashes conferidos.
- [ ] Todo portão atingido por uma mudança de malha, UV, ID ou material foi refeito.
- [ ] Só há números calculados nesta sessão; o resto diz `not computed`.
- [ ] Nenhuma ocorrência que bloqueia está aberta, e toda correção está num arquivo registrado, não no rascunho.
- [ ] A pasta `Final/` tem todos os arquivos da lista.
- [ ] As peças da montagem passaram no encaixe rígido e na auditoria de sobreposição **(rota P)**.

## B.24 Cenários modulares

- [ ] A câmera, o tamanho do grupo e as larguras mínimas foram escritos antes da primeira sala.
- [ ] O esboço do cenário inteiro, no tamanho real, foi visto pelo dono no UzCatalog.
- [ ] Cada sala tem um acontecimento próprio, uma altura e um tamanho no plano.
- [ ] Todos os soquetes se encontram, com o mesmo tipo, a mesma altura e frente a frente.
- [ ] Nenhuma sala invade outra, nenhuma ficou isolada e nenhuma porta dá para o vazio.
- [ ] O caminhante automático percorreu todas as linhas, com zero ponto bloqueado.
- [ ] Cada trecho estreito da lista é intencional.
- [ ] O personagem com a câmera do jogo andou da entrada ao chefe antes da decoração.
- [ ] O brilho das fotos foi medido com o mesmo script usado na referência.
- [ ] O que brilha ilumina só o que está perto, e o jogador continua legível em toda sala.
- [ ] Embaixo de uma ponte, a ponte some; atrás de parede, pilar ou rocha, o jogador aparece.
- [ ] `settle.py` rodou e a lista de peças soltas está vazia.
- [ ] Nenhuma criatura flutua ou está dentro de uma parede.
- [ ] Cada sala tem uma foto pela câmera do jogo, e todas foram olhadas.
- [ ] O conteúdo está numa pasta só do level na engine.
- [ ] Em mapa aberto, a base do mapa inteiro foi conferida por cálculo e andada pelo dono antes do primeiro objeto.
- [ ] Em mapa aberto, o trecho está no lugar verdadeiro do país e foi mostrado antes do próximo.
- [ ] O dono jogou o level.

## B.25 Props de cenário

- [ ] A lista foi separada em acervo, script e gerador, e nada reto foi mandado ao gerador.
- [ ] Cada objeto tem a sua foto: um objeto real, inteiro, longe das bordas, sem fogo nem estilo de desenho.
- [ ] A vista de ID tem uma cor chapada por material.
- [ ] O dono aprovou as fotos antes da geração.
- [ ] A geração foi feita pelo comando do repositório, primeiro no TRELLIS.2, só com a geometria.
- [ ] A forma foi olhada pelos quatro lados antes do bake, e o que saiu errado foi gerado de novo ou construído.
- [ ] O tamanho está em metros, a frente está no lado combinado e a origem está na base ou nas costas.
- [ ] O material de cada face foi conferido na imagem, dos quatro lados, sobretudo onde dois materiais escuros se tocam.
- [ ] As cores foram testadas no modelo completo, ao lado da foto, antes do primeiro bake.
- [ ] Cada tábua, cinta e pedra é uma parte, e a folha de UV tem poucas ilhas inteiras.
- [ ] O low com o normal aplicado ficou igual ao modelo completo.
- [ ] A pintura foi feita no UzPainter, um material por vez, com pelo menos 10 px/cm medidos.
- [ ] O objeto pintado foi comparado com a foto, sem luz e iluminado.
- [ ] O que ainda usa pintura provisória está declarado como provisório.
- [ ] O objeto foi visto na engine, na câmera do jogo.
- [ ] A pasta do objeto tem a imagem de prévia.
