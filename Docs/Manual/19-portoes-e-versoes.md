# Capítulo 19 — Portões, versões e manifestos

Um portão é o ponto em que se decide se uma etapa pode entregar o resultado à seguinte. A decisão fica escrita: qual versão foi examinada, com quais critérios e com qual evidência. Versões e manifestos existem para que uma aprovação antiga nunca acompanhe um arquivo que mudou.

## Duas revisões, o resto em números

São duas revisões, com um revisor e uma rodada cada: a do high, que é o portão **G1**, e a do modelo pintado. As outras etapas, o portão **G2** da engine incluído, passam por checagens automáticas e pelo olhar de quem produziu. Os limites abaixo são os das receitas de fábrica; a coluna da direita aponta o capítulo que explica a técnica.

| Etapa | O que precisa passar | Quem olha | Capítulo |
|---|---|---|---|
| Referências | As quatro vistas são do mesmo corpo na mesma pose; mãos abertas; nada de cabelo solto nem item de mão | O dono aprova | 3 |
| **High (G1)** | Silhueta, proporção e pose iguais às referências na vista inteira; contagem de dedos, chifres, caudas e tiras; nada fundido, faltando ou derretido; os dois olhos olhados de perto | **Revisor** | 5 |
| ID por região | Todo material presente, borda na dobra, feição fina por lista explícita (portões R1 e R2) | Quem produz | 6 |
| Low e níveis de detalhe | Orçamento de triângulos da classe; 95% dos pontos medidos a no máximo 5 mm, do low ao high e do high ao low; nenhuma fatia com menos partes que o high | Quem produz | 8 |
| UV | Zero sobreposição, inversão, área nula e triângulo fora da folha; 40 px entre ilhas e 20 px até a borda em 4096; um conjunto de texturas; nenhuma ilha com dois materiais; densidade mínima da receita | Quem produz | 9 |
| Bake | Cobertura de 95% ou mais e no máximo 0,5% de raios perdidos; nenhum material ausente no ID | Quem produz | 10 |
| **Pintura** | Máscaras no ID atual, acabamento preservado, canais limpos, BaseColor sem luz (portões R3 a R6) | **Revisor** | 11 |
| Rig | Nenhum vértice sem peso, no máximo 8 influências por vértice, poses de amplitude aprovadas | Quem produz | 13 |
| **Engine (G2)** | Aparência no enquadramento do jogo e deformação em movimento; altura com até 5% de erro; nenhuma face, arquivo ou material faltando; níveis de detalhe e animações aprovados | Quem produz; o dono na primeira criatura e na amostra | 15 |
| Pasta final | Todos os arquivos da lista, com o mesmo hash dos verificados na engine | Automático | 15 |

Uma receita pode apertar um limite: a de hexápode pede 1,5 mm no lugar de 5 mm e 20 px/cm de densidade onde a de quadrúpede pede 8.

A rota P acrescenta dois portões antes do low: o encaixe rígido, em que a peça colocada precisa ser a fonte movida só por posição, rotação e escala uniforme, e a montagem completa do high, com auditoria de sobreposição par a par (Capítulo 7).

## O que bloqueia e o que vira nota

**Regra:** só bloqueia o defeito visível na vista inteira, no enquadramento do jogo, ou o que quebra uma etapa seguinte. **Por quê:** dias inteiros já foram gastos em pontinhos que ninguém veria no jogo (lição 68). O detalhe que só aparece em close fica registrado, e a etapa avança.

Isso não baixa a régua. A premissa é resultado AAA: a pequena falha que aparece no enquadramento do jogo é corrigida antes de a peça ser dada como pronta.

Evidência que falta é pendência, nunca aprovação; ela se resolve em volta dos arquivos que existem, sem refazer a peça. Se a dúvida é se um defeito bloqueia, quem produz decide, com a imagem na mão. Um portão que falha duas vezes muda a técnica (Capítulo 16).

**Regra:** a etapa seguinte só começa com a anterior válida para a versão atual. **Por quê:** cor, ruído e enquadramento parcial escondem um defeito de construção sem corrigi-lo. Um cinto, duas ombreiras e uma túnica já foram pintados sobre malha deformada, e as ombreiras tiveram de ser refeitas do zero.

## Três decisões que não se herdam

| Decisão | Pergunta que responde | O que não prova |
|---|---|---|
| Checagem técnica | Os dados cumprem os limites? | Que ficou bonito |
| Revisão visual | Esta versão corresponde à referência? | Que o dono aceitou |
| Aceite do dono | O resultado foi aceito, no escopo registrado? | Que cumpre um critério criado depois |

Um exemplo: uma túnica foi aceita pelo dono como padrão visual de pintura, e ela media cerca de 10,24 px/cm, abaixo do piso de densidade que passou a valer depois. As duas decisões ficaram no registro, e nenhuma apagou a outra.

![Checagem técnica, revisão visual e aceite do dono são decisões separadas; nenhuma herda a outra.](images/diag-tres-decisoes.svg)

## Antes de medir

- **Olhe a referência antes de chamar algo de defeito.** Um par de ombreiras pode ser assimétrico por desenho. Quem não recorta a mesma região da referência reprova uma intenção.
- **Fixe a tolerância antes do teste.** Se o limite precisar mudar, isso é outra decisão, com justificativa, e a falha antiga continua registrada.
- **Declare onde a medida vale.** Uma máscara de região sem limite já fez a mão engolir os pés do corpo, e a soma total continuava certa.
- **Confira a origem do que você congela.** Num cajado, 89 vértices de um encaixe viraram referência; 37 deles já estavam deslocados em até 2,232 mm por uma deformação anterior.

## O que as checagens automáticas não veem

| Checagem | O que mede | O que ela não garante |
|---|---|---|
| Preservação do high no low | Distâncias nas duas direções, aberturas e camadas | Que o high estava certo |
| Contagem por fatias | Partes por altura no high e no low | Que a forma de cada parte está boa |
| UV numérica | Sobreposição, densidade, distorção, margens | Que a divisão segue a construção da peça |
| Conferência antes da pintura | Low, UV, normais e mapas do bake | Que a geometria agrada aos olhos |
| Encaixe rígido | A diferença entre a peça e a fonte movida | Que não há atravessamento |
| Amplitude de movimento | Pesos e deformação em poses declaradas | Todo movimento futuro |

A distância precisa das duas direções: do high ao low e do low ao high. Uma só pode deixar passar uma camada inteira que sumiu.

Medida boa contra a fonte errada também engana. Um braçal melhorou o erro médio contra o próprio high, mas o high já tinha perdido a tira dentro das fivelas. A comparação que vale é com a referência.

As ferramentas de checagem devolvem um código: 0 para aprovado, 1 para falha e 2 para erro de entrada. O UzToolbox usa outra convenção (Capítulo 20). O Blender pode terminar com 0 mesmo depois de um erro tratado, então leia sempre o arquivo de resultado. Resultado ausente não é aprovação.

## Corrigir é criar uma versão nova

A versão aprovada que serve de comparação se chama baseline.

**Regra:** aprovação não esconde um defeito medido, e um defeito não autoriza a refazer o que está pronto. **Por quê:** a falha descoberta depois se corrige na origem, mesmo que a peça já tenha servido de exemplo; mas mexer sem ordem no que o dono já aceitou troca um defeito pequeno por um risco grande.

1. Prove o defeito com medida ou com a imagem ao lado da referência. Se a peça já foi aceita, mostre ao dono e espere a ordem.
2. Abra uma versão nova na etapa que causou o defeito. A baseline fica intacta para comparar.
3. Refaça todos os portões que a mudança atinge. A aprovação anterior fica no histórico e não se transfere.

| Mudou | Refaça |
|---|---|
| Forma, triangulação ou UV | Low e UV, bake, pintura, rig e exportação |
| Rótulos do ID no high | Bake do ID, máscaras da pintura, exportação |
| Normais por canto de face | Bake, material, exportação |
| Material | Pintura e exportação |
| Pose ou colocação | Encaixe e cobertura |
| Configuração de saída | Exportação e a comparação da rodada |

O mesmo número de faces não prova a mesma triangulação. Compare a orientação das faces e os pares de coordenada `(u,v)` por canto; ordenar as colunas de U e de V em separado destrói a relação entre elas.

## O manifesto

O manifesto é o arquivo que liga uma versão aos arquivos, à origem e às decisões dela. Numa criatura conduzida pelo controlador, o registro de produção já faz esse papel a cada etapa (Capítulo 17), e a pasta final sai com um manifesto de entrega. O manifesto por peça serve ao que vive fora do controlador:

| Bloco | Conteúdo |
|---|---|
| `identity` | Peça, versão, autor, sessão e data |
| `lineage` | De onde a versão deriva e o que ela substitui |
| `files` | Caminhos, papéis, tamanho e hash SHA-256 |
| `meshes` | Objeto, unidade, transformação e hashes separados de geometria, UV e triangulação |
| `gates` | Decisões técnicas, visuais e do dono, com evidência e responsável |
| `reopenings` | Reaberturas e comparações feitas |
| `exports` | Fontes, saídas e diferenças da rodada |
| `invalidations` | Mudanças que derrubaram decisões |

SHA-256 é a assinatura numérica de um arquivo. A assinatura do `.blend` identifica os bytes dele, mas não diz se a geometria ou a UV mudou; por isso os hashes separados.

**Regra:** só entra como medido o número calculado naquela sessão. **Por quê:** copiar um valor antigo como se fosse conferência de hoje cria prova falsa. O que não foi calculado se escreve `not computed`; hash trazido de registro antigo fica `not-verified`; valor desconhecido fica `null`.

O índice da peça guarda três ponteiros independentes: a versão aprovada, a candidata em avaliação e a entrega vigente. Eles podem apontar para versões diferentes, e nenhum se escolhe pelo maior número no nome.

## Armadilhas

- **Confiar na métrica e não na referência.** Reavalie a mesma região contra a imagem de referência.
- **Misturar rodadas na entrega.** O projeto de pintura avança, e os mapas e modelos ficam velhos. Exporte tudo da mesma rodada e confira os hashes.
- **Congelar um defeito.** Antes de usar uma região como referência, descubra de onde ela veio.
- **Pintar por cima da falha.** Uma mancha escura na coroa de um chapéu era raio perdido no bake, não sombra. Pintar sobre ela apaga o sintoma e a prova.

Checklist desta etapa: [Apêndice B, item B.19](B-checklists.md).

Onde está o código: [`Pipeline/qa`](../../Pipeline/qa) · [`Pipeline/archive/blender/uv/validate_uv_mesh.py`](../../Pipeline/archive/blender/uv/validate_uv_mesh.py) · [`Pipeline/rig/body_rom_stage.py`](../../Pipeline/rig/body_rom_stage.py) · [`Pipeline/engine/final_delivery_stage.py`](../../Pipeline/engine/final_delivery_stage.py) · [`Pipeline/production/run.py`](../../Pipeline/production/run.py)
