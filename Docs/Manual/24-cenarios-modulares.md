# Capítulo 24 — Cenários modulares: do conceito a um lugar onde se anda

Um cenário grande não é modelado de uma vez. Ele é montado com blocos que se encaixam: uma sala, uma escada, um vão de ponte. Este capítulo mostra como sair de uma imagem de conceito e chegar a uma masmorra inteira na Unreal, com alturas, luz, criaturas e um personagem que anda por ela. No fim, o que muda num mapa aberto.

| Ficha da etapa | |
|---|---|
| Entra | A imagem de conceito, o tema, as criaturas do lugar, a câmera do jogo e o tamanho do grupo de jogadores |
| Sai | Um level com blocos reutilizáveis, as regras que o constroem, uma foto por sala e o documento do plano |
| Quem decide | O dono escolhe o conceito e joga; as decisões técnicas são de quem produz |
| Verificação | O plano passa na checagem, um caminhante automático percorre tudo e cada sala é vista pela câmera do jogo |
| Tempo | Não medido |

## O level é escrito, não colocado à mão

As pedras não são arrastadas uma a uma. O cenário nasce de três camadas de texto:

1. **Gramática.** Diz como pedras soltas viram piso, parede, escada, pilar, arco e corrente.
2. **Blocos.** Cada sala é uma receita curta que usa a gramática.
3. **Plano.** Diz qual sala encosta em qual, e em que altura.

Com isso, um pedido como alargar os corredores vira um número mudado num lugar só, e o level inteiro é construído de novo. Também dá para conferir tudo antes de abrir a engine.

## Escreva os números do jogo antes da primeira pedra

A câmera e o tamanho do grupo mandam no tamanho de tudo. Anote estes valores antes de desenhar qualquer sala:

| Medida | Valor usado, com câmera a 19 m e cinco jogadores |
|---|---|
| Inclinação da câmera | Cerca de 52 graus para baixo |
| Porta comum e porta grande, vão livre | 7,2 m e 10,8 m |
| Da linha de caminhada ao obstáculo mais próximo | 3,7 m |
| Passagem estreita de propósito | 3,5 a 4,5 m, curta |
| Arena do chefe | 64 m de diâmetro |
| Desnível entre andares vizinhos | Múltiplos de 2 m |

**Regra:** a largura vem do grupo, não do olho. **Por quê:** a primeira versão de uma masmorra parecia boa nas imagens e ficou apertada assim que alguém andou nela.

## Defina como os blocos se encaixam

Cada bloco tem **soquetes**: os pontos de porta, com posição, altura, tipo e direção. Dois blocos se unem quando os soquetes ficam no mesmo ponto e na mesma altura, são do mesmo tipo e olham um para o outro.

- Use uma grade fixa. Aqui, células de 4 m e encaixe a cada 2 m.
- Use poucos tipos de porta. Dois bastaram.
- Faça paredes altas do lado de lá e muretas do lado da câmera. Assim ela sempre enxerga a sala.
- Um bloco girado é construído de novo para a câmera. Girar o bloco pronto põe a parede alta na frente do jogador.

## Desenhe o caminho

Liste as salas em ordem e dê a cada uma **um acontecimento**: uma escadaria, uma ponte quebrada, uma sala inundada. Se duas salas têm a mesma descrição, uma delas sobra.

Um caminho principal com ramos sem saída é fácil de seguir, e cada ramo paga a visita com uma recompensa. Catorze paradas no caminho principal e cinco ramos já deram um level inteiro.

**As alturas fazem o lugar.** Comece num ponto e termine bem abaixo ou bem acima dele. Um caminho que passa por cima de um chão que o jogador só vai pisar no fim, e que deixa ver de longe o destino, dá tamanho ao lugar sem uma pedra a mais.

## Comece por um esboço

Antes do primeiro modelo, monte o cenário inteiro em formas simples, no tamanho real, com cores chapadas tiradas do conceito. É a etapa `Pre-high` do UzCatalog. Cada peça do esboço é trocada pela versão mais nova dela até o cenário ficar pronto. O dono vê o que vai ser antes de haver o que refazer.

## Confira o plano e ande nele

Antes da Unreal, duas checagens automáticas:

1. **O plano.** Todos os soquetes se encontram, nenhuma sala invade outra, nenhuma ficou isolada e nenhuma porta dá para o vazio.
2. **O caminhante.** Um script percorre cada linha de caminhada em passos de 25 cm e mede a largura livre. Pontos bloqueados: zero. Os trechos mais estreitos saem numa lista, e cada um precisa ser intencional.

Depois, olhe uma prévia cinza pela câmera do jogo. Defeito de composição aparece ali, antes de qualquer textura.

## Construa na engine e ande cedo

Cada bloco vira um Blueprint: as pedras como instâncias, as luzes dentro do bloco e uma seta por soquete. Instância é uma cópia leve, que repete o mesmo modelo muitas vezes sem pesar.

Ponha um personagem com a câmera de verdade **antes** da decoração. Quem anda acha em um minuto o que a foto esconde.

Se a câmera vai do alto até o ombro no mesmo giro da roda do mouse, a troca é uma transição curta que mantém a direção, para o passo não virar junto.

## Nada flutua

**Regra:** toda peça colocada é presa por script ao que a carrega. **Por quê:** olhar sala por sala não acha tudo, e uma peça no ar estraga a cena inteira.

`Pipeline/environment/settle.py` trabalha nas malhas de verdade. Ele assenta móveis e pedras no chão, no piso ou na mesa, pendura o que é de pendurar em vigas e ganchos, deita telhas no caibro e lista toda peça que nenhuma corrente de contatos liga ao chão. Rode-o antes do UzCatalog e antes da engine. Um level com uma peça na lista não é mostrado.

## Luz: meça, escureça e acenda ilhas

1. **Meça a referência.** Um script lê o brilho de uma imagem: a mediana, os escuros, os claros e a queda do centro para a borda. Use o mesmo script na referência e na sua foto. Gosto não serve de régua.
2. **Comece pelo escuro.** Um preenchimento fraco e neutro, uma luz fria e fraca por trás para recortar as formas, exposição fixa.
3. **Acenda ilhas.** Cada fogo ilumina só o seu pedaço de chão.
4. **Dê uma luz ao herói.** Uma luz suave acima da cabeça mantém o jogador legível, e a borda da tela cai no escuro.
5. **Suje o ar e o chão.** Fuligem, cinza, névoa fina, brasas e manchas de umidade tiram o ar de maquete.

**Regra:** o que brilha só ilumina o que está perto. **Por quê:** fogo que tinge a cena inteira parece um filtro de cor.

## Tire da frente o que esconde o jogador

Com a câmera no alto, tudo que é alto tapa alguém. Trate os dois casos de forma diferente:

- **O que foi construído por cima de um caminho**, como a ponte, some por inteiro quando o jogador está embaixo.
- **O que está entre a câmera e o jogador**, como pilar, arco ou rocha, abre só um buraco em volta dele.

As paredes do fundo ficam. A sombra também continua completa, para a luz não mudar quando a parede some.

## Povoe com objetos e criaturas

Os objetos contam para que a sala servia (Capítulo 25). Ruína e entulho se espalham pelo chão aberto, longe das linhas de caminhada.

As criaturas entram por **marcas** dentro dos blocos: grupo, elite, chefe. Um script põe cada criatura na marca e a apoia no piso real.

## Mapa aberto: primeiro a base, depois os objetos

**Estado do método: em construção.** Ele foi montado num país de 8 por 8 km, e nenhum trecho com objetos chegou ao fim ainda.

**Regra:** nenhum objeto entra antes de a base do mapa inteiro estar sólida, conferida e andada pelo dono na engine. **Por quê:** um trecho já recebeu 36 peças e 60 mil pedras sobre um chão quase plano, do qual o jogador podia sair. Tudo teve de esperar a base.

A base se confere no mapa inteiro, por cálculo, com um ponto a cada metro:

| O que | Como fica |
|---|---|
| Andares | De três a cinco por região, com paredões entre eles, ligados por rampas. No exemplo, andares de 24 m |
| Terraços | O chão aberto também tem níveis, como uma plantação de arroz: degraus de 4 m, com pelo menos 48 m entre duas bordas |
| Níveis planos | Quadrados de 8 a 64 m com ondulação da altura de uma mão. Altura se ganha na rampa, em nenhum outro lugar |
| Rampas | Poucas e naturais: encostas de entulho, trilhas, degraus de rocha. Terreno grande tem duas saídas |
| Paredões | Blocos reutilizáveis numa grade, com entulho no pé, prateleiras na face e uma borda no alto. Rocha de verdade por cima dos blocos |
| Limite do mapa | Um paredão fechado em toda a volta. Ninguém sai do país nem cai no vazio |
| Buracos | Tapados ou com uma saída a pé |
| Horizonte | De qualquer lugar se vê algo perto, algo à meia distância, algo longe, e montanhas além da borda |

**Nenhum chão é esculpido para um lugar só.** Tudo sai de blocos numa grade, como na masmorra, e o mapa se muda num número da tabela. Onde dois blocos se encontram, o perfil do paredão é o mesmo; o que cada peça tem de próprio fica mais para dentro.

**Montanha nunca é mais íngreme do que a grade consegue desenhar.** Com um ponto a cada 4 m, uma parede de 70 graus vira uma fileira de dentes de serra. O que é mais íngreme se faz com blocos e rochas.

Com a base aceita, os trechos entram um de cada vez, no lugar verdadeiro deles:

- **Dê uma identidade a cada região:** chão, cor e objetos próprios, em volta de um marco que se vê de longe.
- **Dê um acontecimento a cada lugar,** como nas salas de uma masmorra.
- **Faça a estrada obedecer ao relevo.** Ela procura o caminho no chão pronto, pelas rampas. O que fica ao lado dela se mede em metros desde o começo da estrada, para se mover junto quando ela muda.
- **Plante pela ferramenta da engine.** Na Unreal, vegetação pesada passa por Foliage ou PCG, nunca como atores soltos. A planta em si é feita uma vez para todas as engines: malha, folha de folhas, níveis de detalhe e pesos de vento, zero na raiz.

## Armadilhas

- **Desenhar as salas no olho.** O corredor bonito na foto não passa um grupo.
- **Encher de objetos uma base fraca.** Chão plano, borda aberta e horizonte vazio não se escondem com objetos.
- **Deixar o personagem para o fim.** Vários defeitos só existem quando alguém anda.
- **Esquecer o andar de cima.** Todo bloco construído sobre um caminho precisa ser marcado, para sumir na hora certa.
- **Poça com relevo de pedra.** Água é lisa; com o relevo do piso, ela parece papel-alumínio amassado.
- **Trocar material e modelo em momentos diferentes.** O material novo lê errado os dados do modelo antigo, e tudo muda de cor.
- **Mexer no level com alguém jogando.** Os scripts precisam esperar o fim da sessão.

Checklist desta etapa: [Apêndice B, item B.24](B-checklists.md).

Onde está o código: [`Docs/Environment-Guide.md`](../Environment-Guide.md) · [`Pipeline/environment/settle.py`](../../Pipeline/environment/settle.py) · lista completa no [Apêndice C.14](C-ferramentas.md)
