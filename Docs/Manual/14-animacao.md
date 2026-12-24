# Capítulo 14 — Animação: o conjunto de montaria

Esta etapa dá à criatura os movimentos que um jogo em terceira pessoa pede, como se alguém a controlasse ou montasse nela. A saída não é só um grupo de clipes. É um conjunto medido, com velocidade, taxa de giro e marcadores declarados, que a engine monta sozinha. As medidas vêm de um quadrúpede com seis tentáculos, de 2,5 m de altura, que recebeu o conjunto inteiro; o texto o chama de quadrúpede com cadeias.

| Ficha da etapa | |
|---|---|
| Entra | O rig com pesos, aprovado no teste de amplitude (Capítulo 13) |
| Sai | Os clipes, a folha de revisão de cada um e o registro com velocidades, giros, marcadores e linha d'água, para o Animation Blueprint (Capítulo 15) |
| Rota C (criatura fechada) | O conjunto inteiro, escrito sobre o esqueleto da criatura |
| Rota P (equipamento) | Não se aplica: a peça segue o corpo do jogador |
| Verificação | Medição de todos os clipes; as folhas de revisão e a engine julgam a aparência |

## O conjunto e o motivo dele

**Regra:** toda criatura sai com o mesmo conjunto de clipes. **Por quê:** com um padrão, a criatura chega pronta para um jogo de verdade, e um mesmo gerador monta o Animation Blueprint, o controlador de animação da Unreal, de todas elas.

| Grupo | Clipes |
|---|---|
| Parado | `idle` e as quebras do parado: `stretch` (espreguiçada), `idle_look` (olha em volta), `idle_sniff` (fareja e raspa o chão), `idle_roar` (ruge) |
| Locomoção | `walk`, `walk_backward`, `walk_turn_left/right`, `run`, `run_turn_left/right`, `turn_left/right` (giro no lugar) |
| Passagens | `walk_start`, `run_start`, `walk_stop`, `run_stop`, `walk_to_run`, `run_to_walk` (seção Transições) |
| Nado | `swim_idle`, `swim_forward`, `swim_turn_left/right` |
| Pulo | `jump_start`, `jump_loop`, `jump_land` |
| Combate | cinco ataques ou mais, sustos (`flinch_*`), `hit_reaction`, quedas (`knockdown_*`) |
| Morte | `death`, uma só, bem feita |
| Sono | `sleep_enter`, `sleep_loop`, `sleep_exit` |

**Regra:** as quebras do parado e os ataques têm várias versões; a locomoção e a morte têm uma só. **Por quê:** um parado sempre igual cansa. Caminhada, corrida e curvas podem ser padrão, porque ali o jogador olha para onde vai. Na morte, uma animação caprichada vale mais que cinco medianas.

**Regra:** cada clipe é escrito sobre o esqueleto medido da criatura. **Por quê:** quem vende o que produz não pode depender de animação alheia. Olhar animações de outros títulos como referência é permitido; copiar clipe, curva ou chave, não.

## Como um clipe é escrito

Um clipe é uma lista, quadro a quadro, da rotação de cada osso, em graus, mais a translação da pelve. São 30 quadros por segundo. Nada é escalado, e só a pelve se move. O clipe nasce em código, sobre os ossos lidos do rig, e é medido no mesmo passo.

- **No lugar.** A criatura anda sem sair da origem. O pé apoiado corre para trás na velocidade declarada, e o jogo move o ator. Quem viaja, como no bote ou na queda, também fica no lugar, com a distância por quadro numa curva ao lado do clipe.
- **Pernas resolvidas.** O dedo de cada pata segue exatamente o caminho desenhado. O último osso da perna mantém a inclinação escrita, e os três de cima fazem as menores rotações que o alcançam. A perna nunca passa de 98,5% do comprimento. Como o cálculo parte da pose de descanso em todo quadro, um caminho fechado dá um laço fechado.
- **Pose de partida.** Todo clipe parte de uma mesma pose, que pode corrigir pequenos desvios do high: a mandíbula abre mais 7° e as cadeias sobem para a vertical, por exemplo, quando o high aceito tem a boca mais fechada e as cadeias mais deitadas que as referências.

## Locomoção

### Ordem dos passos e faixas

| Clipe | Velocidade | Fração de apoio | Ordem dos passos (início do apoio, de 0 a 1) |
|---|---|---|---|
| `walk` | 130 cm/s | 0,60 | traseira esquerda 0; dianteira esquerda 0,25; traseira direita 0,5; dianteira direita 0,75 |
| `run` | 400 cm/s | 0,46 | traseira esquerda 0; dianteira direita 0,04; traseira direita 0,5; dianteira esquerda 0,54 |
| `walk_backward` | −70 cm/s | 0,62 | a da caminhada invertida no tempo, com passos curtos |

A fração de apoio é a parte do ciclo em que a pata está no chão. O ciclo é o mais longo em que cada pata alcança o apoio inteiro, com o corpo abaixado o mínimo possível. A medição exige estas faixas:

| Família | Ciclo | Fração de apoio |
|---|---|---|
| Caminhada | 0,6 a 2,0 s | 0,52 a 0,66 |
| Corrida | 0,5 a 1,4 s | 0,41 a 0,57 |
| Giro no lugar | 0,5 a 1,4 s | 0,5 a 0,8 |
| Nado | 0,8 a 2,5 s | não se aplica |

Na medição do quadrúpede com cadeias, a caminhada tem 27 quadros (0,9 s) e apoio entre 0,59 e 0,63. A corrida tem 15 quadros (0,5 s) e apoio entre 0,47 e 0,53. Nas duas, a pata apoiada corre exatamente na velocidade declarada.

### Curvas

Numa curva, o jogo move o ator para a frente e o gira ao mesmo tempo. A pata apoiada, que fica parada no mundo, precisa então girar em volta do centro da curva dentro do clipe. Esse centro fica ao lado da raiz, a uma distância igual à velocidade dividida pela taxa de giro. As patas de dentro dão passos mais curtos, as de fora, mais longos, e o corpo se curva e se inclina para dentro. No ar, a pata sai do caminho de apoio e volta a ele na mesma velocidade, sem tranco.

| Clipe | Velocidade | Taxa de giro declarada |
|---|---|---|
| `walk_turn_left/right` | 130 cm/s | 60°/s |
| `run_turn_left/right` | 400 cm/s | 90°/s |
| `turn_left/right` (no lugar) | 0 | 60°/s, 30° por passo |

Se uma pata não alcança o arco, a taxa cai de 15 em 15°/s até caber, e o registro do clipe guarda a taxa usada. No giro no lugar, as patas dão a volta na raiz uma após a outra, em passos curtos, com o corpo torcido para o lado do giro.

**Regra:** nos clipes, taxa de giro positiva é para a esquerda da criatura. **Por quê:** é a nossa convenção, e ela é o oposto da Unreal, onde o giro positivo é para a direita. A inversão acontece num lugar só, no gerador do Animation Blueprint (Capítulo 15).

## Nado, pulo e ligações

**Nado.** Não há chão. O corpo flutua com a frente alta e a cabeça erguida, a coluna ondula e as cadeias flutuam, deitando para trás quando a criatura avança. As patas remam por baixo: alcançam a frente, puxam para baixo e para trás, dobram e voltam por cima. Cada clipe declara a linha d'água, a altura em que o jogo segura a superfície. Ela fica 2% da altura da criatura abaixo do topo mais baixo do dorso e pelo menos 4,5% abaixo do topo da cabeça.

**Pulo.** São três partes, para o jogo decidir quanto tempo a criatura fica no ar. No início, ela afunda sobre as pernas e empurra, com as traseiras saindo do chão por último. O laço segura o salto. Na chegada, as patas da frente tocam primeiro, as de trás dois quadros depois, e o peso afunda antes de subir para o parado.

**Ligações.** Um clipe avulso declara a pose que precisa encontrar no começo ou no fim. A espreguiçada, o pulo, o sono, as quedas e a morte partem da pose inicial do parado, e os que voltam terminam nela. A diferença aceita é de 0,0001 da altura da criatura.

**Marcadores** são eventos no tempo do clipe que o jogo escuta, para tocar som, aplicar dano ou ligar a física:

| Marcador | Onde |
|---|---|
| `footstep_<pata>` | Um por pata em cada ciclo de locomoção e onde cada pata toca o chão nos clipes avulsos |
| `contact` | Um por ataque, entre 0,35 e 0,60 do clipe |
| `takeoff` | Em `jump_start`, onde a criatura deixa o chão |
| `land` | Onde o corpo bate no chão nas quedas; em `jump_land`, onde as patas da frente tocam |
| `body_fall` | Em `death`, a cada batida pesada do corpo no chão |
| `remove_collidability` | Em `death`, cerca de 0,15 s depois do golpe: o corpo para de bloquear quem passa |

## Transições

**Regra:** a passagem de um clipe para o outro é parte da animação, e é medida como ela. **Por quê:** é a passagem que faz a criatura parecer viva. Num conjunto em que cada clipe passava na própria medição, a primeira cena montada saiu dura: o defeito estava entre eles.

Misturar parado, caminhada e corrida num controle só não resolve. A mistura de duas poses não tem peso nem primeiro passo, e uma pata chegava a escorregar 88 cm do parado até a corrida. Além disso, a caminhada e a corrida apoiam as patas em ordens opostas: no meio da mistura, a criatura anda de um jeito que não existe.

**Sair, parar e trocar de ritmo são clipes.** Eles se chamam passagens:

| Passagem | O que se vê | Versões |
|---|---|---|
| `walk_start`, `run_start` | O peso vai para as patas de trás, o corpo empurra, e só então a primeira pata sobe | 1 de cada |
| `walk_stop`, `run_stop` | O peito mergulha sobre as patas da frente, passa um pouco do ponto, volta e assenta | 4 de cada |
| `walk_to_run`, `run_to_walk` | As patas da frente mudam de tempo ao longo de uma passada | 4 de cada |

As quatro versões existem porque a ordem de parar pode chegar em qualquer ponto da passada. O jogo escolhe a versão feita para o quarto da passada em que a criatura está, e as patas que estão no chão são as mesmas do clipe.

A passagem é escrita sobre o chão do jogo. O corpo ganha ou perde velocidade num ritmo constante (186 cm/s² na caminhada, 444 cm/s² na corrida), e cada pata fica no seu lugar até dar o próprio passo. O jogo precisa usar esses mesmos números; por isso o gerador do Animation Blueprint os entrega ao componente de movimento.

**Onde dois clipes se encontram, corte; no resto, inércia.** A passagem termina na mesma pose e na mesma velocidade do laço, então ali não se mistura nada. Num susto, num ataque ou numa quebra do parado, o clipe muda de repente, e o corpo continua o movimento que tinha enquanto o novo assume. Na Unreal, quem faz isso é o nó Dead Blending. Para voltar de um ataque, 0,25 s: com 0,30 s, a pata da mordida era arrastada 28 cm.

**O que a medição exige:**

| Checagem | Passa quando |
|---|---|
| Encontro com o laço | Mesma pose, e no máximo 1,0 m/s de diferença na velocidade de um osso |
| Tranco | Nenhum longe do momento em que uma pata toca ou deixa o chão |
| Congelamento | No máximo 2 quadros parados |
| Patas | Os mesmos limites de escorregar e de arrastar dos outros clipes |

A troca inteira também é medida, antes e depois, com as fórmulas da engine: o maior salto de velocidade de um osso entre dois quadros e quanto a pata apoiada anda no chão. Com as passagens, a pior pata do parado para a corrida caiu de 87,8 cm para 4,9 cm, pelo cálculo.

**Regra:** julgue uma transição em quadros seguidos, nunca em imagens soltas. **Por quê:** cada quadro de um tranco é uma pose boa; o defeito só aparece no quadro seguinte.

**Cutscene não é jogo.** Numa cutscene a criatura faz uma atuação só, contínua, escrita para aquelas câmeras. Colar clipes de jogo um no outro deixa a emenda à vista.

**Ainda aberto.** O giro no lugar não tem clipe para começar nem para parar, e a pata escorrega 12 cm na entrada e 26 cm na saída. Um ataque de corpo inteiro no meio da corrida também não se resolve com mistura; precisa de um ataque feito para o corpo em movimento.

## Cadeias: erguidas são onda, soltas são corda

Tentáculo, cauda e qualquer cadeia de ossos têm dois regimes. Erguida por músculo, a cadeia se move por conta própria. Solta, ela obedece ao peso.

### Cadeia erguida: uma onda que viaja, com massa

Com a mesma rotação em todos os ossos, quase em fase, o tentáculo balança como uma vara (lição 54). O que dá vida é uma onda:

- ela viaja da base para a ponta, com cerca de um comprimento de onda ao longo da cadeia, de modo que o tentáculo dobra em S;
- uma onda mais fina corre por cima, no dobro da frequência;
- o giro lateral vem um quarto de período atrás do giro de frente, e a curva roda em volta da cadeia;
- a amplitude cresce da base (30%) para a ponta (100%);
- cada fileira e cada lado têm fase própria, para as seis cadeias não andarem juntas;
- o clipe contém ciclos inteiros, para o laço fechar.

Os clipes avulsos que partem do parado e voltam a ele mantêm essa ondulação, somada como diferença sobre o primeiro quadro. O tentáculo nunca congela no meio de uma espreguiçada ou de um pulo.

Nos golpes, a cadeia também tem massa. Cada osso é um pêndulo amortecido que volta à direção escrita, mais firme na base e mais mole na ponta. O golpe desce pela cadeia, e a ponta chicoteia e recua sozinha. No golpe de tentáculo, a criatura empina, ruge e enrola as cadeias; depois as fileiras chicoteiam uma a uma. Na mordida, há um agachamento fundo, a mandíbula escancarada, o bote e uma sacudida de cabeça. Um ataque sem essa preparação passa na medição e parece fraco.

Cada ataque a mais precisa de um motivo no combate, e não só de outra pose. Estes se separam por alcance, altura e ritmo:

| Ataque | O que faz | Duração |
|---|---|---|
| `attack_lash` | Empina e chicoteia as fileiras por cima dos ombros | 2,0 s |
| `attack_bite` | Agacha, dá o bote e sacode a presa | 1,8 s |
| `attack_claw_left` | Gancho da pata esquerda, da esquerda para a direita, com o tronco girando atrás | 1,6 s |
| `attack_claw_right` | Ergue a frente e desce a pata direita com o peso todo, um passo adiante | 1,8 s |
| `attack_stab` | As duas cadeias da frente recuam em S e espetam, uma depois da outra; é o rápido | 1,2 s |
| `attack_sweep` | Todas as cadeias varrem a frente, da direita para a esquerda, por cima da cabeça baixa | 2,1 s |
| `attack_pounce` | Salta sobre o alvo; é o único que viaja (2,6 m) | 2,3 s |

Quando a pata cruza a frente do corpo, meça a distância dela até a cabeça, quadro a quadro. No gancho, a garra passava a menos de 1 cm da boca aberta em dois quadros. A cabeça passou a subir, a boca a fechar e a pata a passar mais baixo.

### Cadeia solta: uma corda sobre o corpo e o chão

Sem músculo, o pêndulo por osso falha. Cada osso cai sozinho, não sente o peso dos que vêm depois, e a cadeia para em arco, apoiada na ponta, como a perna de uma aranha (lição 58).

No sono, na morte e nas quedas, a cadeia é simulada como corda, e deita no que houver embaixo. Isso vale também na morte, em que o corpo é escrito à mão:

- **Comprimento e dobra puxam para os dois lados.** A ponta pesa na base, e a base segura a ponta. Cada junta dobra até 42°, e a base sai do corpo dentro de um cone de 34°, para o tentáculo não quebrar na raiz.
- **O contato é com o que a câmera vê:** a pele do corpo já na pose, o chão e as outras cadeias.
- **Atrito baixo, 0,3.** Com 0,7, a ponta grudava onde encostava, e o arco voltava.
- **O contato não devolve o empurrão.** Sem esse cuidado, uma cadeia chegou a saltar 23,5 cm em um quadro.
- **Cada cadeia tem o seu enrolado.** Uma em volta da cabeça, outra atravessada no dorso, outra nas costelas. Duas iguais já parecem cópia.
- **O músculo solta aos poucos.** Ele leva a cadeia para baixo e só depois desliga, da base para a ponta.

## Quedas: escreva o golpe, simule o resto

Queda é o clipe em que a criatura é derrubada e se levanta: `knockdown_forward` e `knockdown_back`.

**Regra:** numa queda, escreva o clipe só até o golpe e simule o corpo dali até o chão. **Por quê:** um corpo derrubado cede junta por junta, e cada parte para quando o chão a para. Escrito quadro a quadro, ele segura a pose (lição 55).

O tronco e as pernas viram corpos rígidos a partir do momento em que as pernas cedem, e o resultado da simulação é gravado de volta nos ossos do clipe. No jogo, ele é um clipe comum, sem custo de física.

O que entra na simulação:

- **Corpo medido.** Massa, inércia e pontos de contato vêm da malha de cada osso, contados em células cheias. Uma pele aberta, como a da asa, não pesa nada. As massas entram como são: comprimir a diferença entre tronco e pata deixava cabeça e membros com o dobro do peso relativo.
- **Juntas de um lado só.** Joelho, cotovelo, jarrete e punho dobram para um lado e quase nada para o outro.
- **Músculo que enfraquece.** Cada junta tem uma mola que puxa para a pose escrita, amortecida contra tudo o que pende dela. A criatura está viva: o músculo perde força, mas não some.
- **Tendão e atrito.** O jarrete dobra junto com o joelho. Tudo o que não é tronco escorrega mais que ele: um membro que gruda onde encosta vira uma escora, e o corpo para ajoelhado.
- **Carne frouxa.** O que sobra depois do músculo é uma puxada leve para o membro meio dobrado. Sem ela, a pata para reta, como a de um boneco.
- **O golpe é uma velocidade.** A queda começa com um empurrão e um giro dados ao corpo inteiro. Ninguém escreve a derrapagem; a distância dela vira o deslocamento do clipe.
- **Batente sem ricochete.** Chão, membros e limites das juntas só param o movimento; nunca o devolvem. Se a correção do limite virar velocidade, a junta quica no próprio batente e o corpo treme sem parar (lição 59).

O corpo é calculado pelas juntas: as incógnitas são a velocidade da bacia e um giro por junta. Assim, nenhuma junta pode abrir. O método anterior calculava cada osso solto e depois os puxava de volta uns aos outros; os ossos se separavam até 40 mm, o tronco dobrava até 68 graus e a criatura parecia de borracha.

| Pior caso de sete quedas simuladas | Antes | Depois |
|---|---|---|
| Dobra do tronco | 67,8° | 27,7° |
| Vaivéns acima de 3° por junta | 25,8 | 3,9 |
| Do impacto ao repouso | 2,4 s | 1,6 s |
| Abertura entre ossos | 39,8 mm | 0 |

**Regra:** meça a queda e depois olhe. **Por quê:** uma versão com o tronco rígido passou em todas as medidas e ainda parecia errada, ajoelhada e com a garupa erguida.

### A costura entre a física e a animação

Nas quedas, a simulação termina no meio do clipe, e a animação escrita assume para levantar a criatura. Esse quadro é a costura, e é onde o defeito aparece. Numa versão antiga, a boca saltava 34 cm em um quadro. O passo que ergue a cabeça quando ela atravessa o chão não tinha efeito dentro do trecho simulado; repetia a correção e despejava tudo no primeiro quadro livre (lição 60).

**Regra:** nada que corrige a pose age sobre um quadro simulado, e o que vem depois começa do zero. **Por quê:** a costura só é invisível se a primeira pose escrita for a última simulada.

## A morte: uma só, escrita do golpe ao repouso

**Regra:** cada criatura tem um clipe de morte, `death`, animado do golpe até o corpo parado, sem física e sem ragdoll. **Por quê:** ragdoll é o corpo que deixa de seguir a animação e cai pela física do jogo. Mortes entregues a ele, ou simuladas em várias direções, passaram em todas as medidas e foram recusadas por parecerem moles e sem história.

Ela conta o que acontece, em cinco tempos:

1. **O golpe.** O corpo inteiro responde em até 0,2 s.
2. **A tentativa de se segurar.** Passos, ou um membro que ampara o peso.
3. **Algo cede,** e a criatura fica ali um instante.
4. **Um último esforço,** mais fraco que o primeiro. Dê esse esforço à parte que carrega a criatura: asa, mandíbula, cadeias. É isso que faz mortes com os mesmos cinco tempos parecerem diferentes.
5. **A queda.** A massa toda desce; a parte pesada bate primeiro, membros, cabeça e cauda chegam depois, e as coisas pequenas se acomodam.

| O que conferir | Critério |
|---|---|
| Duração | 3,5 a 5 s nas leves, 5 a 6,5 s nas pesadas; pelo menos o último 0,5 s é só acomodação |
| Fim | Morta de verdade: fora dos pés, cabeça no chão, mandíbula solta, nada segurando pose contra o peso |
| Lugar | Cai a até um comprimento de corpo de onde estava |
| Começo | Parte do quadro 0 de `idle`, com a velocidade dele; não se liga a nada no fim |
| Contatos | Pé com peso não desliza; o corpo não entra no chão mais que 2 cm; nenhum tranco entre quadros |

**Criatura grande desaba no centro, nunca de lado.** Grande é pesada e larga sobre as pernas, a partir de uns 3,5 m. O último esforço ergue a frente, as pernas de trás saem primeiro e a garupa bate, a frente desce reta depois dela, a cabeça por último. O corpo termina de barriga, no próprio eixo, com até uns 8° de inclinação. Um corpo que tem a barriga a poucos centímetros do chão não tem de onde cair: ele precisa subir antes. O corpo fino sobre pernas compridas pode cair de lado.

**Julgue primeiro numa folha de quadros numerados, da câmera do jogo, e só depois pelos números.** Uma morte que passou em todas as medidas ficava três segundos parada diante dessa câmera. E meça em todos os quadros, não em amostras: um pico entre duas amostras passa sem ser visto.

As cadeias soltas e os sacos moles seguem o corpo com a corda da seção anterior. Alguns scripts de família ainda sabem simular mortes por direção; não os use para isso.

## Nenhuma pata desliza

**Regra:** uma pata que toca o chão fica onde está até dar o próprio passo: sobe, é levada pelo ar e apoia. **Por quê:** é o deslize que denuncia o boneco. Isso vale para levantar, deitar, espreguiçar e voltar ao parado, não só para andar.

Uma versão antiga das quedas arrastava as patas de 31 a 117 cm pelo chão, e a checagem não via, porque só olhava patas declaradas como apoiadas (lição 56). Hoje a medição soma quanto cada pata anda no mundo enquanto está encostada no chão, declarada ou não. Acima de 2,5% da altura da criatura, reprova: 6,2 cm numa criatura de 2,5 m.

### Levantar por passos

Para levantar, a criatura faz o que um animal faz: rola sobre a barriga, recolhe as pernas de trás, apoia as da frente, ergue a frente e depois a traseira, e se sacode.

Levar a pata em linha reta, de onde caiu até onde apoia, não funciona. A linha passa por dentro do quadril, a perna encolhe ao máximo e o joelho vira para o outro lado, com saltos de até 69,5 cm em um quadro (lição 57). O passo certo tem três partes:

1. **O caminho é das juntas, não da pata.** Cada junta vai da dobra que tinha caída até a dobra que terá em pé, e a perna se recolhe ao lado do corpo.
2. **A pata chega por cima.** Ela está sobre o lugar aos 80% do passo e só então desce, com o punho pendurado, na frente, ou o joelho mais dobrado, atrás.
3. **O corpo abre espaço.** Se a perna recolhida ainda atravessaria o chão, é o corpo que sobe, num impulso só, que começa antes de a perna precisar.

Quando a pata apoia, o cálculo comum das pernas assume.

## Parado, sono e espreguiçada

**Parado.** Um parado que passa nos números ainda pode parecer duro. Um bom exemplo dura 4 s. O peso rola de um lado para o outro uma vez por laço, e a rolagem sobe pela coluna até a cabeça, com um atraso por osso. A cabeça inclina e olha em volta. Há duas respirações por laço e um rosnado rápido.

**Sono.** A criatura deita de barriga, com as patas dobradas por baixo e o corpo um pouco virado sobre um quadril. O laço (8,67 s) é a própria simulação: três respirações erguem as costelas, e as cadeias soltas sobem e descem com elas; duas têm um espasmo de sonho, e uma pata chuta. O clipe de deitar termina no primeiro quadro desse laço, então não há emenda. 
**Espreguiçada.** Ela usa o corpo inteiro, em 4,9 s. As patas da frente andam para longe, o peito vai ao chão com o quadril alto, vem um tremor com bocejo, e as cadeias esticam para a frente. Depois a criatura se puxa para a frente, com o dorso côncavo, e estica uma perna de trás no ar. As patas voltam em passos, e uma sacudida corre da cabeça ao quadril.

**Quebras do parado.** São clipes avulsos que saem do primeiro quadro do parado e voltam a ele, então entram a qualquer momento. Em `idle_look` (5,2 s), algo se mexeu: a cabeça olha para um lado, inclina, vira para o outro e fica num rosnado; o olhar puxa pescoço, peito e quadril, nessa ordem, e uma pata dá um passo. Em `idle_sniff` (5,7 s), o focinho corre rente ao chão com fungadas curtas, a pata raspa duas vezes e vem um bufo. Em `idle_roar` (4,0 s), a criatura puxa o ar, joga a cabeça para cima e ruge, com as cadeias abertas em leque e as pontas tremendo.

## A medição de cada clipe

A ferramenta escreve todos os clipes, mede cada um nos ossos avaliados e reprova o que sai destas faixas:

| Checagem | Passa quando |
|---|---|
| Laço fecha | Último quadro igual ao primeiro (diferença até 0,0001 da altura) |
| Cadeias vivas | Todo osso de toda cadeia se move; a raiz não gira |
| Pata apoiada não escorrega | Anda no máximo 0,3 cm por quadro no mundo (fora do nado) |
| Pata não é arrastada | Encostada no chão, anda no máximo 2,5% da altura até o próximo passo (fora do nado) |
| Costura da física | No quadro em que a animação assume, nenhum osso do corpo anda mais de 4% da altura |
| Malha não afunda | Nenhum ponto mais de 4 cm abaixo do chão (fora do nado) |
| Velocidade e giro | Pata apoiada entre 0,90 e 1,10 do declarado; na curva, em volta do centro dela |
| Passos | Um contato e um marcador `footstep` por pata em cada ciclo |
| Nado | Dorso acima da linha d'água; cabeça pelo menos 4% da altura acima dela |

As durações também têm faixa:

| Clipe | Duração |
|---|---|
| Ataque | 0,8 a 2,4 s |
| Susto / reação a golpe | 0,5 s / 0,5 a 1,0 s |
| `death` | 3,5 a 6,5 s, conforme o peso |
| Queda (`knockdown`) | 2,0 a 4,5 s |
| `jump_start` / `jump_loop` / `jump_land` | 0,2 a 0,5 / 0,3 a 1,5 / 0,3 a 0,7 s |
| `stretch` / parado e quebras (`idle*`) | 2,5 a 5,0 / 2,0 a 6,5 s |
| `sleep_enter` / `sleep_loop` / `sleep_exit` | 1,5 a 5,0 / 2,0 a 10,0 / 1,5 a 3,0 s |

No quadrúpede com cadeias, o conjunto inteiro passa em tudo. O limite de arrasto de pata nele é 6,2 cm, e o maior valor é 6,0 cm, no bote, em um único quadro: o do pouso. Nas quedas e no sono, o arrasto é zero. As quedas e a espreguiçada, em números:

| Clipe | Duração | Física até | Impacto | Passo na costura | Maior passo de um osso em um quadro |
|---|---|---|---|---|---|
| `knockdown_forward` | 96 quadros (3,2 s) | quadro 40 | quadro 26 | 3,9 cm | 18 cm |
| `knockdown_back` | 99 quadros (3,3 s) | quadro 43 | quadro 13 | 1,7 cm | 25 cm |
| `stretch` | 148 quadros (4,9 s) | não usa | não se aplica | não se aplica | 19 cm |

**Regra:** a medição reprova, mas não aprova. **Por quê:** ataques fracos e um parado duro já passaram em todas as faixas. Peso, intenção e molejo se julgam nas folhas de revisão, com uma fileira de lado e outra de três quartos por clipe, e na engine.

## A IA de animação da engine

A Unreal 5.9 trouxe plugins experimentais de animação por IA: `AnimGen`, `Kimodo` e `Locomotor` aparecem na instalação. O modelo Kimodo, da NVIDIA, gera movimento para esqueletos humanos e de robô, segundo a documentação dele. Para um quadrúpede de seis tentáculos, não serve. Os outros dois não foram avaliados. Num humanoide, vale reabrir a pergunta.

## Armadilhas

- **Tentáculo como vara ou como perna de aranha.** Erguido, falta a onda que viaja; solto, falta a corda. Escolha o regime antes de escrever.
- **Curva com a pata escorregando.** A pata apoiada está andando reto. Ela precisa girar em volta do centro da curva.
- **Checagem que confia na declaração.** Um arrasto passou porque só se mediam patas marcadas como apoiadas. Meça o que a pata faz, não o que o clipe diz que ela faz.
- **Tranco no meio da queda.** Alguma correção de pose agiu sobre quadros simulados. Tire o trecho simulado de todas elas.
- **Criatura virando para o lado errado.** O sinal do giro foi invertido duas vezes, ou nenhuma. Inverta só no gerador do Animation Blueprint.
- **Ferramenta provada numa criatura só.** Um tremor no corpo caído não aparecia na criatura de verdade, e sim no quadrúpede sintético dos testes. Prove nos dois.

Checklist desta etapa: [Apêndice B, item B.14](B-checklists.md).

Onde está o código: [`Pipeline/rig/README.md`](../../Pipeline/rig/README.md) · [`Pipeline/rig/chain_quadruped_clips.py`](../../Pipeline/rig/chain_quadruped_clips.py) · [`Pipeline/rig/chain_quadruped_passages.py`](../../Pipeline/rig/chain_quadruped_passages.py) · [`Pipeline/rig/motion_continuity.py`](../../Pipeline/rig/motion_continuity.py) · [`Pipeline/rig/chain_quadruped_variants.py`](../../Pipeline/rig/chain_quadruped_variants.py) · [`Pipeline/rig/limp_body.py`](../../Pipeline/rig/limp_body.py) · [`Pipeline/rig/limp_rope.py`](../../Pipeline/rig/limp_rope.py) · [`Pipeline/rig/chain_quadruped_anim_stage.py`](../../Pipeline/rig/chain_quadruped_anim_stage.py) · [`Pipeline/rig/chain_quadruped_anim_blender.py`](../../Pipeline/rig/chain_quadruped_anim_blender.py) · [`Pipeline/rig/tests/test_chain_quadruped_clips.py`](../../Pipeline/rig/tests/test_chain_quadruped_clips.py)
