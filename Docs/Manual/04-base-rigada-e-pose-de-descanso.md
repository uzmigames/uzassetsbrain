# Capítulo 4 — Base rigada e pose de descanso

Esta etapa fixa a pose em que a criatura será construída. Quando o corpo é humano, ela também entrega a base já rigada que dita essa pose: malha, esqueleto e pesos prontos. A etapa existe porque malha e esqueleto só se ligam bem quando nascem na mesma pose.

| Ficha da etapa | |
|---|---|
| Entra | A rota escolhida (Capítulo 2) e a identidade da criatura (Capítulo 3) |
| Sai | Com base: os renders da pose para as vistas (Capítulo 3) e a base com esqueleto, pesos e recibo (Capítulos 7 e 13). Sem base: a pose de descanso escrita no contrato |
| Rota C (criatura fechada) | Base só quando a anatomia é humana e realista. As outras criaturas fixam apenas a pose |
| Rota P (equipamento) | Sempre com o corpo-base dos jogadores (Capítulo 2) |
| Verificação | Recibo de bind aprovado e renders da pose conferidos |

## Quando a base é necessária

| Criatura | Precisa de base? | De onde vêm a pose e o rig |
|---|---|---|
| Equipamento de jogador (rota P) | Sim | Do corpo-base comum dos jogadores |
| Criatura fechada com anatomia humana realista | Sim | Da base MetaHuman |
| Humanoide fechado sem essa base, como um personagem estilizado | Não | Pose do template de A-pose; rig montado depois, no esqueleto da Unreal |
| Quadrúpede, serpente, criatura alada ou de muitas pernas | Não | Pose de apoio das vistas de descanso; rig montado depois, pelo arquétipo |

**Regra:** decida pela tabela, não por votação. **Por quê:** num humanoide vestido, a rota do corpo foi reaberta como pergunta ao painel. Custou cerca de seis horas, cinco gerações de corpo, uma transferência de pesos que falhou e um rosto destruído por projeção.

## Sem base: fixe só a pose de descanso

A criatura fechada sem base não espera esta etapa inteira. Ela precisa de três definições no contrato antes da geração:

1. **A pose.** Humanoide: A-pose de braços baixos. Quadrúpede ou criatura de muitas pernas: todas as patas no chão, com as curvas naturais das articulações. Cauda, asa, tentáculo e corpo de serpente: retos e abertos.
2. **A altura,** com o ponto de medida.
3. **As contagens** de membros e apêndices.

As vistas de descanso do Capítulo 3 são a autoridade dessa pose, e o high sai nela. O esqueleto vem no Capítulo 13: a ferramenta do arquétipo mede as juntas no próprio low e monta os ossos ali. Por isso a malha pode ser gerada antes de o rig existir, desde que a pose não mude no caminho.

## Rest pose e bind pose

- **Rest pose (pose de descanso):** a pose em que o corpo foi modelado, sem deformação do rig.
- **Bind pose:** a pose em que a malha foi ligada ao esqueleto. É nela que os pesos valem. Peso é a influência de cada osso sobre cada vértice.

Na pipeline, as duas são a mesma. Em humanoides, é a A-pose: braços baixos e afastados do tronco, mãos relaxadas com os dedos separados, pés afastados. Não use a versão de braços abertos a 45 graus. Quando há base MetaHuman, vale a A-pose da própria base.

**Regra:** cotovelos e joelhos ficam levemente dobrados na pose de descanso. **Por quê:** a dobra define para que lado a junta flexiona. Com a junta reta, o solucionador de IK (o cálculo que posiciona uma cadeia de ossos a partir da ponta) pode inverter o membro na animação.

## Tudo nasce na pose de descanso

**Regra:** corpo, roupas e partes duras são construídos na pose de descanso. A pose dramática do conceito só existe depois, através do rig. **Por quê:** uma malha construída em outra pose não corresponde aos ossos, e não existe ligação válida entre as duas.

![Tudo é construído na pose de descanso da base; a pose do conceito só existe através do rig.](images/diag-pose-de-descanso.svg)

A referência dirige identidade, proporção e ordem das camadas. A pose dos braços vem da base. Por isso o conceito é redesenhado sobre a pose de descanso, e não o contrário.

Na montagem de peças (Capítulo 7), cabeça e mãos ficam onde a base as tem, na escala dela. Uma diferença de identidade, como um rosto mais magro, se corrige na fonte, nunca escalando a cabeça.

A base contém só anatomia: sem cinto, pano, roupa, armadura ou arma. Um monstro permanentemente vestido não exige pele escondida sob a roupa, mas o esqueleto continua completo para mover o que aparece. Equipamento separado é construído sobre a mesma bind pose.

## A base MetaHuman

O corpo humano realista não começa do zero nem de uma geração 3D. O que esta seção diz da base MetaHuman vale também para outra base rigada, como o corpo comum dos jogadores. A base traz três coisas prontas:

- **Rig:** o esqueleto completo, no padrão que a Unreal espera.
- **Topologia:** a organização dos polígonos, pensada para deformar bem nas juntas.
- **Pesos:** a influência de cada osso sobre cada vértice, já pintada.

O ganho prático é o retarget, a transferência de animações de um esqueleto para outro. Como o esqueleto é o padrão da Unreal, as animações compatíveis chegam sem reconstrução.

As proporções da base podem ser ajustadas ao biotipo do conceito, como altura e comprimento dos membros, desde que a topologia não mude. Mudar a topologia quebra os pesos prontos.

### 1. Confira a licença

**Regra:** confira a licença da base contra cada loja de destino antes de usar, e registre a escolha na ficha do asset. **Por quê:** as lojas exigem direito de redistribuição sobre cada parte do pacote, e as licenças variam por loja e por plano. Descobrir a restrição no fim custa o corpo inteiro.

Para vender o asset, o rig e as animações precisam ser próprios ou ter licença que permita revenda, como a CC-BY. A conferência vale também para qualquer outra base que entre no projeto, comprada ou gratuita. O MakeHuman/MPFB é CC0, livre para uso comercial.

### 2. Exporte na bind pose

A base sai em FBX. As convenções abaixo foram conferidas por exportação e reimportação; os detalhes estão no Capítulo 13.

- O objeto da armadura se chama `Armature`, porque a Unreal o remove na importação. O primeiro osso é `root`, na origem. Chamar o objeto de `root` duplicaria a raiz.
- Escala 1. Raiz com escala 100 na reimportação é erro.
- Eixo Y ao longo do osso. Joelho e cotovelo dobram em torno do X local.
- Olhos e dentes saem como malhas separadas, com material próprio.

### 3. Emita o recibo de bind e unidades

O recibo é um arquivo que prova a pose e as unidades. Ele registra a raiz na origem, sem translação, rotação ou escala; a unidade em centímetros, a escala de trabalho da Unreal; e as coordenadas dos ossos na bind pose exportada. Ele existe porque a bind pose não é confiável só pelo olho. Sem recibo aprovado, a etapa não avança.

Inclua no recibo a medida das juntas centrais contra a malha. Num FBX MetaHuman, a junta `hand_l` estava em `(0,3473; -0,0340; 0,9074)` m, enquanto a fronteira real entre os pesos de antebraço e mão estava em `(0,4489; -0,1191; 1,0335)` m. Nome de osso igual não prova correspondência com a superfície.

### 4. Renderize a pose para as referências

Os renders da base vêm antes das vistas em A-pose, porque são a autoridade de pose delas (Capítulo 3). Use a base registrada da criatura ou, se ela ainda não existe, a base MetaHuman compartilhada que a criatura vai usar.

| Render | Vistas |
|---|---|
| Base em argila cinza, câmera ortográfica | Frente, costas, perfil esquerdo, perfil direito, três quartos de frente |
| Cópia com os ossos desenhados | Frente e perfil esquerdo |

A ferramenta da etapa grava hoje só frente, costas e um perfil. O outro perfil, o três quartos e as cópias com os ossos são feitos no começo da etapa de referências.

## Quando o corpo foge das proporções da base

Se o corpo final se afasta muito das proporções da base, existe a rota Mesh to MetaHuman, da Unreal. Você importa a malha-alvo, que é o high reduzido em escala real, em centímetros. A ferramenta cria um MetaHuman conformado a ela, confirma a A-pose resultante e exporta cabeça, corpo e corpo inteiro de volta para o Blender. Um retrato frontal do rosto é opcional e guia a conformação da face.

Esta rota não está provada: rodou uma vez, na Unreal 5.8. Ela não substitui a base padrão.

## Armadilhas

- **High na pose do conceito.** Num humanoide vestido, high, malha de pintura e roupas nasceram na pose do conceito, enquanto o rig estava na A-pose. No fim, nenhum rig era possível. Fixe a pose antes de gerar qualquer coisa e nunca torça a malha para alcançar outra.
- **Transferência de pesos entre poses diferentes.** Um script posou a armadura de origem antes de transferir pesos para um high ainda não posado, e a correspondência por proximidade ficou errada sem aviso. Transfira com origem e destino na mesma pose e deforme depois.
- **Vistas geradas antes dos renders da base.** As referências nascem com outro braço, e toda manga herda o erro. Renderize a base primeiro.

Checklist desta etapa: [Apêndice B, item B.4](B-checklists.md).

Onde está o código: [`Docs/Player-Character-Guide.md`](../../Docs/Player-Character-Guide.md) · [`Pipeline/archive/blender/engine/ue_metahuman_base.py`](../../Pipeline/archive/blender/engine/ue_metahuman_base.py) · [`Pipeline/engine/ue_metahuman_conform.py`](../../Pipeline/engine/ue_metahuman_conform.py)
