# Capítulo 18 — Render de revisão e comparação com a referência

O render de revisão é a imagem que sustenta uma decisão visual: a peça, em condições fixas, ao lado da referência do personagem. Ele existe para ser comparado, não para ser bonito. Este capítulo fixa a luz, a câmera e o modo de ler as diferenças. O que cada portão exige está no Capítulo 19.

## Um padrão só para todas as peças

Num personagem de várias peças, o livro parecia mais escuro que a túnica e o chapéu, e ninguém sabia dizer se a falha estava na pintura ou na luz. A causa era simples: cada peça tinha a sua iluminação. Com luzes diferentes, imagens lado a lado não provam nada.

**Regra:** todas as peças e todas as etapas usam o mesmo padrão de imagem, no UzCatalog. **Por quê:** só com a mesma luz, a mesma exposição e a mesma câmera dá para separar uma mudança de pintura de uma mudança de iluminação.

**Regra:** a luz de comparação é calibrada uma vez por personagem, a partir das referências dele, nunca por peça. **Por quê:** ajustar a luz para agradar uma peça destrói a comparação com as outras e esconde defeito real. Se a peça diverge sob essa luz, o erro está na pintura ou na geometria.

## O padrão comum

O UzPainter entrega os mapas; quem mostra a peça para julgamento é o UzCatalog, sem janela. O padrão está em `Pipeline/render/Render-Comparison-Standard.json`. Dois termos antes da tabela: HDRI é a imagem de ambiente usada como fonte de luz; EV é o valor de exposição, e 0 EV é o neutro.

O UzPainter também fotografa a peça pintada, com o comando `look`, e lê o mesmo arquivo do padrão com `--light`. Isso serve para achar defeito durante a pintura. O julgamento é na prancha do UzCatalog.

| Controle | Valor do padrão |
|---|---|
| Cor | Linear Rec.709, saída sRGB Standard |
| Exposição | 0 EV; força do World em 1 |
| HDRI | Studio White Soft em EXR, lido como Linear e conferido por hash |
| Ambiente | World infinito, sem luzes extras; fundo neutro RGB 89 só para a câmera |
| Pós-efeitos | Sem AgX ou Filmic, curvas ou compositor |
| Imagem | 1200×1200, 256 amostras, seed 0, sem redução de ruído |

Três medidas sustentam o padrão:

- **O cinza de 18% sai em RGB 118.** Se o cartão cinza der outro valor, a cor ou a exposição está errada.
- **O fundo não contamina a peça.** Ligar e desligar o fundo neutro mudou o erro médio entre 0 e 0,001 em 255 níveis. Vale para a esfera infinita sem piso, não para cúpula com piso.
- **O ambiente não leva rotação extra.** Um livro, um cartão cinza e uma esfera refletiva provaram isso.

Dois programas de render nunca dão a mesma imagem. Diferença de material entre eles se registra; não se esconde com exposição.

Antes de publicar uma comparação, releia o estado real do programa: HDRI e hash, exposição, cor, orientação, câmera e canais ligados no material. Se algo divergir, reaplique o padrão e leia de novo. Trocar de programa, de HDRI ou de shader derruba a equivalência anterior. Prévia rápida pode reduzir resolução e amostras, desde que mantenha câmera, luz e exposição e diga que foi reduzida.

## A luz da referência: o preset ref_match

O padrão comum põe todas as peças sob a mesma luz. O preset `ref_match` compara a peça com a referência. A calibração usada como base foi medida nas imagens de referência do primeiro personagem:

- luz principal suave, vinda da esquerda da câmera, 6° para o lado e 45° acima do eixo de visão;
- luz de preenchimento com 0,1 da intensidade da principal, sem luz de contorno;
- exposição 0 EV e saída sRGB;
- HDRI gerado por ferramenta, com hash registrado, nunca editado à mão.

A luz acompanha a câmera, não o mundo. Frente, costas e lados recebem a mesma luz, como nas imagens de referência; sem isso, as costas ficariam em contraluz. O fundo é um gradiente visível só para a câmera e não ilumina a peça.

A câmera é ortográfica, sem perspectiva, ajustada por marcos do corpo: topo do crânio, centro do crânio e sola do pé. Assim o personagem ocupa na imagem o mesmo tamanho e a mesma posição que tem na referência.

## A prancha de comparação

A prancha é a peça central da evidência: a referência em cima, o render da mesma vista embaixo, uma coluna por vista. Ela mede o tom, pelos percentis 10, 50 e 90 da luminância, e a saturação, só na área em que a peça existe nas duas imagens.

Para comparar um material, monte pares de recortes na mesma escala, sem alterar cor nem perspectiva. Antes de recortar, iguale o quanto a peça ocupa do quadro e fixe a câmera. Uma peça menor no quadro parece ter menos detalhe, e a comparação passa a medir enquadramento.

## Primeiro sem luz, depois com luz

O BaseColor é o mapa de cor da peça, sem iluminação. O diagnóstico sem luz mostra esse mapa como se ele emitisse a própria cor. Ele separa o que foi pintado do que a luz acrescentou.

**Regra:** olhe o BaseColor sem luz antes do material iluminado. **Por quê:** o relevo pega luz justamente onde a máscara está quebrada, e closes iluminados já pareceram aceitáveis com a borda serrilhada por baixo (lição 45).

Leia as diferenças nesta ordem:

1. BaseColor sem luz: o conteúdo da pintura.
2. Cartão cinza e esfera refletiva: a força e a direção da luz.
3. Material completo: tecido, relevo e rugosidade.

Se o BaseColor bate com a referência e o iluminado não bate, procure a causa em luz, normal, rugosidade, sombra ou geometria antes de tocar na cor. A faixa de um cinto saiu com luminância de 12 a 19 no render contra 77 na referência, com o BaseColor praticamente igual. Ela estava cerca de 4 mm para dentro da face do cinto, na sombra dele; sem o cinto, a mesma faixa saía 110, 99 e 91. Clarear a tinta teria escondido um defeito de construção. A correção foi alinhar a faixa com a face do cinto.

Confira também o normal ligado no material. Em cenas com bakes antigos, o primeiro nó de normal pode estar solto ou apontar para outra UV. Num livro, o normal de uma rodada foi somado ao relevo de outra, e as prévias foram descartadas. O mesmo relevo nunca entra duas vezes.

## A imagem que cada etapa mostra

| Etapa | O que olhar | Quem olha |
|---|---|---|
| High | Todas as vistas da referência, na vista inteira, em material neutro (clay) | Um revisor, no G1 |
| ID por região | O ID iluminado: cada material no lugar, borda na dobra | Quem produz |
| Low e níveis de detalhe | Forma em frente, costas, lados e três quartos; as trocas de nível | Quem produz |
| UV | A folha de UV e o checker, a textura quadriculada que revela estiramento, no mesmo enquadramento | Quem produz |
| Bake | Low com mapas ao lado do high neutro, mesma câmera e luz, em oito pares | Quem produz |
| Pintura | BaseColor sem luz e material completo dos mapas exportados; frente, costas, lados e closes; os olhos de perto | Um revisor |
| Rig | As poses de amplitude, com o peso deformando a malha | Quem produz |
| Engine | Render no enquadramento do jogo e poses em movimento, ao lado da referência | Quem produz, no G2; o dono na primeira criatura e na amostra |

Na rota P entram duas imagens a mais: cada peça encaixada, sozinha e no conjunto, e a montagem completa em seis vistas antes de qualquer low (Capítulo 7).

A decisão se toma na vista inteira, no enquadramento do jogo. O close serve para inspecionar: no corpo inteiro, uma fivela tem poucos pixels, e sem close ninguém a examinou. O que o close revela e a vista inteira não mostra vira nota, não reprovação.

## Métricas apoiam, a visão decide

**Regra:** medida de silhueta, erro médio, faixa de tom e saturação apoiam a inspeção visual e nunca a substituem. **Por quê:** um resultado visivelmente pior que a referência falha mesmo com todos os números passando. A faixa do cinto mostra o inverso: a cor medida estava certa, e o defeito era a sombra.

Cada decisão guarda no registro da peça as versões exatas, o hash do padrão e do HDRI, a câmera, as imagens vistas, as diferenças e a causa confirmada. Mudou malha, UV ou bake, as imagens antigas deixam de valer.

## O visualizador de resultados

O visualizador é o UzCatalog, um programa do Windows. O código é aberto e faz parte do [UzToolbox](https://github.com/uzmigames/uztoolbox/tree/main/catalog) (Capítulo 20). Abra com duplo clique `Toolbox/out/catalog/Release/UzCatalog.exe`. No alto ficam quatro abas: Creatures, Players, Maps e VFX (VFX ainda está vazia). Em cada aba, a lista é organizada por bioma, com foto, e cada bioma abre ou fecha com um clique no título (o bioma de cada um fica em `Environments/biomes.json`). O programa mostra o modelo 3D mais novo de cada criatura, com os números da malha, as texturas e as animações. Sobre o modelo aparecem os triângulos, os vértices, os quadros por segundo e os botões dos níveis de detalhe (LOD0 a LOD3). Um selo verde marca as criaturas finalizadas. Um cenário aparece em cenas 3D: o level inteiro, sala por sala, e as peças de que ele é feito (alvenaria, rochas, relevo, props). Um clique mostra uma sala ou uma peça sozinha, e a sala vem com a foto dela no jogo. A lista dessas cenas fica em `Environments/<Nome>/catalog.json`.

Um modelo em construção aparece na lista desde o conceito, com uma barra de progresso das etapas. Entre o conceito e o high fica o `Pre-high`: um esboço em formas simples, no tamanho real e com cores chapadas, trocado parte por parte pelo estado mais novo. A aba `process` abre na etapa atual e mostra as imagens que interessam de cada uma: conceito, high, regiões de ID, UV, bake, pintura e rig. A partir da pintura, a aba `model` vem primeiro. A aba `screenshots`, das fotos de divulgação, é explicada adiante. As correções continuam no registro de ocorrências (Capítulo 17).

No meio, o botão esquerdo gira, o direito move e a roda aproxima. A barra de cima troca entre pintura, argila, malha e UV, e liga o esqueleto. Cada mapa tem uma chave para desligar: é o jeito mais rápido de descobrir de qual mapa vem um defeito. Um clique na textura abre a imagem na resolução real.

**Regra:** toda versão nova entra no visualizador antes de o dono ser avisado, e a criatura só está pronta quando ele mostra `finished`. **Por quê:** é ali que o dono acompanha o trabalho; um "pronto" no chat sem o selo verde ainda tem etapa faltando. Quem fez a etapa atualiza e olha:

```powershell
python Pipeline/panel/portal.py --build "Creatures/<Família>/<Criatura>/<peça>"
Toolbox/out/catalog/Release/UzCatalog.exe --model "<Família>/<Criatura>" --ui --screenshot saida.png
```

Trabalho de mais de um minuto deixa um aviso na lista enquanto roda, com `Pipeline/panel/now.py`.

### Como ele desenha
O renderizador é próprio, em C++ com Direct3D 11, a interface gráfica do Windows para a placa de vídeo. Não há engine por trás.

| Parte | O que ele usa |
|---|---|
| Material | O modelo físico de reflexo dos jogos (GGX, com sombra entre microfacetas e Fresnel), com metal e rugosidade lidos do ORM |
| Luz | O estúdio do `ref_match`: uma luz principal presa à câmera e um preenchimento suave de céu e chão |
| Sombra | Uma sombra de borda suave da luz principal e uma sombra de contato no chão |
| Imagem | Suavização de serrilhado em 4 amostras, câmera sem perspectiva e nenhum efeito por cima |
| Animação | Os clipes reais do rig, com a malha deformada na placa de vídeo |
| Movimento | No máximo 60 imagens por segundo, desenhadas menores e ampliadas pelo FSR 1, da AMD; parado, o modelo é redesenhado em tamanho cheio |

**Regra:** o visualizador não embeleza nada: sem curva de tom, sem halo de brilho, sem nitidez artificial na imagem parada. É nela que se julga o modelo; em movimento, o FSR amplia e afia a imagem para poupar a placa de vídeo, e o botão `FSR` desliga isso. **Por quê:** o que aparece bonito ali está bonito nos mapas, e o que aparece errado se corrige no mapa, no bake ou na malha, nunca na luz do programa. Na engine o modelo fica um pouco diferente, porque lá entram a luz e os efeitos da cena.

**Regra:** a luz e o sombreamento dele só mudam por ordem do dono, com o mesmo modelo comparado antes e depois. **Por quê:** todas as criaturas são julgadas sob ele, e uma luz nova muda o julgamento de todas.

O mapa de AO, o sombreamento de contato do bake, precisa estar entregue em 16 bits e ligado; sem ele, a peça perde definição nos contatos.

Ele só desenha quando algo muda e mantém um modelo por vez na placa de vídeo, por isso pode ficar aberto durante o trabalho.

## Fotos de divulgação: um cenário para cada criatura

Depois de pronta, a criatura ganha fotos para a loja e para a propaganda. Elas são tiradas num cenário 3D montado só para ela, com objetos do bioma onde vive. Foto de divulgação nunca serve de evidência para decidir cor: isso continua sendo papel da prancha.

O cenário fica na aba `screenshots` do UzCatalog, ao vivo. Um clique numa foto da lista leva a câmera até o lugar onde ela foi tirada. Dali você anda pelo cenário, muda lente, foco e luz, e tira outras fotos. A aba só aparece quando a criatura está finalizada e já tem um cenário configurado.

### Invente um lugar que só serve a ela

Comece por uma frase que diga onde a criatura vive e o que faz ali. Um urso que pesca pede a beira de um rio, com o tronco caído onde ele espera e as espinhas do que já comeu. É essa frase que escolhe os objetos.

**Regra:** quando os objetos do bioma não contam a história da criatura, faça objetos novos. **Por quê:** um cenário só com peças genéricas serve a qualquer uma, e a foto não diz nada sobre esta. Os objetos novos servem depois ao level. Antes de gerar, mostre a imagem do lugar, as pranchas e o custo, e espere a aprovação.

Faça cerca de dez fotos, sem repetir ângulo nem ideia: corpo inteiro, rosto de perto, ameaça com câmera baixa, ataque, grupo, descanso, costas e a vista do jogo.

### Monte e corrija no visualizador

O cenário é um arquivo de dados com as peças, as luzes, as câmeras e as poses. O UzCatalog o desenha em segundos. Na própria aba dá para arrastar, girar, trazer e tirar peças, trocar a animação e o quadro da criatura e mexer em cada lâmpada. O botão `keep the changes` grava o arquivo e refaz a foto da lista.

**Regra:** cenário se monta no visualizador, nunca pela foto final. **Por quê:** na foto final, cada ajuste custa minutos de render, e cinco renders ao mesmo tempo já travaram o computador.

### Ilumine como fantasia sombria

- **Principal** branca, de lado e do alto; **recorte** frio e forte, por trás; quase nada vindo da câmera.
- **Luzes de rebalta:** duas lâmpadas âmbar, pequenas, no chão à frente da criatura. Tiram barriga e queixo do preto sem apagar a sombra.
- **Cor só onde algo queima.** O frio do fundo contra o quente do fogo é o que separa a criatura da parede.
- **Fogo são duas coisas:** a chama que se vê, uma malha que brilha, e a lâmpada que ilumina em volta dela. Uma sem a outra parece falsa.
- **Lâmpada dentro da névoa** aparece como mancha borrada ao lado da criatura. Tire da névoa as lâmpadas que ficam dentro do quadro e deixe só os fachos que vêm do alto.

### Tire a foto final

O visualizador tira a foto rápida, em 1920 por 1080, na hora. A final ainda sai do Blender em 4K, a única etapa que o usa,, com a luz calculada por traçado de raios, uma por vez e em segundo plano. Cada uma leva cerca de oito minutos numa RTX 4090. Só renderize em 4K o cenário que já foi olhado no visualizador, e olhe cada foto em tamanho real, por partes.

Se a loja pedir imagem do jogo rodando, diga que estas foram feitas fora da engine.

### O limite da densidade

Close de foto passa da densidade do jogo. A 9 px/cm, um close de 85 mm da mandíbula pede cerca de 19,5 px/cm na tela, e a textura parece borrada (lição 74). Só para as fotos, a pintura pode sair em 8K e receber um relevo de detalhe: a amostra de material de cada região, projetada no tamanho físico dela (60 a 100 px/cm), com poros finos na carne. Os mapas do jogo ficam na resolução da classe. A exportação em 8K pelo UzPainter ainda não foi medida.

## Armadilhas

- **Comparar enquadramentos diferentes.** Uma prancha inteira teve de ser refeita por isso. Fixe câmera, proporção e ocupação do quadro antes.
- **Julgar por uma vista favorável.** Uma roupa foi declarada igual à referência sem close da fivela, e o cinto estava deformado. Olhe todas as vistas e as peças duras de perto.
- **Compensar geometria com tinta.** Se a cor bate sem luz, corrija a construção.
- **Apresentar imagem de rodada antiga.** Render velho com malha nova não prova nada. Gere de novo ou diga a rodada.
- **Refazer o cenário e esquecer as fotos da lista.** A cena ao vivo muda e as miniaturas ficam com o cenário antigo. Refaça as duas coisas juntas.
- **Renderizar várias fotos ao mesmo tempo.** A memória da placa acaba e o computador trava. Uma por vez, com trava entre as sessões.

Checklist das fotos: [Apêndice B, item B.18](B-checklists.md).

Onde está o código: [`Pipeline/render/Render-Comparison-Standard.json`](../../Pipeline/render/Render-Comparison-Standard.json) · [`Pipeline/creature/check_views.py`](../../Pipeline/creature/check_views.py) · [`Pipeline/render/board_ref_vs_render.py`](../../Pipeline/render/board_ref_vs_render.py) · [`Pipeline/panel/README.md`](../../Pipeline/panel/README.md) · [`uzmigames/uztoolbox`, `catalog/`](https://github.com/uzmigames/uztoolbox/tree/main/catalog) · [`Docs/Screenshots-Guide.md`](../../Docs/Screenshots-Guide.md)
