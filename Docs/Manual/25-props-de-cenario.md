# Capítulo 25 — Props: os objetos que contam a sala

Prop é todo objeto de cenário que não é parede nem chão: o braseiro, o baú, a estátua, a gaiola. São muitos, aparecem repetidos e ninguém olha para um só. Por isso o processo é feito para produzir em lote sem perder o realismo.

| Ficha da etapa | |
|---|---|
| Entra | A lista de objetos que as salas pedem e a imagem de conceito do lugar |
| Sai | Um modelo por objeto, em metros, com UV, bake, pintura própria e uma imagem de prévia |
| Verificação | O objeto pintado ao lado da foto que lhe deu origem, e depois na engine |
| Quantidade medida | Uma masmorra: 48 objetos diferentes, 695 colocados. Um mapa aberto: 36 peças |
| Tempo | Gerar uma peça leva um ou dois minutos; o tempo da pintura não foi medido |

## Decida o que gerar e o que construir

Separe a lista de objetos antes de fazer a primeira imagem:

| De onde vem | Para quê | Exemplos |
|---|---|---|
| Acervo | O que outro cenário já tem | Bloco de pedra, corrente, caixote, braseiro |
| Script | O que é reto ou se repete, e o que é miúdo e numeroso | Muro, portão, laje, capim, graveto |
| Gerador | O que cresceu, quebrou ou entortou | Árvore, rocha, osso, carroça, estátua |

**Regra:** arquitetura reta é construída por script. **Por quê:** o gerador copia a perspectiva da foto para dentro do modelo. Um muro gerado ficou com 90 cm de diferença entre um lado e o outro, e duas seções não se encontravam.

## Fotografe objetos reais, um por imagem

A geração 3D parte de uma imagem, e cada objeto tem a sua. O gerador dos props é o **TRELLIS.2**, um modelo aberto que roda no próprio computador e não gasta crédito. Juntar objetos na mesma imagem não economiza nada e faz com que eles dividam o detalhe. Se a forma não sair nem com uma foto mais clara, entra o Direct3D-V3, também local, e por último o Meshy (Capítulo 5).

Num teste, seis árvores geradas juntas voltaram com a forma certa e a casca lisa, e de uma prancha apertada só dois dos seis objetos voltaram. O dono aprova as fotos antes da geração.

O pedido decide se o resultado parece real ou parece brinquedo:

| Pedir | Evitar |
|---|---|
| Uma fotografia de acervo, de objetos em tamanho real | Uma escultura de argila com formas fortes |
| Medidas de verdade: barra fina como a de um ferreiro, chapa de poucos milímetros | Proporção inchada, rebite gigante, quina arredondada e limpa |
| Desgaste onde o uso e o peso causam desgaste | Espinho decorativo, simetria perfeita, rachadura desenhada em linha |
| Do conceito, só a pedra, a idade e o clima | O estilo de desenho do conceito |

Para a geração funcionar, o fundo é cinza claro e liso, a lente é longa e a câmera fica um pouco acima, de um ângulo que mostre a frente e um lado. O objeto aparece inteiro, enche o quadro sem encostar na borda e não tem fogo aceso. O que toca a borda da foto volta cortado reto.

Faça também a **vista de ID**: a mesma foto com cada material numa cor chapada. Ela só serve para dizer o que é ferro e o que é madeira.

## Gere só a geometria

Um comando só vai da foto ao low: gera o modelo, limpa a malha, põe a peça em metros, separa os materiais e monta a UV. Ele termina em quatro imagens, para serem olhadas antes do bake. O modelo sai na qualidade máxima e **sem textura**.

**Regra:** olhe a forma pelos quatro lados antes de seguir. **Por quê:** o gerador inventa o que a foto não mostra. O eixo da primeira roda saiu com um cotovelo, escondido atrás do cubo. Forma errada pede uma foto mais clara e outra geração, ou uma peça construída por script.

**Regra:** a pintura nunca vem do gerador. **Por quê:** a textura gerada leva a luz da foto misturada à cor e não tem camadas para editar; na nossa pilha, cada material é nosso.

O gerador vira a peça como quer. A frente é um número na tabela do cenário, ao lado do tamanho em metros. Peça de parede tem a origem nas costas; peça de chão, na base. O modelo completo fica guardado, porque é dele que sai o bake.

A malha chega oca e cheia de frestas: um eixo que parece maciço é uma casca de milímetros. O comando preenche tudo o que não se vê de fora. Sem isso, a pintura lê as paredes internas como quinas e sai granulada.

A geração usa quase toda a placa de vídeo. Por isso há um vigia: ele guarda espaço para a Unreal e para o resto do computador, roda uma peça por vez e refaz a peça em tamanho menor quando a memória aperta. **Nunca gere por fora do comando**, porque aí ninguém vigia.

## Descubra o material de cada região

O programa encontra de que ângulo a foto foi tirada, comparando o contorno do modelo com o da imagem. Com a câmera no lugar, ele lê a vista de ID sobre o modelo. Cada região entre dois vincos vota num material só, e o lado que a foto não mostra copia o lado espelhado.

O voto serve para pedra, ferro e madeira, em que cada peça é de um material só. Num objeto com muitos materiais encostados, como uma mesa cheia de ferramentas, ele erra: a lâmina recebe a madeira do tampo. Nesse caso, leia a vista de ID direto sobre o modelo:

1. ajuste a foto ao modelo pelas bordas de dentro do objeto, não só pelo contorno;
2. guarde como certa apenas a leitura limpa, longe das bordas entre duas cores;
3. deixe essas partes certas crescerem pela superfície até cobrir o que a foto não mostrou;
4. corrija por medida o que ainda ficar errado e olhe o resultado dos quatro lados.

Peça redonda, como caldeirão e tina, tem o mesmo contorno em qualquer giro. Só o desenho de dentro diz para que lado ela está virada.

A foto nunca é projetada no modelo. Dela saem duas informações: que aquela região é ferro, e o tom que o ferro precisa alcançar na pintura.

## Confira cor e material antes do primeiro bake

O bake lê o material de cada região. Uma cinta errada custa o bake e a pintura de novo; uma imagem de teste custa segundos. Faça estas conferências em todos os objetos de uma vez:

1. nivele o objeto, com os pés no chão e a frente para o lado combinado;
2. olhe o material de cada região pela frente e por trás;
3. meça no modelo o que é regular, como barra, cinta e rebite, em vez de confiar na leitura da foto;
4. pinte as cores chapadas direto no modelo completo e ponha o resultado ao lado da foto.

## Pintura provisória, para montar e iluminar

Pintar dezenas de objetos demora, e o level precisa deles para ser iluminado. A saída é uma pintura calculada por script direto nos vértices do modelo.

Cada material é montado em camadas a partir da forma: o fundo das cavidades, as quinas expostas, o que olha para cima, a altura do chão e o que existe acima do ponto. É isso que faz a ferrugem escorrer do rebite e a cera descer da vela. O detalhe fino, menor que o espaço entre os vértices, vem de poucas texturas repetidas, comuns a todos.

Ela tem três limites:

- a cor não é mais fina que a malha, e por isso o modelo precisa ser muito denso;
- só funciona em engine que aguenta malha densa, como a Unreal com Nanite;
- ninguém ajusta uma camada à mão.

**Regra:** pintura provisória é chamada de provisória, para todos, o dono incluído. **Por quê:** ela engana bem na câmera do jogo, e o que parece pronto deixa de ser cobrado.

## A rota final: low, UV, bake e UzPainter

É a mesma das criaturas (Capítulos 8 a 11), em escala menor.

1. **Low.** 6 mil triângulos para blocos de pedra, 9 mil para a maioria, 12 mil para estátuas e ferragens pequenas, 16 mil para grades e ossos. O primeiro nível mantém o contorno redondo de perto; a economia fica para os níveis seguintes.
2. **Partes físicas.** Cada tábua, cinta e pedra é uma parte, e cada parte ganha uma ilha de UV no UzPainter (Capítulo 9). Se uma parte se sobrepõe na folha, corrija só ela, não o objeto inteiro.
3. **Bake.** Normal, AO, curvatura e ID saem do modelo completo, também no UzPainter (Capítulo 10). Se mais de um texel em 500 ficar sem acerto, rode de novo com um raio mais longo só para eles.
4. **Pintura no UzPainter.** Um material por vez, sobre a máscara de ID. Embaixo fica uma textura real do material; em cima, camadas com máscara própria: ferrugem onde a água escorre, quina lascada, fuligem, poeira. Couro, osso, chifre e carne seguem a mesma regra: fibra no sentido da peça, gordura no que sobressai, sangue no fundo, e nenhuma poeira no que é úmido.
5. **Arquivos.** Quatro níveis de detalhe, cada um com metade dos triângulos do anterior e a mesma UV, em FBX e GLB, com BaseColor, Normal e ORM, na resolução da tabela abaixo.
6. **Reuso.** O material aprovado ganha um registro no acervo `SmartMaterials/` e serve ao próximo objeto.

**Regra:** em cenário e props, qualidade vem antes de economia: pelo menos 10 pixels por centímetro no bake, na pintura e na entrega. **Por quê:** numa câmera de terceira pessoa o jogador encosta nas coisas, e uma textura pequena aparece na hora.

| Superfície da peça | Textura |
|---|---|
| Comum | 4K; 2K só quando ela já dá os 10 px/cm |
| Cerca de 10 m² ou mais | Duas camadas: o mapa próprio, em 4K, para forma, cor e desgaste grande, e um detalhe repetido do material, a cada 2 a 4 m, que traz os 10 px/cm de perto |
| Acima de cerca de 40 m² | As mesmas duas camadas, com o mapa próprio em 8K |

Meça, não estime: `Tools/mesh-venv/Scripts/python.exe Pipeline/environment/texel.py <Cenário>`. E calcule as máscaras no tamanho da folha: exportar em 4K máscaras feitas em 2K não deixa a pintura mais nítida.

**Regra:** todo prop sai com níveis de detalhe. **Por quê:** a Unreal com Nanite aceita malha densa, mas a Godot, a Unity e a maioria das engines não.

**Leve um objeto até o fim antes de abrir o lote.** Os materiais aprovados nele servem aos outros. Depois abra duas filas: uma faz um bake de cada vez, a outra pinta o que já saiu dele. Cada peça vai para o visualizador assim que termina, ao lado da foto que lhe deu origem.

## Olhe a imagem, não só o relatório

Um baú passou em todos os números: nenhuma sobreposição, pouco estiramento, uma ilha por parte. Mas as cintas do corpo tinham sido lidas como madeira e coladas nas tábuas. Só a imagem mostrou.

Confira três imagens por objeto: material por face, partes e folha de UV. Pano, resina e osso pedem mais atenção. Eles são cheios de vincos, e o corte automático os pica em pedaços pequenos demais.

## Armadilhas

- **Pedir uma escultura e esperar realismo.** O gerador copia o estilo da imagem que recebe.
- **Confiar no ID entre dois materiais escuros.** Carvão e ferro queimado se confundem; separe pela construção (o que está na casca do cesto é ferro).
- **Julgar o objeto só no estúdio.** Veja também na engine, com o material de lá, na câmera do jogo.
- **Aceitar o relatório de um lote sem ler as falhas.** Um script que falha e termina como sucesso esconde o objeto quebrado.
- **Exportar a pintura junto com outro trabalho pesado.** A exportação usa o processador e, sem teto, pode ocupar 34 GB de memória (Capítulo 20).
- **Esquecer a prévia.** Cada objeto guarda uma imagem final na própria pasta, para ser achado sem abrir programa nenhum.

Checklist desta etapa: [Apêndice B, item B.25](B-checklists.md).

Onde está o código: [`Pipeline/generation/local3d/make_props.py`](../../Pipeline/generation/local3d/make_props.py) · [`Pipeline/environment/texel.py`](../../Pipeline/environment/texel.py) · [`Docs/Props-Guide.md`](../Props-Guide.md) · lista completa no [Apêndice C.14](C-ferramentas.md)
