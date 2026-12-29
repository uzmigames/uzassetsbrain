# Capítulo 7 — Montagem e encaixe das peças

Esta etapa junta peças geradas ou modeladas em separado num personagem em escala real. Encaixar é posicionar, girar, escalar por igual nos três eixos e cortar o que fica escondido; nunca é mudar a forma de uma peça. A montagem existe porque cada high (o modelo denso, fonte do detalhe) chega com tamanho e orientação próprios, e tudo o que vem depois herda a proporção definida aqui.

| Ficha da etapa | |
|---|---|
| Entra | Highs das peças com o ID por região (Capítulos 5 e 6), base rigada na pose de descanso (Capítulo 4), referências em A-pose (Capítulo 3) |
| Sai | Montagem salva, medida e auditada, com uma fonte por peça, para o low poly (Capítulo 8) |
| Rota C (criatura fechada) | Sem montagem de peças. Só se posicionam o item de mão, a sela e o cabelo sobre a criatura pronta |
| Rota P (equipamento) | O capítulo inteiro se aplica, com o corpo-base como suporte |
| Verificação | Portão rígido numérico por peça, revisão com a referência ao lado, auditoria de sobreposição e aceite da montagem completa |

## Quem precisa deste capítulo

A criatura fechada nasce numa geração única: corpo, roupa e armadura já vêm juntos, e não há o que montar. Para ela, leia a regra central, a escala, o posicionamento de itens de mão, os pivôs e a auditoria de cor. Sela e arreios entram pelas mesmas regras, sobre a criatura na pose de descanso. O cabelo tem capítulo próprio (Capítulo 12).

O equipamento de jogador e o personagem feito de peças separadas precisam de tudo. Na rota P, a roupa é gerada uma vez sobre a A-pose da base e dividida por slot de jogo: elmo (capuz conta como elmo), roupa do corpo ou calça e peito, calçado. Peças que cobrem muito as outras, como elmo e capa, podem ter geração própria e chegam aqui soltas, junto com os itens de mão.

## A regra central: encaixe rígido

**Regra:** encaixe é translação, rotação, escala uniforme e corte de geometria escondida. Nunca deforme uma peça para caber em outra. **Por quê:** cada peça guarda uma forma já aprovada; qualquer deformação perde essa forma e invalida a UV e a pintura que vierem depois.

Ficam proibidos como método de encaixe:

- shrinkwrap, campos de wrap e Surface Deform (modificadores que puxam uma malha para cima de outra);
- simulação de pano para acomodar a roupa sobre um corpo já posado;
- chaves de forma para desviar de outra peça;
- escala diferente por eixo;
- transferir pose prendendo a roupa a outro corpo.

Há uma exceção, só no equipamento de jogador: a forma de uma peça em outro corpo é calculada pela diferença entre os dois corpos e guardada ao lado da original, que não muda. Placas rígidas se movem em grupo, sem dobrar ([`Docs/Player-Character-Guide.md`](../Player-Character-Guide.md)).

A roupa nasce na pose de descanso e fica nela. Outras poses vêm só do rig (Capítulo 13).

Quando duas camadas se cruzam, a saída é escolher qual delas cede faces. A camada de dentro perde só o que está coberto, numa cópia derivada; a fonte original nunca é editada. Se a peça não serve de jeito nenhum com movimento rígido, o defeito está na referência ou na geração, e é lá que se corrige.

## Corrija a escala antes de encaixar

Cada peça gerada chega com escala própria, em geral com o maior eixo perto de 1,90 unidade. Isso não é o tamanho do personagem. Escale pela altura alvo ou pela medida real em metros, e confira três enganos comuns na chegada:

- **Volume de manequim.** Uma túnica chegou com 71 cm de profundidade para um corpo de 33 cm. Escale pela altura alvo, não por um fator global.
- **Eixo errado.** Um livro, escalado em Z, saiu com 0,93 m. O certo era medir eixo a eixo: 24 × 17 × 6,2 cm.
- **Eixo trocado.** Um GLB tem o eixo +Y para cima; o projeto usa +Z. Leia o arquivo com `Pipeline/scene/glb.py` ou com a UzToolbox, que já fazem a conversão, e confira a altura no eixo Z antes de girar qualquer coisa.

Depois de importar ou trocar o arquivo de origem, meça de novo a caixa em metros, a unidade, a escala do objeto e a convenção de eixos. Não reaproveite a medida da fonte anterior. Leia a caixa só depois de atualizar a cena, porque a matriz de um objeto recém-importado ainda está desatualizada. Faça as contas com essa matriz aplicada: a fonte guarda nela a escala de importação (cerca de 0,13 num par de mãos), e uma busca de encaixe que leu as coordenadas cruas mediu tudo errado (lição 27).

### Meça proporção com a régua do crânio

Use a mesma régua na referência e nos renders da montagem: a largura do crânio. Anote larguras (cinto, peito, barra), posições (ombreira em relação ao queixo, cinto em relação às costelas) e a razão entre cintura e peito. Por exemplo: "o cinto mede 1,5 crânio; a cintura tem 0,6 da largura do peito".

Um desvio grande de proporção, como uma cintura com o dobro da largura, é escala errada, não falta de ajuste fino. Corrija a escala da peça inteira.

## Monte uma peça por vez, na A-pose

**Regra:** a montagem é feita na pose de descanso do rig, a A-pose da base registrada, nunca na pose da referência. **Por quê:** o modelo montado na pose do conceito não serve para o rig. A referência dirige identidade, proporção e ordem das camadas; a base dirige a pose dos braços.

Cabeça e mãos ficam onde a base as tem, na escala dela. Uma diferença de identidade, como um rosto mais magro, se corrige na fonte, nunca escalando a cabeça na montagem.

A ordem de trabalho:

1. **Cena vazia.** Comece só com a base, a imagem de referência calibrada e a câmera frontal. A imagem de profundidade (Capítulo 3) fica ao lado, para conferir a ordem das camadas.
2. **Roupa antes de acessórios.** A silhueta vem da roupa do corpo; o que se apoia nela entra depois. Na capa, a peça de ombro entra primeiro e o painel pende dela.
3. **Uma peça entra.** Termine essa peça antes de a próxima entrar. Ajustar várias na mesma rodada esconde qual está errada.
4. **Meça, depois posicione.** Coloque a peça por marcos da referência, em metros, e registre a posição num arquivo de colocações.
5. **Julgue em 3D.** Veja a sobreposição frontal na referência, o lado, três quartos e um close de cada contato. Bater só de frente não é posicionamento.
6. **Congele.** Peça aceita não se mexe mais. Se o suporte dela mudar (a túnica sob um cinto, por exemplo), refaça ou revalide o encaixe do que se apoia nele.

Cada passe abre a versão anterior e grava uma versão nova; nunca edite uma versão no lugar.

## Posicione cada tipo de peça

O movimento é sempre rígido. O que muda é o critério de posição.

| Peça | Como posicionar | Detalhe |
|---|---|---|
| Ombreira | Silhueta da referência nas vistas calibradas; profundidade medida no osso | Face externa para fora; mesmo fator de escala nos dois lados |
| Braçal | Eixo do antebraço | Costura virada para o corpo; comprimento de 55% a 65% do antebraço |
| Chapéu ou elmo | Faixa interna encostada na testa e na nuca | Olhos livres, sem anel de ar dentro da aba |
| Capa | Peça de ombro sobre os ombros, painel caindo dela por trás dos braços | Se vai virar tecido simulado, fica separada e sem corte |
| Item de mão no quadril (posição só visual) | Largura aparente nas vistas de frente, três quartos e lado | Gire até a capa ficar como na referência; aproxime da roupa sem entrar nela |
| Item de mão na pose de descanso | Atravessado na palma aberta, no ponto de pega | Sem cruzar a mão; os dedos fecham na pose do rig |
| Olhos e dentes separados | Dentro das órbitas, na mesma profundidade; arcadas atrás dos lábios fechados | Dentes escondidos se provam com render transparente |
| Broches e peças repetidas | Sobre a peça que fixam | Uma fonte, cópias rígidas idênticas, sem espelhar |

**Ombreira.** Abaixe por contato usando só a cúpula (os 45% superiores) contra o topo do ombro. A profundidade não vem da vista de lado, que é uma projeção: uma ombreira posicionada assim ficou de 3 a 5 cm atrás do ombro, com frente e costas aparentemente certas. Centre a peça sobre a cabeça do úmero, medindo no próprio corpo. Numa ombreira, a busca automática pela silhueta da referência levou a sobreposição de 0,69 para 0,83, com escala de 1,075.

**Item de mão no quadril.** Num humanoide de manto, a largura aparente do livro na referência era de 0,116 m de frente e 0,123 m de lado. Isso corresponde a um livro de 0,132 × 0,041 m girado 45° em torno do eixo vertical. Só girado, ele flutuava 2,3 cm à frente do quadril; recuado 2,5 cm, ficou a 4,6 mm do robe, sem encostar.

**Item de mão na pose de descanso.** A primeira posição de uma flauta atravessava a mão aberta (9,6 mm, 1.226 cruzamentos). Apoiada na palma, no ponto de pega, ela ficou a 0,76 mm e sem cruzar nada.

**Cinto.** O cinto faz parte da roupa do corpo e não é encaixado à parte. Ele também não leva acoplador: livro, espada e bolsa de uso são itens separados. Só um modelo que já tem cinto separado precisa de encaixe: o cinto abraça a camada logo abaixo dele (a faixa, não a túnica), com folga de 2 mm. A escala continua uniforme, porque um valor maior em Z distorce a argola e os furos.

### Pares, peças repetidas e cópias cortadas

O portão de encaixe rígido é a checagem que compara a peça montada com a fonte e mede o erro que sobra depois de uma única posição, rotação e escala uniforme. Três casos pedem um registro a mais, sem afrouxar o portão:

- **Par gerado junto.** Cada mão precisa do seu ângulo de pulso. Movido por duas transformações, um par de mãos reprovou por 56 mm. A solução é um arquivo de instâncias ao lado da cena: ele separa os componentes da fonte por um plano e dá a cada lado a sua escala uniforme, rotação e translação. O mesmo par passou com erro de 0,00003 mm. Espelhar continua reprovando.
- **Uma peça que aparece duas vezes.** O gerador devolveu um broche só, não o par das vistas. O disco entra duas vezes, como cópias rígidas idênticas, e o portão roda uma vez para cada uma.
- **Cópia com corte de cobertura.** A calça cortada dentro do cano da bota leva um mapa que liga cada vértice dela ao vértice da fonte. O portão usa o mapa para provar que nada além do corte mudou.

## Pivôs de itens de mão e de cabeça

**Regra:** item de mão tem a origem no centro da empunhadura; item de cabeça tem a origem no centro da faixa que assenta na cabeça, já no tamanho equipado. **Por quê:** o ponto de encaixe da mão no rig posiciona o item só com a palma e a orientação da mão, sem ajuste por personagem.

A convenção é eixo do item em +Z, rumo à ponta de uso; frente em −Y; transformada identidade; metros. Exemplos medidos:

| Item | Origem |
|---|---|
| Cajado | Meio da empunhadura de couro, a 1,31 m do pé |
| Varinha | Meio do cabo, a 4,7 cm do pomo |
| Livro | 1 cm para dentro da lombada, à meia altura |
| Chapéu | Centro da abertura, no tamanho equipado (escala de 0,78) |

Mudar pivô ou tamanho gera uma versão nova, por movimento rígido. Forma, UV, normais e texturas ficam idênticas.

## Mãos: da base ou geradas

### Mãos da base MetaHuman

**Regra:** num humanoide MetaHuman, a mão humana é a da própria base e entra só por translação, até o punho dela, na orientação da A-pose. **Por quê:** girar a mão para seguir uma manga a tira da pose de descanso e estraga o rig.

Uma tentativa girou cada mão cerca de 90 graus no punho, porque as mangas tinham sido geradas num braço mais alto que o do MetaHuman. A manga que não chega ao punho da base é defeito da roupa, e a roupa nasce da referência. A correção certa é redesenhar a referência sobre o render da base (Capítulo 3).

### Mãos geradas dentro das mangas

Mãos próprias da criatura, geradas junto com ela, podem girar para entrar na manga. Encaixe contra a abertura em 3D, não contra a silhueta de frente. Uma primeira tentativa casava com a referência na vista frontal (sobreposição de 0,79 e 0,76), mas em três quartos as mãos pendiam fora das mangas. A abertura da manga gerada ficava cerca de 7 cm à frente do plano do corpo.

1. Gire a mão em torno do próprio eixo até a orientação da referência: polegar para a frente e para dentro, dorso para fora.
2. Fixe a escala pelo comprimento da mão. A sobreposição sozinha escolheu 1,38, porque os dedos da referência estão dobrados e os gerados, retos.
3. Com o pivô no pulso, procure inclinação, posição lateral e profundidade em que o coto do antebraço fica dentro do tubo da manga. O critério usado: 11 de 12 raios perpendiculares ao antebraço batem no tecido a até 25 cm, e menos de 0,5% dos vértices da mão chegam a 4 mm dele.
4. Entre as posições que passam, fique com a mais parecida com a referência de frente.
5. Confira closes de cada ponta de manga: de fora, de dentro, de baixo e em três quartos.

O resultado aceito tem as mãos 7 a 8 cm à frente do plano do corpo, inclinadas 24° e 20°. A sobreposição com a referência caiu para 0,63 e 0,68, e mesmo assim o encaixe ficou certo.

## Anatomia coberta: corte numa cópia

**Regra:** a camada de dentro perde só as faces cobertas, numa cópia derivada que guarda o mapa de índices até a fonte. **Por quê:** no jogo, uma camada invisível não precisa existir, e a cópia preserva a fonte para outras montagens.

Um monstro permanentemente vestido só precisa da anatomia visível e das margens escondidas nas aberturas; não crie um corpo completo por baixo. O esqueleto da animação não depende disso. Cruzamento do corpo dentro de uma região coberta também não é motivo para rejeitar a roupa: num personagem, quatro camisas corretas foram rejeitadas por esse critério, e cerca de 10 horas se perderam.

Para cortar:

1. Alinhe toda a pilha de roupa no esqueleto, só com movimento rígido. Cortar com a túnica deslocada fatiou costelas na borda da lapela.
2. Corte só o que está além da primeira parede de pano, com a borda do corte cerca de 1,5 mm para dentro dele.
3. Mantenha uma margem de um anel de faces além do que nenhuma câmera vê.
4. Esconda a borda do corte sob a roupa, com sobreposição suficiente para as poses que a criatura vai fazer.

As aberturas de verdade permanecem: pescoço, punhos, barra, cavas, fendas. Pele visível nelas está correta; pele fora do pano intacto deve desaparecer. Confira o corte na pose de descanso e nas poses de amplitude, que levam cada junta ao limite do movimento. Repita depois do rig, porque uma cobertura medida só no descanso deixou de fora faces que uma pose de amplitude ainda mostrava.

### Crânio dentro do capuz

Quando a cabeça fura o capuz, quem perde faces é a cabeça. Cada vértice dela passa por três testes contra a montagem salva:

- **Atravessa:** o segmento do vértice até o centro do crânio cruza o capuz.
- **Coberto:** 3 de 5 raios saindo do centro do crânio pelo vértice encontram o capuz. A abertura do rosto nunca é coberta, então o rosto nunca é cortado.
- **Escondido:** menos de 3 de 160 raios do hemisfério externo escapam do capuz, da roupa e da cabeça. O resultado é suavizado por maioria num raio de 6 mm.

Saem os vértices que atravessam e também os cobertos e escondidos a mais de 2 cm de qualquer vértice mantido. Essa faixa de 2 cm é a margem sob a borda do capuz. No caso medido, saíram 43.355 de 616.508 faces.

A contagem de raios importa. O primeiro candidato daquela peça mantinha o vértice com um único raio escapando. Raios que passavam por pequenos rasgos do capuz deixaram pontos visíveis, e a margem em volta deles salvou 58.308 de 58.611 vértices escondidos: quase nada foi cortado. Conte raios e suavize antes de medir a margem. Depois confira com as faces de trás ocultas, como a engine desenha um material de um lado só.

## Revise o posicionamento com a referência ao lado, em números

**Regra:** toda revisão de encaixe usa pranchas com a referência ao lado da montagem salva (frente, lado, costas, três quartos), lê todos os closes de contato e pede correções em metros e graus. **Por quê:** olhando só a montagem, um revisor aprovou um chapéu empoleirado, uma capa atrás dos ombros e uma bota com a calça para fora do cano.

Use as mesmas câmeras, a mesma luz e o mesmo material em todas as versões (Capítulo 18). Reabra o arquivo salvo e inspecione a geometria gravada. A métrica apoia o olho e não o substitui: script que rodou até o fim ou bom escore não são aceite. Um defeito de construção também não se esconde com pintura, luz escura ou outra peça na frente.

Quem produz faz a revisão e pode pedir o olhar de outro modelo quando houver dúvida. O painel fica para o passo que já falhou duas vezes. Um defeito visível no enquadramento do jogo se corrige aqui; o que só aparece em close vira nota, e a peça avança.

O erro mais comum é fugir de um choque afastando a peça do seu marco. Num humanoide fantasiado, o chapéu tinha subido 45 mm para não cobrir o olho direito, e a capa tinha ido 12,8 cm para trás por causa de uma dobra alta nas costas da túnica. A correção trata a camada que causa o choque e devolve a peça ao marco:

| Peça | Correção rígida | Resultado |
|---|---|---|
| Chapéu | Desceu 19 mm, inclinou 5° para trás, escala de 0,97 | A faixa encosta na testa e na nuca; olhos livres por 6,9 mm |
| Capa | Escala de 0,95, trazida para cima dos ombros | Barra no meio da panturrilha; a dobra da túnica escondida dentro da capa foi cortada numa cópia derivada |

O que o movimento rígido não corrige, como uma gola fina no lugar do capuz enrolado, fica registrado como diferença da fonte.

## Audite a montagem inteira com uma cor por peça

Peças aprovadas uma a uma podem se cruzar quando ficam juntas. Num personagem de onze peças, todos os encaixes passaram sozinhos. Na primeira cena completa, a contagem de pares de triângulos cruzados deu 53.304 entre capa e túnica, 13.306 entre capa e calça, 13.190 entre túnica e calça e 7.688 entre capa e bota. Cada encaixe tinha sido julgado contra o suporte que existia naquele momento, e as pranchas mostravam tudo no mesmo cinza, onde o cruzamento não aparece.

**Regra:** antes de aceitar a montagem completa, e depois de todo encaixe que muda uma camada em que outras encostam, audite todas as peças juntas com uma cor chapada por peça. **Por quê:** só a cena com as posições finais mostra sobreposição, corte antigo e borda exposta.

1. Monte uma cena só, com todas as peças nas posições aceitas.
2. Dê a cada peça uma cor sólida, sem luz nem textura.
3. Conte os cruzamentos em cada par vizinho: túnica e calça, capa e túnica, capa e pescoço, chapéu e cabeça, mangas e mãos, bota e calça, equipamento e pano.
4. Renderize cada foco em close colorido, de fora, de frente e de trás.
5. Corrija todo cruzamento visível, ponta furando, corte antigo e borda exposta. A camada de dentro perde só as faces que furam a de cima, recalculadas a partir das fontes originais e contra as posições finais.

As contagens localizam o problema; quem julga são os closes. Pontas que entram de propósito em outra camada, como o pulso no punho da manga, também se cruzam.

## Salve e aceite a montagem antes do low

Num modelo de várias peças, a montagem completa dos highs precisa estar salva e aceita antes de qualquer low, UV, bake ou pintura. O G1, o portão visual do high, olha cada geração (Capítulo 5); este aceite olha o conjunto.

O registro guarda, por peça: arquivo, versão e hash (a impressão digital do arquivo), dimensões, transformação, lado anatômico, posição de uso e fixação. A revisão usa frente, costas, os dois lados e três quartos de frente e de trás, mais closes das articulações, aberturas e contatos. Toda correção decidida desde a última montagem precisa estar numa fonte registrada. Uma correção que ficou só no rascunho já fez três montagens seguidas usarem as peças antigas (lição 72).

Com o primeiro candidato sem defeito que bloqueie, pare de ajustar e siga para o low. O polimento depois disso não muda a decisão.

## Armadilhas

- **Peça certa de frente e errada de lado.** A profundidade foi lida numa projeção 2D. Meça no osso ou na abertura, em 3D, e confira em três quartos.
- **Peça empoleirada ou afastada do corpo.** Alguém desviou de um choque movendo a peça. Volte ao marco e trate a camada que causa o choque.
- **Corte que fatia anatomia visível.** O corte veio antes do alinhamento, ou foi calculado contra uma versão anterior da camada de cima. Alinhe tudo e recalcule a partir da fonte.
- **Envio reprovado porque o portão mudou.** O controlador de produção fixa a versão do portão quando a tentativa abre. Troque a ferramenta só sem tentativa aberta.
- **Espessura que não existe.** Mostrar os dois lados de uma superfície parece forro. Inspecione aberturas e bordas antes de declarar que há camada interna.

Checklist desta etapa: [Apêndice B, item B.7](B-checklists.md).

Onde está o código: [`Pipeline/qa/gate_rigid_fit.py`](../../Pipeline/qa/gate_rigid_fit.py) · [`Pipeline/archive/blender/qa/assembly_overlap_audit.py`](../../Pipeline/archive/blender/qa/assembly_overlap_audit.py) · [`Pipeline/assembly/place_by_reference_views.py`](../../Pipeline/assembly/place_by_reference_views.py) · [`Pipeline/archive/blender/assembly/equip_pivot.py`](../../Pipeline/archive/blender/assembly/equip_pivot.py) · [`Pipeline/qa/covered_regions.py`](../../Pipeline/qa/covered_regions.py)
