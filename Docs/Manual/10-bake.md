# Capítulo 10 — Bake: do high para as texturas do low

O bake copia o detalhe do high (o modelo denso) para as texturas do low (o modelo leve que vai para o jogo). Sem ele, o low não teria relevo nem o sombreamento dos contatos. A pintura só começa depois que esses mapas são aprovados, porque nenhuma tinta conserta uma projeção ruim.

| Ficha da etapa | |
|---|---|
| Entra | O low com UV validada (Capítulo 9), o high aprovado e os rótulos de material (Capítulo 6) |
| Sai | Normal, AO, World Space Normal, Position, Curvature, Thickness e ID, com a cobertura dos raios e os pares high/low, para a pintura (Capítulo 11) |
| Rota C (criatura fechada) | Um low, um texture set, um bake |
| Rota P (equipamento) | Um bake por slot, contra o high daquele slot; atenção às camadas de tecido |
| Verificação | Cobertura e contagens automáticas, mais o olhar de quem produz no par high/low |
| Tempo | 15 min |

## O que o bake produz

Raios partem do low e procuram a superfície correspondente no high. O resultado é um conjunto de mapas:

| Mapa | O que registra |
|---|---|
| Normal | A direção da superfície; reproduz o relevo do high na iluminação |
| AO (oclusão ambiente) | A sombra nos contatos e cavidades |
| World Space Normal | A direção da superfície no espaço do mundo; orienta máscaras |
| Curvature, Position, Thickness | Cristas, posição e espessura; também orientam máscaras |
| ID | As cores que separam os materiais |
| Máscaras semânticas | Regiões com significado dentro de um material, como costura ou sujeira de contato |

O normal map não corrige construção. Silhueta errada, abertura fechada ou camada perdida precisam estar certas no low antes daqui.

## Congele a geometria e o referencial

Congele tudo que alimenta o bake: malha, UV, modificadores e transformações. Dois detalhes mudam o resultado sem aparecer na imagem:

- **Triangulação.** O programa divide faces de muitos lados em triângulos, e essa divisão pode mudar quando os vértices se movem.
- **Base por canto.** O normal map usa um referencial local (tangente, bitangente e normal) calculado em cada canto de cada face. O padrão do projeto é o MikkTSpace.

**Regra:** bake e exportação usam a mesma triangulação e a mesma base por canto; por isso o low é triangulado antes do bake. **Por quê:** o normal map só é lido certo no referencial em que foi gravado. Um low com faces de muitos lados saiu sem tangentes no FBX, e o programa de pintura recalculou as dele em outra triangulação, manchando o normal da cabeça.

Confira também que o bake sai na resolução do master, 4096. Um bake em 2K não cobre uma peça declarada em 4K.

## Rode o bake

Na rota C, quem assa é o UzPainter: os sete mapas saem de um comando só, sem abrir projeto de pintura. Ele lê um plano, um arquivo em formato JSON com as duas malhas e as distâncias:

```json
{
  "schema": "uzpainter/bake/1",
  "name": "Criatura",
  "mesh": "uv/Criatura_Low.fbx",
  "high": "Criatura_High_Rotulado.fbx",
  "parts": "pecas.json",
  "rays_cm": [0.4, 0.9],
  "ao": {"distance_cm": 25},
  "curvature": {"radius_cm": 0.5},
  "thickness": {"distance_cm": 5}
}
```

```powershell
Tools/uzpainter/zig-out/bin/UzPainter.exe bake bake.json --out bake
```

`pecas.json` é o mesmo arquivo de peças da UV (Capítulo 9). O low tem um material só, o do texture set; se tiver mais de um, o plano diz qual assar, em `texture_set`. O comando grava um PNG por mapa, em 4096, com 16 bits por canal (o ID, com 8), e um relatório. O raio (`rays_cm`) é até onde cada linha procura o high, para os dois lados do low. Ferramentas mais antigas dividem isso em dois números: o **cage**, um envelope afastado do low de onde os raios partem, e o alcance deles.

1. Use o low aprovado como destino e o high rotulado como fonte.
2. Dê os raios em ordem, o mais curto primeiro. O curto fica na própria peça. O longo só entra nos texels em que o curto não achou nada.
3. Leia no relatório a fração de acertos de cada peça e as regiões que faltam no ID (`regions_missing`).
4. Olhe as peças com menos acertos, sobretudo em junções, laterais e cavidades, e ajuste as distâncias.
5. Confira o ID: nenhuma cor faltando, nenhuma trocada.

Estas distâncias funcionaram e servem de partida:

| Criatura | Raios | Alcance do AO | Raio da curvatura | Alcance da espessura |
|---|---|---|---|---|
| Serpente pequena, 1,2 m | 4 e 9 mm | 25 cm | 0,5 cm | 5 cm |
| Serpente de 3,6 m, com placas empilhadas | 3, 6 e 12 mm | 25 cm | 0,5 cm | 5 cm |
| Quadrúpede pesado, 4,2 m | 8 e 30 mm | 60 cm | 1,5 cm | 15 cm |

A etapa pede 99,5% de acertos, salvo outro piso escrito no arquivo da criatura. Num humanoide pesado, com 2,9 milhões de triângulos no high, os sete mapas levaram 12 segundos e 2,8 GB de memória numa placa RTX 4090. Sem uma placa que sirva, os raios rodam no processador, e demora mais.

O ID lê as cores de material do high rotulado. No miolo de cada material, a cor dele precisa ser igual ao rótulo do high naquele ponto (portão R3, Capítulo 11).

Os sete mapas entram importados no projeto de pintura. Use um projeto por peça, normal no formato OpenGL e a resolução final. Com mais de uma peça, confira qual high o plano aponta antes de cada bake (lição 37). O bake da UzToolbox (Capítulo 20) serve de conferência cruzada.

### Tecido em camadas e peças finas

Em tecido, o raio pode atravessar a roupa e acertar o forro. Curto demais, ele também erra: num robe em camadas, 3 mm de cage e 6 mm de raio faziam os raios pegar a camada vizinha onde o low se afastava do high. Com 6 mm, 14 mm e um low mais denso, não sobrou nenhum raio perdido no normal.

**Regra:** acerto de raio não prova correspondência certa. Em roupa fina, examine o AO entre a casca externa e o forro. **Por quê:** o raio pode ter atingido a camada errada e, mesmo assim, contar como coberto.

Peças finas na frente de outra superfície têm o mesmo risco no ID. Confira costelas, garras e tiras uma a uma (Capítulo 6).

Duas chaves do plano ajudam aqui, quando o arquivo de peças diz o material de cada uma:

- **`kin`** diz que outros materiais uma peça pode mostrar. Com `{"Pele": ["Ferida", "Unha"]}`, o raio longo que sai da pele aceita ferida e unha e recusa o osso da peça vizinha.
- **`loose`** nomeia o material que pende solto na frente das outras peças, como um avental sobre as pernas. O raio curto que bate nele conta como erro e segue para o raio longo.

O cabelo em cards não entra no bake. Ele não tem high de onde projetar, e os mapas vêm do atlas de fios (Capítulo 12).

### Máscaras transferidas do high

Uma máscara semântica marcada no high, como costura ou um tipo de couro, passa do high para o low pela mesma busca de superfície do bake: `Pipeline/painting/garment_material_masks.py` lê o low e o high por `garment_io.py`. Crie uma imagem por máscara, na resolução final, marcada como dado (`Non-Color`) e não como cor. Grave em 16 bits, com padding (a extensão dos valores além da borda das ilhas).

## Diagnostique o AO antes de usar

**Regra:** `AO = 0` numa superfície em uso é falha de projeção até prova em contrário. **Por quê:** quando o raio não acha superfície, o mapa grava zero, e zero parece sombra total. Num bake, 171.408 texels, 1,7% da superfície usada, saíram assim (lição 38).

1. Marque o AO zerado e as regiões muito escuras (`AO < 0,02` é um bom começo).
2. Cruze essas regiões com a cobertura dos raios.
3. Separe falha de raio, região escondida e buraco real. A cor preta sozinha não classifica nada.
4. Refaça o bake das regiões perdidas com alcance calibrado.

Num chapéu, o segundo bake recuperou uma mancha na copa e foi aplicado só onde o primeiro falhou. O rasgo real da aba recebeu máscara própria.

Preserve o mapa bruto de cada bake, com a cobertura e as máscaras de diagnóstico. Conte em separado os texels marcados e os modificados, em todos os estágios. Um relatório que só conta o reparo final esconde as substituições anteriores.

O AO acompanha a peça até a entrega como textura de oclusão. Como ele escurece a cor base é assunto do Capítulo 11.

## Compare low e high

Renderize o low com o normal produzido e o high, os dois em material neutro e sem pintura. Use a mesma câmera, a mesma luz e o mesmo enquadramento, com closes nas regiões de risco. O low precisa ficar idêntico ou muito próximo do high em silhueta, camadas, aberturas e dobras.

Um halo que não sai pode ser defeito de geometria, não de bake. Num livro, a suavização do low arredondou um degrau de suporte. A correção recuperou o degrau e só depois ajustou o cage. Mais amostras tratam serrilhado, mas não recuperam um degrau perdido.

**Regra:** julgue o bake em vistas inteiras iluminadas, no enquadramento do jogo. **Por quê:** perseguir artefato de close custa dias e não muda a peça. Num crânio de montaria, pontinhos dentro das fendas nasais, uma linha de sombreado no focinho e a borda poligonal da narina levaram a 12 tentativas e mais um dia de diagnóstico. A linha vinha do normal com a sombra, a borda era do próprio low, e a auditoria do AO no focinho não achou falha de raio. Registre o que só aparece em close e siga. Falha de raio em área grande, silhueta errada ou mapa quebrado continuam voltando à causa.

## A checagem antes da pintura

Antes de liberar, confirme na versão exata que vai para a pintura:

- geometria e UV aprovadas nos capítulos anteriores;
- cada face em exatamente um texture set;
- base tangente e convenção do normal declaradas;
- cobertura válida de normal e AO;
- ID sem material faltando;
- par high/low olhado e registrado.

A ferramenta de checagem audita e grava evidências. Ela não pinta, não repara e não salva a cena. Número aprovado não substitui o olhar.

**Regra:** mudança de malha, UV, triangulação ou base invalida os mapas. **Por quê:** eles pertencem à superfície exata em que foram gerados. Refaça os bakes, leve a malha nova para o projeto de pintura e descarte as exportações antigas. A correção de um rótulo do ID é o único caso mais barato: malha e UV não mudam, e só o ID é assado de novo.

## Armadilhas

- **Halo que não sai com ajuste de cage.** O low perdeu um degrau (lição 39). Compare a construção com o high, corrija a geometria e só depois recalibre.
- **Mapas planos numa peça só.** O set foi assado contra o high de outra peça (lição 37). Releia a fonte antes de cada bake.
- **Pintar sem high de origem.** Um low usado como a própria fonte de detalhe sai chapado (lição 37). Confirme o high antes de começar.
- **Relevo duplicado.** O mesmo canal de altura entrou no normal combinado e de novo como relevo na cena de revisão (lição 43). Use a contribuição uma vez só.
- **Mancha preta tratada como sombra.** Cruze com a cobertura antes de pintar por cima.
- **Distância copiada de outra peça.** Um valor bom para o chapéu atravessa uma roupa fina. Calibre pela espessura.

Checklist desta etapa: [Apêndice B, item B.10](B-checklists.md).

Onde está o código: [guia do bake no UzPainter](https://github.com/uzmigames/uzpainter/blob/main/src/bake/BAKE.md) · [`Pipeline/creature/bake_stage.py`](../../Pipeline/creature/bake_stage.py) · [`Pipeline/creature/uz_bake.py`](../../Pipeline/creature/uz_bake.py) · [`Pipeline/archive/blender/painting/toolbox_bake_stage.py`](../../Pipeline/archive/blender/painting/toolbox_bake_stage.py) · [`Pipeline/archive/blender/painting/bake_review_blender.py`](../../Pipeline/archive/blender/painting/bake_review_blender.py) · [`Pipeline/archive/blender/painting/bake_normal_pair.py`](../../Pipeline/archive/blender/painting/bake_normal_pair.py) · [`Pipeline/painting/garment_io.py`](../../Pipeline/painting/garment_io.py) · [`Pipeline/archive/blender/qa/prepaint_blender.py`](../../Pipeline/archive/blender/qa/prepaint_blender.py) · [`Docs/Gates/bake.md`](../../Docs/Gates/bake.md)
