# Capítulo 13 — Rig, pesos e poses

Esta etapa prepara o modelo pintado para se mover. O rig é o esqueleto digital que move a malha; o peso liga cada vértice a um ou mais ossos; a pose é uma configuração dos ossos num instante. O resultado é um esqueleto medido no próprio modelo, com pesos que aguentam poses extremas, e é dele que a animação parte.

| Ficha da etapa | |
|---|---|
| Entra | O low com UV (Capítulos 8 e 9); quando há base rigada, a base e seus pesos (Capítulo 4). A pintura não precisa estar pronta: ela segue ao lado |
| Sai | A malha ligada ao esqueleto e as poses do teste de amplitude renderizadas, para a animação (Capítulo 14) e a engine (Capítulo 15) |
| Rota C (criatura fechada) | Um esqueleto para a malha inteira, escolhido pelo arquétipo |
| Rota P (equipamento) | Pesos por transferência do corpo-base; itens rígidos presos num ponto de encaixe, sem pesos |
| Verificação | Checagens numéricas e o olhar de quem produz sobre as poses; a deformação volta a ser vista no portão G2, na engine |
| Tempo | 20 minutos |

## Escolher o esqueleto pelo arquétipo

| Arquétipo | Esqueleto |
|---|---|
| Humanoide | Nomes e hierarquia do manequim padrão da Unreal 5 (o Manny) |
| Quadrúpede com cadeias (tentáculos, cauda) | Padrão próprio, com 86 ossos no primeiro caso |
| Quadrúpede pesado, bípede com cauda, bípede com asas, criatura de seis pernas, serpente | Padrão próprio, um esqueleto por família |

Cada família tem um conjunto de scripts em `Pipeline/rig/`: o esqueleto, a etapa de rig e, em quase todas, os clipes. Comece pela família mais parecida com a sua criatura e adapte as medidas. A família é um ponto de partida, não um molde pronto: a anatomia nova quase sempre pede um ajuste no script e no teste.

**Regra:** o esqueleto de criatura é próprio: nomes, hierarquia, pesos e limites. **Por quê:** quem vende o que produz não pode depender de esqueleto, peso ou animação de outro jogo. Olhar animações de outros títulos como referência é permitido; copiar, não.

### Humanoide: o padrão da Unreal

Usar os nomes do Manny não é gosto, é economia. A ferramenta de retarget da Unreal, que leva animações de um esqueleto a outro, mapeia as cadeias sozinha quando os nomes batem. O Modular Control Rig reconhece o bípede. As animações do Manny e do MetaHuman chegam sem remapeamento. E criatura e equipamento dividem o mesmo esqueleto, o que permite a várias malhas seguir um corpo só na engine.

O núcleo é este: `root` no chão, na origem, depois `pelvis`, `spine_01` a `spine_05`, `neck_01/02` e `head`. De cada lado, `clavicle`, `upperarm`, `lowerarm` e `hand`, com ossos de torção (twist bones), que distribuem o giro ao longo do braço. As mãos têm três segmentos por dedo; as pernas, `thigh`, `calf`, `foot` e `ball`, também com torção. Ossos auxiliares de IK ficam sem peso. IK, a cinemática inversa, move a cadeia inteira a partir da ponta. O conjunto exportado tem cerca de 80 ossos.

A criatura pode ganhar ossos próprios: `jaw`, filho de `head`, e `weapon_r`/`weapon_l`, filhos de `hand`, para animar o item da mão separado. O retarget ignora esses ossos sem quebrar. O alinhamento dos `weapon_` ao ponto de encaixe da mão ainda não foi resolvido.

Na criatura fechada, a ferramenta acha os marcos do corpo em fatias horizontais do low (virilha, ombros, cotovelos, punhos, joelhos, tornozelos, pontas dos dedos) e recoloca o esqueleto sobre eles, sem mudar nomes nem hierarquia.

**Regra:** conte as pontas dos dedos no low antes do rig. **Por quê:** a detecção automática se confunde com mãos grossas. Num personagem estilizado, ela mediu nove pontas numa luva de cinco dedos, e o rig foi reprovado (lição 52). Quando a detecção falha, os marcos são colocados à mão.

### Quadrúpede com cadeias: um exemplo completo

Quatro patas, cabeça com mandíbula e seis tentáculos nas costas, em três pares espelhados:

| Cadeia | Ossos | Quais |
|---|---|---|
| Tronco | 7 | `pelvis`, `spine_01`, `spine_02`, `chest`, `neck`, `head`, `jaw` |
| Patas dianteiras | 12 | 6 por pata: `scapula`, `upperarm`, `forearm`, `wrist`, `hand`, `toe_front` |
| Patas traseiras | 10 | 5 por pata: `thigh`, `shin`, `hock`, `foot`, `toe_back` |
| Tentáculos | 48 | 8 por tentáculo, `chain_<fileira>_<lado>_<nn>` |
| Auxiliares, sem peso | 9 | `root`, `position_marker`, um ponto de encaixe na ponta de cada gancho e um na boca |
| **Total** | **86** | 77 deformam (89,5%) |

A ferramenta mede o esqueleto no low, nesta ordem: o centro dos pés vai para a origem; as cadeias são achadas como as peças altas e separadas acima do dorso, em número dado pelo contrato da criatura; as patas sobem a partir dos pés; tronco, cabeça e mandíbula vêm por último. Se a medição errar na malha real, um plano de rig da criatura corrige proporções ou uma junta isolada.

## Pose de descanso: reta e aberta

A pose de descanso (rest pose) é a pose em que a malha se liga ao esqueleto. No humanoide, é a A-pose da base, com cotovelos e joelhos levemente dobrados para definir a direção de dobra (Capítulo 4). No quadrúpede, a criatura está em pé sobre as quatro patas, com as pernas dobradas como o animal as tem.

**Regra:** tentáculo, cauda, asa e toda cadeia de ossos nascem retos e abertos na pose de descanso, nunca enrolados. **Por quê:** o movimento vem do rig; uma cadeia que já nasce curvada soma essa curva a todas as poses.

Um desvio pequeno do high aceito não pede outra geração. Ele se corrige na pose de que as animações partem (Capítulo 14).

As convenções no Blender são fixas:

- Z para cima, frente em −Y, metros, lado esquerdo da criatura em +X, `root` na origem.
- No esqueleto humanoide, eixo Y ao longo do osso e eixo Z do osso voltado para a frente nos membros e na coluna; joelho e cotovelo dobram em torno do X local.

A conversão para as unidades da Unreal acontece só na cópia de exportação (Capítulo 15).

## Pesos

Cada vértice leva no máximo 8 influências, e nenhum fica sem peso. O método depende do que existe.

**Criatura fechada.** Os pesos nascem do próprio low. No humanoide, a ferramenta espalha a influência a partir de cada osso, como calor (bone heat). As placas duras, reconhecidas pelo material (metal, gema), vão inteiras para um osso só, para se moverem como sólido. No quadrúpede com cadeias, o rig aceito tem 59.716 vértices, nenhum sem peso e no máximo 7 influências por vértice; 157 dobras de pele foram corrigidas antes do teste de poses.

**Corpo sobre base rigada.** Importe a base com Automatic Bone Orientation, emparente o low à armadura, transfira os grupos de vértices com o modificador Data Transfer e suavize todos os grupos.

**Regra:** transfira pesos só com origem e destino na mesma pose, separando superfícies internas e externas. **Por quê:** a transferência usa a proximidade. Com poses diferentes, o vértice pega o osso errado, e a parte interna da boca acaba projetada na pele de fora (lição 51).

**Corpo de ossos ou placas, sem base.** Um corpo rígido não pode dobrar no meio do osso. Num esqueleto de ossos à mostra, o high foi segmentado por distância ao longo da superfície, com sementes em cada osso e nas regiões disputadas: pelve, quadril, crânio e mandíbula. O low recebeu o rótulo por voto dos 8 vértices mais próximos do high: 100% no osso, com suavização só na fronteira e até 4 influências. No fim, 70,3% dos vértices ficaram rígidos. Confira a segmentação num render com uma cor por osso: a fronteira da cor cai na junta, e não há ilhas soltas.

Para peças separadas, o tipo da peça decide:

| Tipo | Exemplo | Pesos | Ponto crítico |
|---|---|---|---|
| Anatomia rígida | Corpo de ossos | 100% no osso; mistura só numa faixa estreita entre dois ossos | O peso por proximidade espalha entre ossos finos |
| Item rígido | Chapéu, cajado, livro | No equipamento de jogador, nenhum; na criatura, 100% em `head` ou `weapon_r/l` | A origem segue a convenção de equipamento (Capítulo 15) |
| Rígido articulado | Ombreira, bracelete, cinto | Constante na peça inteira | A ombreira atravessa cabeça ou peito com o braço erguido |
| Roupa | Túnica, faixa | Transferidos de um corpo auxiliar suavizado | A cava fica em `spine_05` e `clavicle`; `upperarm` entra só na borda |

**Ombreira.** Ela não pode dobrar com o braço. Use peso uniforme de 0,75 na clavícula e 0,25 no úmero. Um gradiente entre os dois ossos deixou à mostra o lado de dentro da peça. Mesmo assim, olhe a peça nas poses: peso constante dividido entre ossos mistura os giros deles e não garante rigidez.

**Saia.** Os painéis centrais, na frente e atrás, levam a média das duas coxas mais `pelvis`, com o peso da pelve diminuindo com a altura. Os painéis laterais seguem a coxa do seu lado. Com a perna levantada, a saia acompanha em parte e a coxa não a atravessa. Ossos de saia para física são opcionais e só entram depois que os pesos por coxa passarem nas poses simples.

## O teste de amplitude (ROM)

ROM (range of motion, amplitude de movimento) é o conjunto de poses de tortura do rig. Cada pose é renderizada e medida na malha deformada.

| Conjunto | Poses |
|---|---|
| Humanoide, 7 | Descanso, braços para cima, braços à frente, agachamento, torção do tronco, cabeça virada, punho fechado |
| Quadrúpede com cadeias, 9 | Descanso, cadeias para trás, para a frente e abertas, passo da pata dianteira, passo da traseira, agachamento, mordida, giro |

Personagens com roupa pedem também cotovelo a 120°, passada e chute, porque é ali que a saia e o quadril falham.

Num corpo com pele contínua, os limites por pose são estes:

- no máximo 2% das arestas esticam mais de 25%;
- nenhuma face vira do avesso;
- nenhuma interseção nova aparece. Ossos a até dois elos de distância (pai, irmão, avô) dividem uma junta, e contato ali é articulação, não colisão.

O quadrúpede com cadeias passou nas nove poses com 0 arestas acima de 25%, 0 faces invertidas e 0 interseções novas. Num corpo de peças rígidas, a tolerância de esticamento cai a zero.

**Regra:** os números não liberam o rig; a vista libera. **Por quê:** um cálculo já reportou contatos de 0 a 2 mm numa pose em que a revisão achou centenas de pares de triângulos cruzados. Ele media uma forma simplificada, não a malha real.

Olhe cotovelos, joelhos, ombros, punhos, dedos e quadris. Procure volume que some na dobra, torção em saca-rolha, faces invertidas e peças que se atravessam. O teste roda de novo na engine, com sete poses, sobre a malha importada (Capítulo 15).

## Control rig: ninguém gira osso direto

**Regra:** toda pose feita à mão passa pelo control rig, a camada de controles sobre o esqueleto, nunca girando os ossos de exportação. **Por quê:** sem controles e sem limites, qualquer rotação é aceita, e é assim que surgem ossos torcidos, mão virada e polegar fora do arco de movimento.

Para humanoides no Blender, são duas armaduras. A primeira é o esqueleto de exportação, limpo e com os nomes da Unreal. A segunda é o control rig, gerado pelo Rigify a partir de um metarig (esqueleto gabarito) encaixado sobre os mesmos ossos. O Rigify entrega IK e FK prontos: IK move a cadeia pelo alvo da mão ou do pé; FK, a cinemática direta, gira osso por osso. A Epic usa a mesma arquitetura na ponte dela entre Unreal e Rigify.

Quatro pontos fazem isso funcionar:

1. O metarig é cópia exata dos ossos.
2. Os ossos de saída são filhos dos ossos de deformação do Rigify, mas com a rolagem (roll, o giro do osso em torno do próprio eixo) do esqueleto de exportação. O Rigify refaz a rolagem dos membros, e copiar direto torceria a malha.
3. Os controles dos dedos têm limite de dobradiça, em um ou dois eixos.
4. Depois do vínculo, a pose de descanso continua idêntica: diferença menor que 0,01 mm por osso.

Na exportação, o movimento dos controles é gravado (bake) no esqueleto de exportação.

O Control Rig que a criatura leva para a Unreal é outro objeto, descrito no Capítulo 15. As animações do quadrúpede são escritas em código, sem control rig no Blender (Capítulo 14).

## Pose por referência

Este método reproduz, pelo rig, a pose de uma imagem: a do conceito, com itens nas mãos. Ele ainda está em validação, porque nenhum resultado chegou a uma entrega. O princípio é não adivinhar: a pose vem de um ajuste com erro medido contra a referência e de uma validação exata na malha.

1. **Marcos.** Leia cada estrutura num close de 6× com grade, na referência e num render de descanso na mesma escala. Diga o que cada marco é: junta, ponta, superfície, região ou item.
2. **Câmera e corpo.** Ajuste por mínimos quadrados, com suposições justificadas (pernas retas, pelve parada). Trave o giro lateral da câmera em 0 e confira o equilíbrio em 3D: uma versão com o giro livre batia na imagem e escondia um corpo inclinado 7° para o lado.
3. **Pega de força.** Resolva o punho na mão sozinha, só com anatomia e contato. Cada dedo tem três parâmetros: duas flexões e a abertura. A última falange segue a do meio, na proporção medida por tomografia em mãos segurando cilindros (Shimawaki, 2019). Os dedos convergem para o escafoide, o osso do punho junto à base do polegar, e a palma e as falanges apoiam no perfil real do cabo.
4. **Mão de apoio.** Construa a mão sobre o item: plana sobre a capa do livro, com cada dedo dobrando só até a polpa tocar. Numa pose com livro, a palma ficou a 1,3 mm e as polpas a cerca de 1 mm, sem nada dentro do livro.
5. **Validação.** Calcule a interseção exata de triângulos na malha deformada: mãos contra itens, dedos entre si, corpo contra braceletes. O alvo é zero.
6. **Prancha.** Monte a referência, o render na câmera ajustada e a sobreposição a 50%, com closes de cada mão. As vistas saem do arquivo exportado, não do arquivo de trabalho. Quando revisores pedem correções em direções opostas, a sobreposição desempata.

## Sockets e equipamento de jogador (rota P)

Socket é o ponto de encaixe de um item num osso, com posição e orientação próprias. Os três padrões são `hand_r_weapon`, `hand_l_weapon` e `head_hat`. Eles vivem num arquivo de dados com nome, osso pai e matriz local. O Blender prende o item com essa matriz, e a Unreal cria os sockets a partir do mesmo arquivo. Como o padrão é único, o item serve em qualquer corpo com o esqueleto.

**Regra:** posicione o item pela matriz da pega em relação ao osso, nunca pela posição que ele tinha no mundo na pose original. **Por quê:** com o item preso ao mundo, mudar a coluna deixou uma varinha 109 mm fora da mão.

As peças deformáveis (túnica, faixa, ombreiras) saem como malhas separadas, pesadas só ao núcleo do esqueleto: pelve, coluna, pescoço, cabeça, clavículas, braços e pernas. Dedos, ossos de torção e ossos próprios da criatura ficam de fora. O motivo está na engine: a peça segue o corpo do jogador, e um osso que o corpo não tem fica preso na raiz e estica a malha.

Uma roupa modelada para um corpo não veste igual num corpo de outras proporções. A forma da peça no outro corpo é calculada pela diferença entre os dois corpos e guardada ao lado da original ([`Docs/Player-Character-Guide.md`](../Player-Character-Guide.md)); fora disso, nunca deforme a peça para caber.

## Armadilhas

- **Costela seguindo o braço.** O peso automático por proximidade se espalha entre ossos finos. Atribua por segmento, 100% por osso, e suavize só na fronteira.
- **Braço esticado até o quadril no ROM.** O rig automático errou as pontas dos dedos ou deixou osso sem peso. Conte as pontas no low e coloque os marcos à mão.
- **Garra no lugar de punho.** Fechar o dedo junta por junta até tocar segura o cabo só pelas pontas, com a palma a 34 mm. Use o modelo de punho, com a palma no cabo.
- **Zero cruzamentos, pega falsa.** Ausência de interseção não prova que a mão segura. Exija palma e falanges encostadas.
- **Junta que não coincide com a malha.** Nome igual de osso não prova posição. Meça a junta contra a superfície antes de pesar (Capítulo 4).

Checklist desta etapa: [Apêndice B, item B.13](B-checklists.md).

Onde está o código: [`Pipeline/rig/`](../../Pipeline/rig) · [`Pipeline/rig/humanoid_rig_stage.py`](../../Pipeline/rig/humanoid_rig_stage.py) · [`Pipeline/rig/chain_quadruped_rig_stage.py`](../../Pipeline/rig/chain_quadruped_rig_stage.py) · [`Pipeline/rig/quadruped_rom_blender.py`](../../Pipeline/rig/quadruped_rom_blender.py) · [`Pipeline/archive/blender/rig/build_controlrig.py`](../../Pipeline/archive/blender/rig/build_controlrig.py)
