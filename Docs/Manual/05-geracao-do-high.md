# Capítulo 5 — Geração do high

Esta etapa transforma as referências aprovadas em high poly, o modelo denso que serve de fonte de forma e detalhe para o resto da produção. Quem gera é o Direct3D-V3, um modelo aberto que cria geometria a partir de imagens e roda no próprio computador. Ele serve a criaturas, personagens, equipamento e itens de mão; os objetos de cenário começam por outro gerador (Capítulo 25). O que o high não tem não aparece em nenhuma etapa depois, por isso ele passa pelo primeiro portão visual.

| Ficha da etapa | |
|---|---|
| Entra | O pacote de referências registrado (Capítulo 3), com as quatro vistas em clay, e a pose de descanso (Capítulo 4) |
| Sai | O high contado e aprovado, para o ID por região (Capítulo 6) |
| Rota C (criatura fechada) | Uma geração do personagem inteiro, uma malha só |
| Rota P (equipamento) | Uma geração da roupa inteira na A-pose da base, dividida depois por slot; geração própria só para as peças listadas em "Rota P" |
| Verificação | Portão G1: um revisor na vista inteira, mais as contagens automáticas |
| Tempo | 30 min na rota C |

## O que o gerador entrega

O gerador interpreta as superfícies visíveis e inventa um volume para as que não aparecem. Uma imagem frontal descreve bem rosto e mãos, mas não define costas, profundidade do tórax nem perfil. Por isso ele recebe quatro lados.

Ele não resolve escala física, encaixe, articulação ou superfícies internas. Ossos próximos podem chegar fundidos, e uma roupa pode chegar com volume demais. O high também não é o modelo do jogo: o low poly, a malha leve, é construído no Capítulo 8.

O high sai na pose das imagens. Não aplique pose automática sobre o modelo recebido, porque ele precisa nascer na pose de descanso do rig.

## Três geradores, nesta ordem

| Ordem | Gerador | O que lê | Tempo e custo |
|---|---|---|---|
| 1 | Direct3D-V3 1.1, no próprio computador | Quatro vistas em clay: frente, esquerda, costas e direita | Cerca de 22 min, sem crédito |
| 2 | TRELLIS.2, no próprio computador | Uma imagem só, a frente | Cerca de 1 min, sem crédito |
| 3 | Meshy, serviço pago | Uma imagem em `4k` ou até quatro em `2k` | 25 créditos |

**Regra:** o Meshy só entra quando o resultado dos dois primeiros foi olhado e não basta. **Por quê:** eles não gastam crédito, e o high do Direct3D-V3 já chega ao nível de detalhe que a produção pede em mãos, músculos e correias.

A mesma criatura foi gerada de três jeitos, e as vistas fizeram a diferença. Com uma imagem só, o Direct3D-V3 errou costas, cauda e pose. Com quatro, a cauda saiu inteira e reta, e a pose saiu a das vistas.

## As quatro vistas em clay

O gerador só precisa de forma. Depois que as vistas em cores foram aprovadas, cada uma das quatro é refeita como escultura sem pintura:

- um cinza fosco só, e cada troca de cor vira relevo;
- o mesmo contorno, a mesma pose e o mesmo enquadramento da vista em cores;
- fundo liso, quase branco;
- sem cabelo e sem item de mão.

**Regra:** esquerda e direita são as da criatura, não as de quem olha. **Por quê:** o gerador monta o corpo pondo cada vista no lado que o nome diz.

## Uma geração, sem economizar triângulos

**Regra:** o high nunca economiza triângulos. **Por quê:** ele é a fonte do bake, a transferência de detalhe para as texturas do low. Orçamento de triângulos vale só para o low.

O Direct3D-V3 trabalha na resolução 1536 e entrega milhões de triângulos: 9,6 milhões num bípede com equipamento. A limpeza fecha a superfície e deixou 2,7 milhões, que seguem para o resto da produção.

**Regra:** no máximo uma regeneração. **Por quê:** a segunda geração com as mesmas vistas é um sorteio novo do corpo inteiro, não o conserto de um lugar. No teste, ela tirou dois ganchos que sobravam no rosto e devolveu orelhas rasgadas, um focinho em bico e nenhuma cauda.

| O que saiu errado | O que fazer |
|---|---|
| Um pedaço pequeno a mais, como um gancho | Cortar por script |
| Olhos pequenos ou fechados | Nada na geração: o olho é uma esfera nossa, posta na órbita |
| Uma forma que as vistas mostram direito | Gerar de novo, uma vez |
| Uma forma que as vistas não mostram, ou mostram diferente entre si | Refazer a vista e gerar de novo |
| Ainda não basta | Passar para o próximo gerador da tabela |

A segunda falha do portão troca a técnica, por decisão do painel de modelos revisores (Capítulo 16); ela não reinicia a criatura.

### Quando for preciso usar o Meshy

Ele também trabalha na maior qualidade que oferece:

| Opção | Configuração |
|---|---|
| Modelo | O mais novo: `meshy-7.1` ou `latest` |
| Imagem única | Geometria `4k` |
| Múltiplas imagens (1 a 4) | Geometria `2k`, vista principal primeiro |
| Remesh, redução e limite de polígonos | Desativados |
| Textura | Desativada |
| Redimensionamento e rig automáticos | Desativados |
| Pose | A da imagem |

`4k` e `2k` são resoluções da geração geométrica, não tamanho de textura nem contagem de triângulos. O modo de várias imagens não aceita `4k`.

- **Imagem única em 4k,** a partir da frente em descanso. Dá a maior resolução, mas o gerador inventa costas e perfil. Serve quando a frente define a criatura.
- **Várias imagens em 2k,** com frente, costas, perfil esquerdo e três quartos de frente. Serve quando costas e lados precisam ser respeitados, como em quadrúpedes e em corpos com postura própria.

Um teste com o mesmo humanoide mostrou a diferença. A frente sozinha deu rosto e mãos bons, com costas atléticas e perfil ereto inventados. Várias imagens preservaram as costas e a postura curvada, com o rosto mais raso.

## Confira as referências antes de gerar

O gerador copia a imagem, não o texto. No piloto de uma mão, uma falange com proporção errada na imagem virou geometria errada, e o pedido escrito com a medida certa não compensou.

- As vistas mostram a mesma criatura: contagens, bordas e volumes não mudam entre elas, e as proporções diferem menos de 4%.
- As mãos estão abertas, com fundo entre todos os dedos.
- Caudas, asas e tentáculos estão retos e abertos, com fundo entre vizinhos.
- Nenhum cabelo realista, item de mão, sela, brilho ou partícula aparece.

**Regra:** cabelo realista nunca entra na geração. **Por quê:** o gerador funde os fios em lâminas derretidas e contamina a anatomia em volta. O cabelo é feito depois, em cards ou groom (Capítulo 12); só cabelo esculpido, fixo e estilizado pode vir no high.

**Regra:** roupa entra lisa, numa camada só e com bordas fechadas. **Por quê:** o gerador transforma padrão de superfície e borda aberta em geometria. Renda, desfiado, costura e desgaste vão para a pintura. A mesma capa passou por três fontes:

| Fonte | Vistas | Resultado |
|---|---|---|
| a1 | Gola volumosa | Envolveu as mangas e cobriu as laterais da túnica |
| a2 | Manto limpo, com padrão de renda e barra desfiada | Pontos escuros, fendas nas dobras, blocos pretos na barra e calombos na superfície inteira |
| a3 | A mesma silhueta, em lã lisa com barra enrolada | Sem furos, calombos nem fiapos; restaram duas ou três linhas finas entre as pregas |

## Contagens e portão G1

O G1 é um dos dois portões visuais da produção. Ele olha o high em clay, uma apresentação neutra e sem pintura, sob a luz padrão (Capítulo 18), nos mesmos enquadramentos das referências. O arquivo é salvo e reaberto antes, e o enquadramento mostra a criatura inteira: dedo cortado pela borda não foi inspecionado.

Primeiro, as **contagens**. Uma ferramenta corta a malha em 14 alturas e conta as seções separadas de cada corte, além das partes conectadas. Compare com o contrato:

- dedos por mão, cinco em mão humana salvo outro número no contrato;
- dedos dos pés, chifres, tiras e placas;
- pernas, caudas, tentáculos e outros apêndices, cada um separado dos vizinhos em todo o comprimento.

Em criaturas, o número de dedos e garras é escolha de design e não reprova o high. Qualquer outra contagem que não bate com o contrato reprova. A mesma conta é refeita no low (Capítulo 8), porque um normal map, a textura que simula relevo pela luz, não recupera uma silhueta fundida.

Depois, **os lugares fracos, de perto:** rosto, olhos, furos das orelhas, mãos e cascos. Numa vista do corpo inteiro o rosto ocupa cerca de 110 pixels, então é ali que o gerador tem menos para ler. No primeiro high do Direct3D-V3, os olhos e os furos das orelhas saíram fechados, e os cascos ficaram lisos.

**Regra:** os dois olhos são conferidos em todo modelo, logo depois do high, e cada um vira uma esfera separada na órbita. **Por quê:** o gerador entrega olho fechado, chato ou torto com frequência, e um olho separado ganha material e osso próprios. Olhe os dois de cada lado e de frente: mesma altura, mesmo tamanho, encaixados sob as pálpebras, sem pele por cima da bola. O corpo não é tocado, e um olho ruim nunca é motivo para gerar o high de novo. O que o high precisa trazer é a órbita e as pálpebras. A criatura sem olhos por desenho não recebe nenhum. Os olhos são olhados outra vez no modelo pintado e nos clipes.

Por fim, a **revisão**. Um revisor compara o clay com as referências na vista inteira:

- identidade, silhueta, proporções e pose batem em todas as vistas;
- nenhuma parte falta, sobra, se funde ou derrete; nenhum furo ou espeto visível;
- nenhum cabelo realista;
- item cosmético de close, como um ponto solto ou uma borda macia, vira nota registrada e não bloqueia.

No piloto e numa amostra das criaturas seguintes, o dono também olha.

Duas reprovações mostram o que o portão pega. Um cavaleiro estilizado voltou com seis dedos em cada mão; a geração seguinte, a partir de uma frente com os dedos afastados, trouxe cinco. Num quadrúpede de tronco vazado, as costelas voltaram em relevo sobre um tronco fechado, porque as vistas mostravam luz atrás delas; as vistas refeitas sem luz resolveram (Capítulo 3).

A comparação é feita região por região, não pela impressão geral.

**Regra:** se o G1 reprovar a forma, nada do que foi feito sobre aquele high é aproveitado. **Por quê:** o low e a pintura não corrigem uma construção ruim. As regiões de material e o low podem começar enquanto o revisor olha, porque a revisão dura minutos; a pintura espera o resultado.

## Rota P: a roupa inteira, depois os slots

O equipamento de jogador é gerado uma vez, como conjunto, na A-pose do corpo-base e sem corpo dentro. A divisão por slot de jogo vem depois, pelas regiões do ID (Capítulo 6). Cada slot guarda sua fonte, seu pivô e seu conjunto de texturas. Mãos humanas não são geradas: são as da base (Capítulo 3).

Ganham geração própria só estas peças:

- a que cobre muito as outras, como elmo e capa;
- os itens de mão, selas e arreios, sempre separados.

Cada uma recebe as vistas próprias do Capítulo 3, limpas de corpo, forro e tiras que não pertencem a ela, e a altura medida na frente em A-pose. Peças independentes podem ser geradas em paralelo, um comando por peça. Uma peça pequena que as vistas fundem com a roupa, como um broche, vira peça própria. Se o gerador devolver só um de dois itens iguais, o mesmo item entra duas vezes na montagem, por cópia rígida (Capítulo 7).

**Regra:** um par vai ao gerador numa geração só, com os dois lados nas posições da A-pose e só com vistas em que os dois aparecem na mesma escala. **Por quê:** uma vista de lado mostra um lado escondendo o outro, e a reconstrução entende um objeto único. Confira no relatório de importação o número de componentes e a caixa de cada lado.

Num mesmo personagem, as botas voltaram como par, e as mãos voltaram duas vezes como uma mão só, porque cada uma ocupava cerca de um décimo do quadro. A saída foi gerar a mão direita sozinha, em quadro cheio, e espelhar uma cópia para a esquerda. Ela chegou girada 180 graus em relação às vistas, o que se corrige com rotação rígida na montagem.

Peça isolada também pode voltar com um corpo que ninguém pediu. Duas tentativas de cabeça com várias imagens vieram assim; a imagem única em três quartos, recortada na cabeça e no pescoço, resolveu.

### Esqueleto exposto: uma técnica ainda não provada

Num corpo de ossos à mostra, a geração inteira pode virar uma casca contínua onde deveria haver articulações. A alternativa estudada agrupa o que se move junto: palma e falanges, tarso e metatarsos separados dos dedos, crânio e mandíbula. No piloto de uma mão, a montagem teve 13 peças, com folgas de 0,58 a 1,23 mm; o estudo admite de 0,3 a 2,5 mm. O teste cobriu só a mão direita, sem o polegar.

## Operação

### No próprio computador

1. Feche o que pesa: engine, exportação de pintura, render. O gerador só começa quando há espaço na placa de vídeo e na memória; para o Direct3D-V3, ele guarda ainda mais memória livre.
2. Gere. Ele roda sem janela, um de cada vez: quem chega depois espera.
3. Limpe a malha. O gerador entrega folhas soltas e bordas abertas, e a limpeza devolve uma superfície fechada.
4. Olhe o modelo inteiro e de perto antes de seguir.

**Regra:** nada pesado roda ao lado do Direct3D-V3. **Por quê:** ele carrega vários modelos em sequência. A primeira geração caiu na última etapa, com duas pinturas rodando junto.

**Regra:** para interromper, crie o arquivo de parada; não mate o programa. **Por quê:** o encerramento forçado deixou erro no driver da placa de vídeo.

### No Meshy

A ferramenta de sessão guarda cada tarefa num registro que pode ser retomado e mantém a credencial só na memória. A chave nunca aparece em script, comando ou documento: ela fica na variável de ambiente `MESHY_API_KEY` ou no arquivo `.env`, que o Git ignora.

1. Diga ao dono quantos créditos a geração custa.
2. Confirme a rede com uma chamada pequena antes de abrir a tentativa. Sessões sem acesso à rede já gastaram uma tentativa sem gerar nada (lição 10).
3. Abra a sessão e confira o saldo.
4. Envie a tarefa e acompanhe até o fim.
5. Baixe os arquivos. Download incompleto fica com a extensão `.part`.
6. Confira o registro e encerre.

**Regra:** nunca repita um envio de resultado incerto. **Por quê:** o reenvio cria tarefa duplicada e consome créditos. Confira antes o registro local e o histórico no Meshy. Conexão recusada não cria tarefa.

O custo é de 25 créditos por geração, pela tabela de outubro de 2026. Criaturas pequenas, de até 2 m, podem dividir uma geração, no máximo três, mas dividem também o detalhe; essa escolha é do dono.

A regeneração, em qualquer gerador, usa pasta e registro próprios. O registro diz a checagem que falhou, a mudança e as imagens novas. As referências já registradas não são trocadas.

## Confira os arquivos e a escala

Antes de importar, compare a malha de frente, de costas e dos dois lados com as referências. Isso custa menos do que descobrir o erro depois de importar. A prévia é um filtro; ela não substitui o G1.

Os três geradores entregam GLB; o Meshy, também OBJ. A inspeção confere cabeçalho, buffers e contagens de triângulos, vértices e materiais. Isso prova a estrutura do arquivo, não a anatomia. Trabalhe em cópias e preserve os originais densos.

O modelo chega em escala normalizada, sem medida real. No Meshy, o maior eixo tem em torno de 1,90 unidade, e isso não é 1,90 m. A importação aplica a altura do contrato, no ponto de medida registrado, como do chão à ponta das orelhas num quadrúpede. Criatura mais larga que alta é enquadrada pela largura, para não sair cortada de perfil.

Peça separada pede medida nos três eixos. Um livro escalado só pela altura chegou a 0,93 m, quando o previsto era 24 × 17 × 6,2 cm. Roupa sem corpo pode trazer uma profundidade inventada: uma túnica voltou com 71 cm de profundidade para um corpo de 33 cm.

## Armadilhas

- **Costas e perfil inventados.** O corpo saiu de uma frente única. Use as quatro vistas, consistentes entre si.
- **Gerar de novo por um defeito pequeno.** O corpo inteiro muda, e outra parte piora. Corte o defeito por script.
- **Parte fundida aceita porque a vista é bonita.** Dedos e tiras colados passam na impressão geral. Leia a contagem antes de olhar o clay.
- **Cavidade que volta fechada.** Luz ou brilho na vista pode virar superfície. Refaça a vista apagada, com o vazio escuro.
- **Tamanho incoerente ao importar.** A escala normalizada foi lida como metros. Aplique a altura do contrato e meça os eixos.
- **Terceira tentativa com a mesma entrada.** Nada mudou, então o defeito volta. Mude a referência ou a técnica.

Checklist desta etapa: [Apêndice B, item B.5](B-checklists.md).

Onde está o código: [`Pipeline/generation/local3d/README.md`](../../Pipeline/generation/local3d/README.md) · [`Pipeline/generation/local3d/local3d.py`](../../Pipeline/generation/local3d/local3d.py) · [`Pipeline/generation/local3d/clean.py`](../../Pipeline/generation/local3d/clean.py) · [`Pipeline/creature/eyes.py`](../../Pipeline/creature/eyes.py) · [`Pipeline/generation/meshy_run.py`](../../Pipeline/generation/meshy_run.py) · [`Pipeline/generation/part_high_stage.py`](../../Pipeline/generation/part_high_stage.py) · [`Pipeline/generation/meshy_session.py`](../../Pipeline/generation/meshy_session.py) · [`Pipeline/generation/inspect_glb.py`](../../Pipeline/generation/inspect_glb.py) · [`Pipeline/generation/measure_figure.py`](../../Pipeline/generation/measure_figure.py) · [`Pipeline/archive/blender/qa/construction_counts_blender.py`](../../Pipeline/archive/blender/qa/construction_counts_blender.py)
