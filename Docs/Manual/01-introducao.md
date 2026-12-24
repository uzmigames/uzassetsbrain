# Capítulo 1 — Introdução: o que esta pipeline entrega

Esta pipeline transforma o conceito de uma criatura num pacote pronto para jogo: modelo, texturas, rig, animações e a configuração na engine. O padrão vem de criaturas feitas à mão que as lojas de assets já aprovaram. Este capítulo diz o que é "pronto", de onde vem o método e quais princípios valem em todas as etapas.

## Pronto é o pacote completo

Uma malha pintada não é entrega. A criatura sai da engine com tudo o que um jogo em terceira pessoa precisa:

| Componente | O que é |
|---|---|
| Skeletal Mesh | A malha final, que deforma pelos ossos do esqueleto, com seus níveis de detalhe |
| Materiais e texturas | BaseColor, Normal e ORM em 8 bits; mapa emissivo quando a criatura brilha |
| Physics Asset | Corpos físicos medidos na malha, prontos para o ragdoll (o corpo solto na física) |
| Control Rig | Controles para criar e editar animação dentro da engine |
| Animações | O conjunto de jogo e de montaria: locomoção, giro, pulo, nado, sono, ataques, reações, quedas e morte |
| Animation Blueprint | A lógica que escolhe e mistura os clipes |
| Cena e imagens | Uma cena de exemplo e as vistas de apresentação |

O Capítulo 15 detalha o pacote e a pasta final com todos os arquivos.

## Orçamento: medido em criaturas aprovadas, fixado por classe

Nas criaturas que a Fab e a Unity Asset Store aprovaram, o LOD0 (o nível de detalhe mais alto) vai de cerca de 40 mil a 300 mil triângulos por criatura, e a maioria fica entre 75 mil e 125 mil. Corpos grandes usam texturas 4K; criaturas menores e peças secundárias, 2K. Cada criatura tem de quatro a sete variantes de cor.

Dessas medidas saíram os orçamentos por classe de tamanho, que são a regra de hoje (Capítulo 8). A aprovação de uma loja informa o padrão, mas não garante desempenho em qualquer jogo nem aprova sozinha um modelo novo: cada entrega cumpre o próprio contrato, o documento que fixa altura, orçamento, partes e contagens da criatura.

## A base é a rota manual

O método com agentes automatiza um processo que já funcionava à mão:

| Etapa manual | Resultado |
|---|---|
| Base mesh | Estrutura inicial, de preferência já preparada para animação |
| ZBrush | High poly: o modelo denso, com o detalhe da escultura |
| InstaLOD | Low poly: a malha leve do jogo, já com UV (o mapeamento da superfície para a textura) |
| Blender | Pesos: quanto cada osso move cada vértice |
| Substance Painter (na pipeline, o UzPainter) | Bake (o detalhe do high passado para texturas do low) e pintura |
| Unreal | Animações adaptadas ao esqueleto, controles, materiais e render final |

À mão, uma pessoa experiente faz cerca de uma criatura por dia, com duas a três horas de trabalho direto. É uma comparação que pede cuidado: modificar uma base comprada, com rig e animações prontos, é mais simples do que reproduzir um conceito do zero.

**Regra:** parta do método comprovado e automatize as etapas dele. **Por quê:** inventar um método novo a cada criatura impede a repetição e já causou semanas de trabalho sem entrega.

## Cinco princípios que valem em todas as etapas

**A referência define o alvo.** Provar que o low é fiel ao high prova só isso, não a correspondência com o conceito. Toda comparação usa a mesma câmera e a mesma luz para a referência e para o modelo (Capítulo 18). Antes de chamar uma assimetria de defeito, confira a mesma região na referência: pode ser desenho.

**Rodar uma ferramenta não é aprovação.** Uma peça pode passar em toda contagem e continuar visivelmente pior que a referência. Números cuidam do que é mensurável; o olho decide nos portões visuais.

**Falha volta à causa.** Pintura não encobre geometria ruim, luz escura não esconde detalhe ausente, equipamento não disfarça construção torta. O defeito é corrigido na etapa que o produziu, e o que vem depois dela é refeito.

**O que está pronto só muda com ordem.** Um defeito visto depois numa peça aprovada é contado ao dono, com a imagem, e espera a decisão dele. Se ele pedir a correção, ela nasce como versão nova, com validação completa, e a anterior fica guardada ao lado.

**Bom no enquadramento do jogo, sem pequenas falhas visíveis.** O padrão AAA é premissa: falha pequena que aparece na vista inteira é corrigida antes de dizer "pronto". O que só aparece num close que o jogador nunca vê é anotado, e a etapa avança.

## Dois produtos a partir do mesmo trabalho

| Produto | Organização | Peças rígidas |
|---|---|---|
| Criatura (monstro ou NPC) | Uma malha só, com um ou poucos materiais e um rig | Fazem parte da malha, com peso total num osso |
| Equipamento de jogador | Peças separadas por slot de jogo, trocáveis | Viram malhas estáticas presas a um ponto do esqueleto |

A decisão entre os dois é tomada antes das referências, porque muda a rota inteira (Capítulo 2). O monstro que nunca troca de roupa não precisa de corpo completo por baixo: anatomia escondida não é construída.

![As mesmas peças geram a criatura para o jogo e o equipamento que um jogador pode usar.](images/diag-dois-produtos.svg)

## O que este livro não cobre

O manual trata da produção e da revisão de recursos 3D. Não ensina level design, gameplay nem efeitos visuais; a cena de exemplo e o Animation Blueprint entram como partes do pacote, não como projeto de jogo.

Também não há liberação comercial automática. As licenças de bases e de geradores precisam permitir a distribuição; confira os termos comerciais do seu plano do Meshy antes de vender algo gerado nele. As licenças dos dois geradores que rodam no próprio computador foram lidas e permitem uso comercial (Capítulo 20).
