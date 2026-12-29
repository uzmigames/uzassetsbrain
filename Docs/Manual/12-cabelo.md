# Capítulo 12 — Cabelo: cards e groom

Esta etapa constrói crina, cauda, barba, cabeleira e tufos sobre a criatura já modelada. O cabelo realista fica fora da geração 3D porque o gerador não sabe construí-lo. Ele nasce depois, de curvas penteadas sobre o high (o modelo denso, fonte do detalhe), e vira cards ou groom conforme o uso do modelo.

| Ficha da etapa | |
|---|---|
| Entra | High sem cabelo aceito (Capítulo 5), low (Capítulo 8) e as vistas de referência com cabelo (Capítulo 3) |
| Sai | Cards com material e texturas próprios, ou groom em Alembic, para o rig (Capítulo 13) e a engine (Capítulo 15); curvas-guia salvas como fonte |
| Rota C (criatura fechada) | Aplica-se inteira. O cabelo realista é sempre separado, mesmo num modelo de peça única |
| Rota P (equipamento) | Igual, com o elmo e a gola como limites do volume |
| Verificação | Zero contatos entre cards e corpo, comprimentos medidos na referência, leitura no render com opacidade |

## Decida a forma do cabelo antes da geração

A escolha entra no contrato da criatura, porque muda as vistas que vão para o gerador. São três formas:

| Forma | O que é | Quando usar |
|---|---|---|
| Cards | Tiras de geometria com uma textura de fios transparente | Criaturas vistas muitas vezes, hordas, níveis de detalhe, Unity |
| Groom | Fios de verdade, desenhados pela Unreal | Close e cinemática |
| Esculpido fixo | Mechas como forma sólida, parte da malha | Personagem estilizado |

Cards e groom nascem das mesmas curvas-guia. Um modelo que entrega cards guarda as curvas e pode ganhar um groom depois. Um modelo que entrega groom ainda precisa de cards para a distância.

Só o cabelo esculpido fixo pode vir na geração, e o contrato precisa permitir isso por escrito. Ele segue o caminho do resto da malha: low, UV, bake e pintura comuns. O restante deste capítulo trata de cards e groom.

**Regra:** criatura com pelo ou penas ganha pelo de verdade, em cards ou groom. **Por quê:** pelo só esculpido e pintado lê como massa lisa, porque não quebra o contorno. A escolha é por região: primeiro o pelo comprido que corta a silhueta (crina, topete, barba, ponta da cauda, borda da lã); o pelo curto, só onde é visto de perto. A pelagem pintada continua por baixo e precisa se sustentar sozinha, porque é ela que se vê de longe. Ave ganha cards de pena no corpo, nas asas e na cauda.

O pelo é uma etapa própria, ao lado da pintura e do rig. A decisão fica no arquivo `Docs/hair.json` da criatura, e um trabalhador começa por ela assim que o low e a UV passam. Está bom quando, no enquadramento do jogo, o contorno é quebrado por fios, o pelo segue a direção da pelagem, a cor vem da pele pintada embaixo e não aparece falha, borda de card nem fio atravessando a pele, também nos clipes. Compare imagens com e sem ele, lado a lado.

## Gere o high sem cabelo

**Regra:** o cabelo que vai virar cards ou groom nunca entra no high. Cabeleira, barba, crina, cauda de pelos e tufos saem das vistas que alimentam a geração. **Por quê:** o gerador funde os fios numa casca, e o defeito contamina a anatomia em volta.

A primeira geração de uma montaria usou vistas com cabelo. A crina, o topete, a cauda e os tufos voltaram como lâminas derretidas e perfuradas. A cauda escorria entre as pernas e atravessava o peito, e o topete cobria o crânio. A segunda geração, com as vistas sem cabelo, eliminou esses defeitos.

O cabelo gerado só tem um uso: um busto à parte, que serve de guia para o penteado e depois vai embora. Nada dele entra no modelo. A seção da cabeleira de pessoa, adiante, mostra como.

O pacote de referências traz por isso duas séries na mesma pose: sem cabelo, para gerar, e com cabelo, para julgar o resultado. O Capítulo 3 ensina a prepará-las.

## Penteie as curvas-guia

As curvas-guia são linhas que definem por onde cada mecha cai. Elas são a fonte única do cabelo: cards, groom e níveis de detalhe derivam delas.

1. **Meça antes de criar.** Na criatura ou na montagem, anote os limites: borda do chapéu, eixo da cabeça, orelhas, boca, queixo. Num humanoide de chapéu, por exemplo, a raiz mais baixa ficou a 1,60 m do chão na nuca e a 1,665 m na têmpora, sem raiz nas orelhas, com os lábios livres e o bigode logo acima da boca.
2. **Meça a referência com cabelo.** Registre o comprimento e o ponto de saída de cada grupo. Numa montaria de 1,88 m, a ponta da cauda fica 7,5 cm acima do chão.
3. **Ancore em marcos da anatomia.** No quadrúpede, a ferramenta lê no perfil do dorso a nuca, a cernelha (o ponto alto entre as escápulas), a base da cauda e os quatro boletos (a junta acima do casco).
4. **Desenhe os grupos na pose de descanso.** A crina cai para um lado do pescoço, ao longo da linha entre nuca e cernelha. O topete sai entre as orelhas e pende sobre a testa. A cauda sai do fim da garupa e afina até a altura dos boletos. Os tufos caem atrás de cada boleto.
5. **Fixe a semente.** A variação aleatória usa um número fixo, então o mesmo high dá sempre as mesmas curvas.
6. **Confira as raízes contra o low.** As curvas nascem no high, e o low não segue a superfície dele com exatidão. Assente as raízes na malha que vai ser entregue, ou os cards furam o couro cabeludo.

### Cabeleira de pessoa: leia a frente, construa o topo e as costas

Numa cabeleira longa são centenas de mechas, e desenhar cada curva à mão custa caro. Este caminho tira parte delas de um busto gerado a partir da vista com cabelo. Ele foi testado uma vez, num humano de cabelo comprido e barba, e ainda vai mudar.

1. **Gere o busto só como guia.** Recorte cabeça e ombros da vista de frente e ponha sobre um fundo claro e liso. Com moldura ou fundo cinza, o gerador transformou o fundo numa placa.
2. **Encaixe o busto na cabeça do modelo.** Cada eixo tem a sua escala, presa a olhos, nariz, orelhas e queixo. Meça a largura do cabelo contra a distância entre as orelhas: no teste, a referência pedia 2,3 vezes. Não estreite para parecer mais natural.
3. **Aproveite as laterais.** Cada mecha esculpida tem uma crista, e a curva-guia corre por ela. Não alise a superfície antes: a primeira versão perdeu assim todos os cachos e virou uma cortina reta.
4. **Construa o topo e as costas.** As mechas saem da linha da testa, passam por cima da cabeça e descem até a ponta sem interrupção, com as ondas de uma acompanhando as da outra.
5. **Penteie a testa para trás.** O fio nasce deitado, sobe e vai para trás. A regra das laterais, que manda o fio para baixo, não vale aqui: ela joga uma franja no rosto.

**Regra:** as costas do cabelo nunca vêm do gerador. **Por quê:** ele só viu a frente e inventa o resto. No teste, o cabelo inventado ficava a 9 cm do crânio e a 14 cm da nuca, com as pontas no ar, como se ventasse.

O caimento certo tem quatro sinais, vistos de lado:

- o ponto mais alto fica sobre o meio do crânio, não atrás;
- o volume acompanha a cabeça, com cerca de 3 cm de espessura;
- da parte de trás da cabeça para baixo, o cabelo pende quase reto;
- ele encosta na nuca, nos ombros e nas costas.

## Rota de cards

### Transforme curvas em tiras

Cada curva vira uma fita que afina da raiz à ponta. A UV da fita ocupa uma das colunas de uma textura de fios. Os cards entram junto do low como objeto e material próprios, com um conjunto de texturas só deles. É a exceção prevista à regra de um conjunto por peça, porque o cabelo precisa de um material com transparência.

A quantidade depende da criatura. A versão revisada da montaria usou 196 cards de crina, 21 de topete, 161 de cauda e 84 de tufos.

### Monte a cabeleira em camadas

Uma cabeleira de pessoa não se resolve com um tipo de tira. Monte de dentro para fora:

| Camada | Como é | Para que serve |
|---|---|---|
| Fundo | Tiras largas, densas e escuras | Tapar o couro cabeludo e dar profundidade |
| Mechas | Feixes arredondados de quatro a oito tiras em volta da curva-guia, que fecham na ponta | Dar a forma que se lê de longe |
| Entre as mechas | Tiras soltas e planas, na altura da superfície | Sem elas, as mechas ficam lado a lado como cordas |
| Fios soltos | Tiras ralas que fogem um pouco da mecha | Quebrar o contorno |
| Linha da testa | Fios finos deitados sobre a pele | Esconder o começo; as tiras largas só nascem 1 a 2 cm atrás |
| Barba | Tiras curtas que seguem a mandíbula | Mais curtas, finas e raras na borda |

Varie a largura das mechas, com finas entre as grossas, e não deixe nenhuma fazer curva mais fechada que 2,4 cm de raio, ou ela dobra como um joelho. O humano do teste usou 6.592 tiras, 2.934 delas na barba. São 160 mil triângulos, peso para cena de perto.

### Faça o atlas de fios

O atlas é a textura que os cards mostram. Ele é renderizado de fios reais, vistos de cima, e traz três mapas:

- **cor** dos fios;
- **opacidade**, que recorta a borda de cabelo na tira;
- **gradiente da raiz à ponta**, usado como máscara na pintura.

O atlas da montaria tem oito colunas em 4K, cada uma com um tufo de 160 fios que afinam para a ponta. O do humano tem dez colunas de tipos diferentes: densa, mecha, rala, fio solto, borda e barba. Desencontre as raízes e afine as bordas da coluna; uma coluna cheia de lado a lado parece uma ripa de madeira.

### Tire os cards de dentro do corpo

**Regra:** teste a colisão por triângulo, contra a malha do corpo, e exija zero contatos. **Por quê:** afastar só os vértices não basta; na montaria, com os vértices a 12 mm do osso, o quadrilátero entre eles ainda atravessava ossos finos.

O card que toca o corpo é cortado antes do primeiro trecho de contato. Se já toca na raiz, sai inteiro.

### Reduza os cards para a distância

Os níveis de detalhe do cabelo têm menos cards, e cada um fica mais largo, para manter a área coberta. Num teste, o cabelo foi de 22.400 para 5.600 e 2.100 triângulos com a mesma área total. No nível mais baixo, a silhueta se manteve no enquadramento da cabeça inteira.

## Rota de groom

Groom é o cabelo em fios. A Unreal o recebe em Alembic, um formato de arquivo para curvas e animação. Ele combina com humanoides sobre a base MetaHuman, com os cards como nível de detalhe das mesmas curvas.

1. **Interpole os fios.** Eles são preenchidos entre as guias, com mechas, ondulação e espessura que afina da raiz à ponta. Como ordem de grandeza, um personagem teve 1.400 guias e 36.000 fios de cabelo, de 6 a 27 cm, e 419 guias e 8.319 fios de barba, de 1,5 a 15 mm.
2. **Colida com tudo o que toca.** Cabeça, chapéu, roupa e capa empurram os fios para fora. Sobraram dentro deles 0,25% dos pontos do cabelo e 0,28% da barba, invisíveis nas vistas inteiras.
3. **Exporte em metros e reimporte.** Confira na volta o número de objetos de curvas, as contagens e os raios. Cabelo e barba são grupos separados.
4. **Ligue à cabeça na engine.** Na Unreal, o groom se prende à malha esquelética pela cabeça, na mesma pose de descanso, por um Groom Binding (o arquivo que amarra cada raiz a um ponto da pele).

Se a cabeça ou o chapéu mudarem de tamanho ou posição, o groom precisa ser reajustado à versão atual.

## Material e pintura

O cabelo em cards não passa pelo bake. O bake projeta o relevo do high no low, e os cards não têm um high correspondente. Assá-los contra o corpo só projetaria osso ou pele na textura do cabelo.

O atlas, sim, pode ser assado. Modele os fios como tubos finos sobre uma folha plana e faça o bake deles nessa folha: o UzPainter devolve o relevo de cada fio, a sombra entre eles e um ID por tom de cabelo.

No UzPainter, o conjunto do cabelo começa do atlas:

- a cor do atlas entra como camada de cor;
- a opacidade vai para o canal de transparência;
- o gradiente da raiz à ponta serve de máscara.

Num plano de pintura, a transparência são duas linhas: `"opacity": 0` na base e, por cima, um preenchimento com `"opacity": 1` que usa a imagem dos fios como máscara. O mapa `Opacity` só é exportado quando o plano fala em opacidade.

As regras gerais de pintura do Capítulo 11 continuam valendo para o tom do cabelo, que vem da referência. O que dá realismo é a variação:

- vários tons misturados no mesmo atlas, por exemplo cinco, do escuro ao grisalho;
- raiz mais escura e oleosa, ponta clareada;
- cada fio e cada mecha um pouco diferente do vizinho;
- tiras do fundo multiplicadas por um tom escuro, para o vão entre as mechas ficar fundo.

Uma pintura dessas, com 60 camadas, sai em cerca de um minuto, então refazer um tom é barato.

## Prenda o cabelo ao rig

Cada card segue o corpo pelo ponto onde a raiz se prende: os vértices dele recebem os pesos daquele ponto da pele. A conferência roda as poses de amplitude, que levam cada junta ao limite, e reprova raiz que escorrega ou se solta. Isso não simula o balanço dos fios. O Capítulo 13 trata de pesos e poses.

## Revise pela imagem, depois dos números

**Regra:** julgue o cabelo pela silhueta com a opacidade ligada, ao lado da referência com cabelo, depois de zerar as colisões. **Por quê:** colisão, contagem e comprimento são condições necessárias, mas a leitura de cabelo só aparece no render.

Renderize frente, costas, perfil e três quartos, mais closes das raízes. Faça isso desde a primeira prova, com a frente no mesmo enquadramento da referência: no teste, a frente já convencia quando o perfil ainda estava errado. Onde a referência não mostra as costas, compare com fotos de cabelo real.

O cabelo se olha no UzCatalog, na criatura pintada e na mesma luz da pele: ele desenha a opacidade dos cards e o brilho que corre pelo fio. A foto rápida do UzPainter ainda ignora a opacidade e não serve para isso.

Procure nesta ordem:

1. **Quantidade e lugar.** A primeira versão da montaria tinha cauda rala saindo tarde demais, crina fina e curta, topete atrás das orelhas e tufos de 7 a 10 cm. A correção usou 1,7 vez mais cards, mudou os pontos de saída e levou os tufos a 11 a 17 cm.
2. **Raízes.** Elas devem ficar escondidas. Tiras retangulares empilhadas ou uma dobra brusca na saída denunciam o card.
3. **Pontas.** Variadas em comprimento e direção. Pontas retas e alinhadas leem como franja cortada.
4. **Caimento.** O cabelo pende e se abre como na referência, sem parecer cortina reta. De lado, confira os quatro sinais da seção da cabeleira de pessoa.
5. **Volume.** Uma versão de groom foi reprovada porque as costas formavam uma cunha estreita no centro, em vez da cortina larga de ombro a ombro da referência, e os lados estufavam.

Nem todo achado de revisão é defeito. Uma cortina de cabelo entre as patas da frente da montaria era a cauda vista através da caixa torácica aberta, exatamente como na referência. Conteste com o recorte da referência na mesma vista, em vez de mudar o que está certo.

**O que ainda não está provado:** o pelo de animais, em groom e em cards de pena, já chegou a entregas. A cabeleira de pessoa, não: a do teste vale como direção de aparência, não como peça de jogo. Faltam os níveis de detalhe, a ligação ao rig, a prova na engine e o teste de contato por triângulo. De perto, a linha da testa ainda nasce em pontas em vez de fios finos, algumas tiras do topo terminam quadradas no contorno e a borda da barba mostra pontos escuros.

## Armadilhas

- **Anatomia derretida perto do cabelo.** O high foi gerado de vistas com cabelo. Gere de novo a partir das vistas sem cabelo; consertar a malha em volta não resolve.
- **Cabelo aprovado por número.** Zero colisões e contagem certa ainda deixam tiras duras. Só libere depois do render com opacidade, ao lado da referência (lição 50).
- **Cards que furam o couro cabeludo no low.** As raízes foram assentadas só no high. Reposicione as raízes na malha entregue.
- **Cabelo soprado para trás.** O topo e as costas vieram do gerador. Construa os dois e confira o perfil (lição 48).
- **Mechas que parecem cordas.** Faltam as tiras soltas entre elas, ou todas têm a mesma largura. Acrescente a camada e varie.
- **Cabelo que não encaixa mais na cabeça.** A montagem mudou depois do penteado. Feche a cabeça e o chapéu antes de pentear.

Checklist desta etapa: [Apêndice B, item B.12](B-checklists.md).

Onde está o código: [`Pipeline/generation/quadruped_hair.py`](../../Pipeline/generation/quadruped_hair.py) · [`Pipeline/archive/blender/generation/hair_cards_blender.py`](../../Pipeline/archive/blender/generation/hair_cards_blender.py) · [`Pipeline/archive/blender/generation/hair_atlas_blender.py`](../../Pipeline/archive/blender/generation/hair_atlas_blender.py) · [`Pipeline/archive/blender/hair/groom_strands_blender.py`](../../Pipeline/archive/blender/hair/groom_strands_blender.py) · [`uzmigames/uztoolbox`](https://github.com/uzmigames/uztoolbox/blob/main/docs/hair.md)
