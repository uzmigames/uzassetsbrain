# Capítulo 3 — Conceito e referências

Esta etapa define o alvo visual da criatura antes de qualquer 3D. Ela entrega um pacote pequeno de imagens: a que fixa a identidade e as vistas que o gerador de 3D vai ler. Sem esse pacote, cada etapa seguinte trabalha com um alvo diferente.

| Ficha da etapa | |
|---|---|
| Entra | A ideia ou o conceito e a rota escolhida (Capítulo 2). Em humanoide com base MetaHuman, também os renders da base (Capítulo 4) |
| Sai | O pacote de referências registrado e o contrato da criatura, para a geração do high (Capítulo 5) |
| Rota C (criatura fechada) | O canônico e as vistas do personagem inteiro na pose de descanso. Sem folha de peças e sem vistas por peça |
| Rota P (equipamento) | As vistas do conjunto vestido na A-pose da base, mais as vistas das peças que têm geração própria |
| Verificação | Quem produz confere cada imagem; um revisor confere o pacote; o controlador de produção registra |
| Tempo | 45 min na rota C |

## O que o pacote precisa provar

O pacote tem duas partes. O **canônico** é a imagem que define a identidade: desenho, proporções e materiais. As **vistas de descanso** mostram a mesma criatura na pose em que ela será construída, uma câmera por imagem. O canônico manda na identidade; as vistas mandam na construção.

**Regra:** a imagem de referência é o alvo final. **Por quê:** todo resultado é comparado com ela no mesmo enquadramento e sob a mesma luz (Capítulo 18). Se o resultado ficar distante, pare e reveja o caminho.

A referência precisa ser suficiente para modelar, não ter acabamento de asset final. Uma vista bloqueia o avanço por cinco motivos: identidade errada, proporção errada, anatomia errada, vista necessária ausente ou construção indefinida. Diferenças pequenas de ruga, poro, cor e iluminação se resolvem no 3D e na pintura.

**Regra:** uma geração por imagem e no máximo uma correção por vista. **Por quê:** acumular variantes da mesma vista já consumiu ciclos inteiros sem nenhum 3D. A tentativa reprovada fica guardada como histórico. Se a correção não resolver, use a melhor imagem suficiente ou registre o impedimento concreto e mude de método.

Confira cada imagem salva contra o pedido e contra as vistas vizinhas antes de mostrá-la. Depois, um revisor olha o pacote inteiro e o controlador de produção o registra. Sem pacote registrado, o 3D não começa; arquivo ausente ou trocado depois do registro bloqueia o avanço.

Gerar uma imagem não aprova o design. Mantenha uma lista das criaturas com o status de cada uma: **proposta** (disponível para avaliação), **em avaliação** (desenho novo, ainda não aprovado), **aprovação visual** (vale para o visual, não para o 3D) e **rejeitada** (um pedido de refazer autoriza uma proposta nova, não restaura a antiga). Quando o dono aceita uma imagem, a discussão artística sobre ela termina.

**Regra:** o 3D só começa de imagens que o dono aprovou, em qualquer gerador. **Por quê:** a imagem é a parte barata; refazer o high por causa dela é a parte cara.

## Rota C: o canônico e as vistas de descanso

A criatura fechada nasce de uma única geração do personagem inteiro, por isso o pacote é curto.

| Passo | Entrega | O que conferir |
|---|---|---|
| 1. Canônico | A imagem que define a identidade, no padrão de imagem do projeto | Se já existe um design aprovado, regenere-o com o pedido original, sem redesenhar |
| 2. Frente na pose de descanso | A mesma criatura na pose de construção | Só a pose muda; a roupa acompanha os braços. A pose vem da autoridade indicada em "A pose de descanso por tipo de corpo" |
| 3. Costas, perfil esquerdo e perfil direito | Uma vista por imagem | As regras das vistas, abaixo |
| 4. Prancha de vistas | Todas as vistas na mesma altura, pés na mesma linha, fundo único | Montada por ferramenta, sem redesenho: só recorte e escala uniforme |
| 5. As quatro vistas em clay | Frente, esquerda, costas e direita como escultura sem pintura, num cinza só | O contorno é o mesmo da vista em cores já aprovada. São estas que o gerador lê (Capítulo 5) |

Quando a geração precisar ir para o Meshy com várias imagens (Capítulo 5), entra também um **três quartos de frente**, com a câmera a 45 graus, do lado esquerdo da criatura.

Os passos 1 e 2 são feitos em série. As demais vistas saem ao mesmo tempo, uma sessão por imagem.

**Regra:** duas sessões nunca escrevem o mesmo arquivo. **Por quê:** a correção de uma vista precisa esperar a sessão que a produziu terminar; imagens independentes não precisam esperar nada.

### Regras das vistas

- **A câmera gira, a criatura não.** Costas a 180 graus, perfis a 90 graus. No perfil esquerdo a criatura olha para a esquerda de quem vê; no perfil direito, para a direita.
- **Perfil é perfil verdadeiro.** Nenhum painel frontal aparece.
- **Nada é espelhado.** Item, marca ou ferimento assimétrico fica do mesmo lado anatômico em todas as vistas.
- **Vistas opostas mostram lados opostos da mão.** Se a frente mostra o dorso, as costas mostram a palma, com o polegar ainda voltado para o corpo. Costas que repetem o dorso são cópia espelhada (lição 4).
- **Mãos abertas.** Dedos relaxados e afastados, fundo visível entre todos eles, polegar separado. Nunca punho fechado, dedos encostados ou mão escondida atrás do corpo.
- **Contagens iguais em todas as vistas.** Membros, chifres, tiras, placas e apêndices têm o número fixado no contrato. Mão humana tem cinco dedos, salvo quando o contrato diz outro número. Em criaturas, a quantidade de dedos e garras é escolha de design: copie a do canônico, não a corrija para cinco.

### O que fica fora das vistas de geração

As vistas que alimentam o gerador mostram só o que ele deve construir.

- **Cabelo que será feito em cards ou groom.** Cards são lâminas com textura de fios; groom é o cabelo em fios. Cabelos, barba, crina, cauda de pelos e tufos saem das vistas. Só cabelo esculpido, fixo e estilizado, declarado no contrato, pode ficar.
- **Itens de mão, selas e arreios.** Armas, escudos, cajados, livros e lanternas são sempre peças separadas, com vistas próprias, qualquer que seja a rota.
- **Brilho, fogo, fumaça e partículas.** O brilho próprio entra na pintura (Capítulo 11); o resto é efeito da engine.
- **Anatomia que nunca aparece.** Um monstro permanentemente vestido não precisa de corpo completo sob a roupa. Mostre o que aparece ou pode aparecer nas animações, com margem escondida nas aberturas. O esqueleto do rig continua completo.

Criatura com cabelo realista tem duas séries de vistas na mesma pose. A série sem cabelo alimenta o gerador. A série com cabelo continua como alvo de identidade e serve depois para julgar os cards (Capítulo 12).

A luz dentro de uma cavidade pode enganar o gerador. Num quadrúpede de tronco vazado, as vistas mostravam um brilho atrás das costelas, e o high voltou com as costelas em relevo sobre um tronco fechado. As vistas foram refeitas sem luz, com cada costela solta em volta de um vazio escuro, e a segunda geração não repetiu o defeito.

Quando a criatura nua deriva de um conceito com sela ou equipamento, nomeie no primeiro pedido cada ponto que costuma ficar. Numa montaria, uma tira da cabeçada atrás da orelha sobreviveu mesmo à correção. O resíduo que sobrar não pertence à criatura e sai do high.

### Imagem que vem de fora

**Regra:** imagem externa é fonte de identidade, nunca o canônico. **Por quê:** ela traz fundo, luz, câmera e pose próprios, que contaminam as vistas e as comparações. Guarde o original sem alteração e refaça o canônico no padrão do projeto, preservando desenho, estilo e proporções.

## Como escrever o pedido de imagem

Um [texto-base](../Concept-Prompt-Base.md) transforma qualquer descrição de criatura num pedido de imagem alinhado à direção de arte do jogo. Ajuste nele o que for próprio do seu jogo, uma vez só.

1. Escreva o que é comum à família da criatura: estrutura, materiais, proporções e o que ela nunca tem.
2. Insira o texto-base nas instruções da ferramenta de imagem.
3. Envie uma descrição simples. Campos detalhados são opcionais.
4. Se a ferramenta ignorar as instruções, use diretamente o texto final em inglês que ele produz.
5. Registre o resultado como proposta. Depois de aprovado, ele entra como imagem de entrada em todos os pedidos seguintes.

O pedido de uma vista nova diz qual imagem anexada manda na identidade e qual manda na pose. Ele pede a mesma criatura vista de outra câmera e nada mais. Não gere a vista só pela descrição: o texto sozinho não mantém a identidade.

**Regra:** as imagens são feitas por um gerador de imagens (GPT), nunca pelo serviço de 3D. **Por quê:** o serviço de 3D cobra créditos por imagem e segue pior o pedido; ele serve só para geometria.

**Regra:** a pose nunca é descrita por um ângulo escrito. **Por quê:** "45 graus" ou "braços mais baixos" passam por cima da imagem que mostra a pose certa. Anexe a autoridade da pose e mande copiá-la.

O texto-base foi escrito para fantasia sombria com construção realista: peso, volume, materiais identificáveis e anatomia que se sustenta. A silhueta funciona em tamanho pequeno, com um ou dois traços dominantes. Metal, couro, tecido e osso precisam responder à luz de formas diferentes, porque a pintura será em PBR (materiais baseados no comportamento físico das superfícies). Numa família, varie estrutura, postura, locomoção e história. Trocar roupa ou cor não basta.

Correções entram no pedido e alcançam todas as imagens derivadas. Se a primeira leitura trocou uma peça por outra, como um capuz no lugar de um chapéu, a correção passa a todas as vistas seguintes. Em personagem já existente, separe fato verificado, leitura incerta e adaptação sua.

## Como preparar imagens legíveis

| Aspecto | Orientação |
|---|---|
| Conteúdo | Um sujeito, uma vista, uma imagem |
| Enquadramento | Corpo inteiro, extremidades visíveis, margem ao redor |
| Ocupação | 80% a 90% do quadro |
| Fundo | Cinza-claro, liso, sem cenário, texto ou pedestal |
| Luz | Ampla, suave e neutra, com sombra de contato discreta |
| Câmera | Nivelada, aparência ortográfica, sem grande-angular |
| Vista do canônico | Frente para humanoides; perfil ou três quartos para outras anatomias |
| Resolução | A maior disponível; alvo de 2048 px ou mais no lado maior |

Ajuste o formato do quadro à silhueta: em pé para bípedes, deitado para quadrúpedes e asas abertas. Não comprima a anatomia para caber. Só a prancha de vistas e a comparação de altura entre personagens fogem da regra do sujeito único, e nenhuma das duas substitui as imagens individuais.

A pose de ação do conceito não vai para o gerador. Ela é alvo do rig (Capítulo 13).

Regiões difíceis de ler no corpo inteiro ganham uma imagem de detalhe, para leitura. Na rota C, ela não entra na geração. Em humanoides, são rosto e mãos; em quadrúpedes, o crânio e a parte baixa das pernas, com os cascos ou garras. Vista de corpo completo sem roupa leva uma cobertura mínima e opaca.

## A pose de descanso por tipo de corpo

A pose de descanso é a pose em que a malha se liga ao esqueleto (Capítulo 4). O high sai na pose que as vistas mostram.

| Corpo | Quem manda na pose |
|---|---|
| Humanoide com base MetaHuman, visível ou usada só como doadora | Os renders da própria base, com o esqueleto desenhado |
| Outro humanoide | O template de A-pose do projeto: braços baixos afastados do tronco, mãos abertas, pés afastados. Nunca a variante de braços a 45 graus |
| Quadrúpede e criatura de muitas pernas | Todas as patas no chão, separadas, com as curvas naturais das articulações. Sem A-pose humana |
| Cauda, asa, tentáculo, corpo de serpente | Reto e totalmente aberto, qualquer que seja o corpo |

O template manda só na pose. Identidade, roupa e materiais vêm do canônico. Anatomia alterada preserva a própria estrutura: não invente pernas nem corpo sólido sob uma criatura espectral.

### Humanoide com base MetaHuman: a base dita a pose

**Regra:** quando a criatura usa corpo, cabeça, mãos ou rig de uma base MetaHuman, a pose das vistas vem da própria base. **Por quê:** a pose da referência passa para cada roupa gerada e, dela, para mãos, encaixe e rig.

Antes do passo 2, a base exata da criatura é renderizada em pose de descanso: frente, costas, os dois perfis verdadeiros e três quartos de frente. São renders ortográficos, em argila cinza, no fundo das referências. A frente e o perfil esquerdo ganham uma cópia com os ossos desenhados: clavícula, ombro, cotovelo, punho e dedos. O Capítulo 4 descreve como esses renders são feitos.

Cada vista recebe duas entradas: o canônico, que manda na identidade, na roupa e nos materiais, e o render da base na mesma direção, que manda na pose e na proporção. O pedido manda copiar:

- o ângulo e o comprimento dos braços e a largura dos ombros;
- a direção das palmas, voltadas para as coxas, com os dedos afastados;
- a postura das pernas e a posição dos pés.

O gerador de imagem ainda pode desviar do render. Quem prova a pose é a **sobreposição**: antes de registrar o pacote, ponha cada vista sobre o render correspondente, na mesma escala, alinhada pela sola e pela linha dos olhos. Guarde as sobreposições com o pacote. Bloqueiam a vista: braço fora do eixo da base, punho da manga antes ou depois do punho da base, lados diferentes, palma virada para outro lado, cabeça ou pé visivelmente fora de tamanho. Corrige-se na referência, nunca girando a mão ou escalando a peça na montagem.

**Regra:** mão humana não é gerada; ela é a mão da própria base. **Por quê:** mãos geradas saíram pequenas e estranhas, e mãos da base giradas para seguir a manga saíram da A-pose (lição 9). Se a manga não chega ao punho da base, o defeito está na roupa. O gerador só faz luvas e mãos não humanas, como garras, a partir de vistas desenhadas na posição da mão da base.

Um humanoide fantasiado mostra o custo de pular esse passo. As vistas nasceram de outro template e de um pedido de "45 graus". Para alcançar as mangas geradas, o braço da base precisaria girar 12,3 graus à esquerda e 10,9 graus à direita. Os punhos das mangas ficaram a 0,389 m e 0,454 m da junta do ombro, contra 0,504 m na base. A cabeça saiu 12% maior do olho ao queixo, e as botas, 31% mais compridas.

### Quadrúpedes e outras anatomias

O pacote troca a A-pose pelo apoio de descanso do rig: patas no chão, lado a lado, peso igual, cabeça em posição neutra. As vistas são os dois perfis, frente, costas e três quartos de frente.

A anatomia inteira nasce primeiro, num high só. Sela, manta, cilha e estribos entram depois, como equipamento separado, com referências próprias tiradas do conceito selado.

O contrato fixa a altura e o ponto de medida, por exemplo 1,88 m do chão à ponta das orelhas numa montaria. Confira o caminho de cada membro até o apoio. Num perfil verdadeiro, os membros do lado de lá ficam escondidos atrás dos de cá; a contagem completa se confere na frente, nas costas e no três quartos.

### Caudas, asas e tentáculos: retos e abertos

**Regra:** todo apêndice que terá uma cadeia de ossos é construído reto e totalmente aberto. **Por quê:** o movimento vem do rig. Curva ou dobra desenhada na referência fica presa na malha e briga com os ossos.

- **Cauda:** esticada na linha da coluna, em linha reta. Nunca pendurada, enrolada, em S ou deitada em volta das pernas. Na vista frontal, ela pode abrir um pouco para o lado, para continuar legível.
- **Asa:** aberta em toda a envergadura, com a membrana ou as penas esticadas e visíveis. Nunca dobrada ou meio fechada.
- **Tentáculo e corpo de serpente:** reto da raiz à ponta. Só o detalhe final, como um gancho, pode ser curvo.
- **Vários apêndices:** em leque, com fundo visível entre vizinhos em todo o comprimento.

O canônico pode mostrar o apêndice curvo, em ação, e até esconder um deles. As vistas de descanso os endireitam e fixam a contagem. Num corpo com apêndices em pares, o perfil verdadeiro mostra só metade, porque cada um esconde o par.

Quando a pose é difícil de pedir, anexe um boneco esquemático da criatura, desenhado da mesma câmera da vista. Ele manda na posição, na direção e no comprimento dos apêndices; o canônico manda em todo o resto. Vista com cauda enrolada ou asa dobrada volta para correção na imagem, nunca é endireitada depois por deformação da malha.

## Rota P: as referências do equipamento

O equipamento que o jogador veste é construído sobre o corpo-base dos jogadores (Capítulo 2). As vistas principais mostram o conjunto inteiro vestido na A-pose da base, sem corpo dentro, como num manequim invisível, com os renders da base como autoridade de pose. A roupa é gerada uma vez e dividida depois. Uma peça que cobre muito as outras, como elmo ou capa, pode ter geração própria. Ela e os itens de mão pedem vistas próprias.

### Divida por slot de jogo

**Regra:** divida o equipamento por slot de jogo, não por camada visual. **Por quê:** cada divisão custa tempo de ajuste, e o jogo não precisa da maior parte delas. Escolha a divisão mais simples.

| Slot | O que contém |
|---|---|
| Elmo | Capuz, chapéu ou elmo, usável com o conjunto ou sozinho |
| Roupa do corpo | Uma peça inteira, ou calça e peito. Camadas internas que quase não aparecem, cinto e acessório de pescoço fazem parte dela |
| Calçado | A bota com a meia ou a faixa, numa peça só |
| Itens de mão | Livro, espada, cajado, escudo: separados, com pivô na empunhadura |

Uma folha de peças mostra todos os slots separados, numa escala só. Ela fixa o agrupamento e as proporções relativas. Nunca é fonte de qualidade, porque cada peça ganha poucos pixels.

**Regra:** o cinto nunca leva acopladores: bainha, suporte de livro, coldre ou bolsa que encaixa um item. **Por quê:** ajustar o livro ou a espada nesse suporte é o pior trabalho de encaixe. O item carregado vira item de mão (Capítulo 7).

### Vistas por peça

Cada peça com geração própria recebe frente, costas, lado e três quartos, na orientação em que é vestida. As vistas do conjunto em resolução cheia mandam no visual; o recorte da folha só diz quais elementos pertencem à peça. Roupas aparecem no manequim invisível, com a manga no eixo do braço da base e terminando no punho dela. O item de mão fica em pé, com frente, verso e lombada próprios.

Dê a cada peça nome, lado anatômico, slot e pontos de fixação. Não suponha que uma malha serve em qualquer corpo.

Limpe a imagem antes de mandá-la ao gerador. Num par de ombreiras, entradas que misturavam metal, correias, forro e corpo voltaram como cascas soltas. O procedimento que funcionou: deixar na referência só o metal, gerar os ângulos em que a peça aparece vestida, usar uma vista ou frente e lado na geração, e comparar as prévias com a referência antes de importar.

**Regra:** a referência de uma roupa mostra uma construção só, lisa e com bordas fechadas. **Por quê:** o gerador reproduz tudo o que vê. Um capuz pedido "com manto curto nos ombros" voltou como um capuz pequeno sobre um manto grande, e nenhuma escala servia: na 1,0 o crânio atravessava o pano; na 1,2 o topo ficava 9 cm alto demais e 67% mais largo na linha dos olhos.

Um capuz é copa, laterais, costas fechadas e uma faixa curta no pescoço. Dimensione-o pela cabeça real: meça nas vistas a profundidade lateral sobre a largura frontal, na testa e na bochecha. As camadas dos ombros pertencem à roupa do corpo. Renda, desfiado e costura ficam para a pintura (Capítulo 5).

**Regra:** confira a referência antes de chamar assimetria ou vão de defeito. **Por quê:** a diferença pode ser design aprovado, como uma ombreira com lâminas de um lado e uma cúpula curta do outro. Não espelhe.

### Pares: os dois lados juntos

**Regra:** botas, luvas, braçadeiras e ombreiras em par são uma peça só, com os dois lados nas posições da A-pose, num conjunto de referências e numa geração. **Por quê:** alinhar depois um lado gerado sozinho é trabalho perdido.

Monte as vistas do par editando recortes das vistas em A-pose: apague tudo menos o par, sem mover os lados. Um pedido livre aproxima os lados para preencher o quadro. Use só vistas em que os dois lados aparecem na mesma escala.

Se a geração do par falhar, há um recurso aceito: gerar um lado a partir de vistas dele em quadro cheio e espelhar uma cópia para o outro. Só vale para par simétrico e nunca como ponto de partida.

### Capas: peça de ombro e painel

**Regra:** capa, manto e capa curta nascem em duas fontes. **Por quê:** uma capa em peça única não assentou em sete encaixes seguidos: a túnica atravessava nos ombros e nas costas.

1. **A peça de ombro.** Funciona como uma ombreira: assenta sobre a roupa, dá volume, leva a fixação (broches ou fecho) e se projeta para trás.
2. **O painel.** Parte da borda traseira dessa peça e cai atrás dos braços, já na inclinação de uso, nunca reto como um sino.

Cada parte recebe vistas próprias, recortadas das vistas em A-pose. O painel começa fora do corpo e não exige corte na roupa de baixo. Se vai ser tecido simulado na engine, fica separado e sem corte nenhum. O capuz é peça própria.

### A ordem das camadas: imagem de profundidade

A vista de frente dá altura e largura, não profundidade. Adivinhar a profundidade peça por peça já deixou mãos fora das mangas, olhos saltados e o capuz atrás do rosto. Quando há peças para montar, o pacote inclui uma imagem de profundidade derivada do canônico, no mesmo enquadramento: branco perto, preto longe. O pedido escreve a ordem das camadas do contrato, por exemplo a aba do capuz à frente do rosto e a gola sobre o caimento.

Cada fronteira de camada precisa ser legível. Na montagem, essa imagem confere a ordem das peças vizinhas; ela não substitui a posição medida (Capítulo 7).

As vistas com uma cor chapada por material não fazem parte deste pacote. Elas são pintadas depois, sobre os renders do high (Capítulo 6).

## Decisões de construção antes de gerar

O contrato da criatura registra, antes da geração:

- **Rota e peças separadas.** O que é uma malha só e o que fica fora dela.
- **Altura,** com o ponto de medida.
- **Contagens de construção:** membros, dedos quando se aplicam, chifres, caudas, tentáculos, tiras e placas. É contra elas que o high e o low serão contados.
- **Escopo da anatomia:** regiões visíveis, cobertura pela roupa e margens para a animação. Esqueleto completo não obriga a construir pele escondida.
- **Partes do rosto.** Na criatura fechada, dentes, garras e chifres vêm na mesma geração e viram regiões de material (Capítulo 6). Os olhos são sempre esferas separadas, postas nas órbitas do high (Capítulo 5). Na base MetaHuman, olhos e dentes já são malhas separadas, com material próprio.
- **Classe de tamanho,** que define triângulos e resolução (Capítulos 8 e 9). Cada peça usa um conjunto de texturas; um segundo só entra quando o shader é outro, como cabelo com transparência ou olhos.
- **Cabelo e pelo:** cards para inimigos comuns e criaturas vistas muitas vezes, groom para close e cinemática (Capítulo 12). Criatura com pelo ou penas ganha pelo de verdade; a escolha é feita aqui, por região, porque o pelo comprido fica fora do high.

## Meça antes de modelar

A altura é decisão registrada antes de dimensionar o modelo. Altura ainda não definida fica marcada como proposta.

Para comparar proporções, amplie a referência e use uma régua comum: a largura máxima do crânio. Compare a mesma região na mesma vista, sem o encurtamento da perspectiva. Palavras como "estreito" e "pontudo" são hipóteses até essa medida.

Meça a imagem de entrada antes de gerar. No teste de uma mão, o gerador ignorou a proporção pedida em texto e copiou a silhueta errada da imagem. Como só o comprimento estava errado, comprimir a imagem no eixo corrigiu a proporção.

Vistas geradas separadamente não são projeções exatas umas das outras. Alinhe escala e chão no Blender e confira os volumes em 3D.

## Armadilhas

- **Conceitos demais, pintura nenhuma.** Num personagem de teste, 14 imagens de conceito, cerca de duas horas e pelo menos 11 gerações vieram antes de qualquer peça pintada. Leve a primeira peça até a pintura e a engine antes de abrir outra ou uma variante.
- **Pose descrita em palavras.** O braço sai no ângulo errado, e mangas, mãos e encaixe pagam depois. Anexe a imagem que manda na pose e confira a sobreposição.
- **Mãos fechadas ou pequenas demais.** Dedos encostados voltam fundidos ou em número errado. Abra os dedos, com fundo entre eles, e conte de novo no high.
- **Apêndice "relaxado".** Cauda pendurada, asa meio dobrada e serpente em S passam despercebidas numa imagem bonita. Endireite na referência.

Checklist desta etapa: [Apêndice B, item B.3](B-checklists.md).

Onde está o código: [`.claude/skills/reference-package/SKILL.md`](../../.claude/skills/reference-package/SKILL.md) · [`Pipeline/generation/reference_views_board.py`](../../Pipeline/generation/reference_views_board.py) · [`Docs/References-3D-Normalizer.md`](../../Docs/References-3D-Normalizer.md) · [`Docs/Concept-Prompt-Base.md`](../../Docs/Concept-Prompt-Base.md) · [`Pipeline/render/Render-Comparison-Standard.json`](../../Pipeline/render/Render-Comparison-Standard.json)
