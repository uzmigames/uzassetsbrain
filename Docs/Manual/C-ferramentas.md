# Apêndice C — Índice de ferramentas

As ferramentas da pipeline são scripts em Python, um por tarefa, em `Pipeline/<etapa>/`. Cada nome é um link para o arquivo. O UzPainter (seção C.7) e o UzToolbox (seção C.15) são programas à parte, cada um no próprio repositório, e o instalador os traz. As seções seguem a ordem dos capítulos. Cada script traz no topo a própria documentação de uso, em inglês.

Antes de escrever um script, procure no catálogo de ferramentas:

```
python Pipeline/catalog/catalog.py search TERMOS
```

O catálogo também diz o estado de cada uma: **candidata** (existe e foi usada, ainda não comprovada numa entrega aceita), **validada tecnicamente**, **histórica** (mantida como registro, não use) ou **descontinuada**.

Um script reutilizável não tem versão no nome e recebe a peça e os arquivos como argumentos. Um script de uso único fica em `_tmp/` e some em 24 horas. Scripts de Blender rodam em processo privado, sem janela.

## C.1 Conceito, geração e inspeção (Capítulos 3 a 5)

| Ferramenta | O que faz |
|---|---|
| [`generation/generators_3d.py`](../../Pipeline/generation/generators_3d.py) | Cliente dos geradores: imagens pelo GPT (`gpt-image`), saldo e geração paga. |
| [`generation/local3d/local3d.py`](../../Pipeline/generation/local3d/local3d.py) | Gera o high sem janela no Direct3D-V3, a partir de quatro vistas, ou no TRELLIS.2, a partir de uma; respeita a placa de vídeo e a memória. |
| [`generation/local3d/clean.py`](../../Pipeline/generation/local3d/clean.py) | Fecha a malha que saiu do gerador local e reduz o que é repetido. |
| [`creature/eyes.py`](../../Pipeline/creature/eyes.py) | Põe as duas esferas dos olhos nas órbitas do high, como objetos separados. |
| [`generation/reference_views_board.py`](../../Pipeline/generation/reference_views_board.py) | Monta a prancha de vistas do pacote de referências: recorte, mesma altura de figura, pés na mesma linha, fundo único, sem redesenho; grava a origem de cada vista. |
| [`generation/measure_figure.py`](../../Pipeline/generation/measure_figure.py) | Proporções de uma figura de corpo inteiro numa imagem de referência, antes da geração. |
| [`production/concept_rest.py`](../../Pipeline/production/concept_rest.py), `concept_regions.py`, `reference_gate.py` | Pose de descanso e regiões a partir do conceito; conferência do pacote antes da geração. |
| [`generation/part_high_stage.py`](../../Pipeline/generation/part_high_stage.py) | Registra os highs das peças dentro da tentativa aberta: importa o GLB já pronto do gerador local ou envia a peça ao Meshy uma vez, sem pagar geração repetida. |
| [`generation/part_high_import_blender.py`](../../Pipeline/generation/part_high_import_blender.py) | Importa o high de uma peça sem normalizar nem editar a malha e define as câmeras das vistas usadas nas referências por peça. |
| [`generation/meshy_session.py`](../../Pipeline/generation/meshy_session.py), `meshy_run.py` | A rota paga, a última saída: sessão com registro retomável, para nunca pagar duas vezes a mesma geração, e uma geração dentro da tentativa aberta. |
| [`generation/inspect_glb.py`](../../Pipeline/generation/inspect_glb.py) | Inspeção estrutural, somente leitura, de um GLB (cabeçalho, buffers, contagens). |

## C.2 ID por região no high (Capítulo 6)

| Ferramenta | O que faz |
|---|---|
| [`creature/regions.sh`](../../Pipeline/creature/regions.sh), `label_views.py`, `map_labels.py` | A rota das criaturas: exporta o high, desenha os rótulos nas vistas e leva os rótulos da construção às faces do high registrado. |
| [`creature/thickness_blender.py`](../../Pipeline/archive/blender/creature/thickness_blender.py), `meshlib.py` | Espessura e abertura de cada face, para separar peça fina; as contas de malha comuns às regiões. |
| [`generation/part_views_blender.py`](../../Pipeline/archive/blender/generation/part_views_blender.py) | Vistas em clay de um high por câmeras ortográficas conhecidas: a base sobre a qual as vistas de ID são pintadas. |
| [`generation/part_id_labels_blender.py`](../../Pipeline/archive/blender/generation/part_id_labels_blender.py) | Rotula o high por material: regiões pelas dobras, voto das vistas de ID, listas de faces explícitas. |
| [`archive/blender/painting/high_part_labels.py`](../../Pipeline/archive/blender/painting/high_part_labels.py), `high_depth_labels.py`, `high_thickness_map.py` | Rótulos de peças e materiais no high (por parte, por profundidade, por espessura) e bake do rótulo na UV do low. |

## C.3 Montagem e encaixe (Capítulo 7)

| Ferramenta | O que faz |
|---|---|
| [`archive/blender/assembly/assembled_high_blender.py`](../../Pipeline/assembly/assembled_high.py) | Monta, a partir de um manifesto, a prévia dos highs em escala de metros, sem encaixe nem edição de geometria, e renderiza as vistas da revisão da montagem. |
| [`archive/blender/assembly/piece_world_ops.py`](../../Pipeline/archive/blender/assembly/piece_world_ops.py) | Operações de construção de uma peça rígida em coordenadas de mundo: colocar, espelhar a metade boa, medir. |
| [`assembly/place_by_reference_views.py`](../../Pipeline/assembly/place_by_reference_views.py) | Coloca uma peça rígida pelas vistas calibradas da referência: máscara de material na foto, busca de orientação, comparação da silhueta. |
| [`assembly/fit_rigid_clearance.py`](../../Pipeline/assembly/fit_rigid_clearance.py), `rigid_equipment_fit_blender.py`, `pivot_strap_clearance.py` | Assentam uma peça rígida (ombreira, braçal, casca de armadura) no corpo com folga mínima, por transformação rígida. |
| [`assembly/fit_part_icp.py`](../../Pipeline/assembly/fit_part_icp.py), `swap_fused_part.py` | Encaixam uma parte substituta, como um crânio novo, e a trocam numa malha fundida. |
| [`archive/blender/assembly/equip_pivot.py`](../../Pipeline/archive/blender/assembly/equip_pivot.py) | Origem do equipamento: itens de mão no centro da empunhadura, itens de cabeça no centro da abertura; movimento rígido, versão nova. |
| [`archive/blender/assembly/pose_reference.py`](../../Pipeline/archive/blender/assembly/pose_reference.py) | Lê uma pose ou colocação feita à mão pelo dono como referência para o agente. |
| [`qa/gate_rigid_fit.py`](../../Pipeline/qa/gate_rigid_fit.py) | Portão de encaixe rígido: a peça colocada tem de ser a fonte sob uma única transformação; um par usa uma por lado, e uma cópia cortada se prova pelo mapa de índices da fonte. |
| [`archive/blender/qa/assembly_overlap_audit.py`](../../Pipeline/archive/blender/qa/assembly_overlap_audit.py) | Auditoria da montagem inteira com uma cor chapada por peça: conta os cruzamentos exatos por par vizinho e renderiza closes de cada foco; só lê a cena. |
| [`qa/covered_regions.py`](../../Pipeline/qa/covered_regions.py) | Lista explícita das regiões cobertas do high, usada pelos portões de preservação e de pré-pintura. |

## C.4 Low poly (Capítulo 8)

| Ferramenta | O que faz |
|---|---|
| [`creature/simplify.py`](../../Pipeline/creature/simplify.py) | Reduz o high para o low mantendo as bordas entre as partes. |
| [`creature/check_low.py`](../../Pipeline/creature/check_low.py), `slivers.py` | Seções por altura e distância, high contra low; acerto dos triângulos em agulha antes da UV. |
| [`creature/finalize_blender.py`](../../Pipeline/archive/blender/creature/finalize_blender.py), `low_from_packed_blender.py` | Gravam o low final com relatório; fazem um low de trabalho para o rig começar antes da pintura. |
| [`qa/construction_counts_blender.py`](../../Pipeline/qa/construction_counts_blender.py) | Conta dedos, chifres e tiras por fatias, no high e no low; é o que `run.py count` chama. |
| [`retopology/retopo_voxel_low.py`](../../Pipeline/archive/blender/retopology/retopo_voxel_low.py) | Low para highs orgânicos ou ruidosos: voxel remesh, suavização corretiva, decimação, ajuste à superfície. |
| [`archive/blender/retopology/retopo_extract_piece.py`](../../Pipeline/archive/blender/retopology/retopo_extract_piece.py) | Extrai uma peça encaixada da montagem para o arquivo de trabalho da peça. |
| [`retopology/part_low_uv_blender.py`](../../Pipeline/archive/blender/retopology/part_low_uv_blender.py), `part_low_uv_stage.py` | Low e UV de uma peça a partir do high: decimação, materiais pelas camadas de ID, cartas por material, teste exato de sobreposição, low triangulado. |
| [`archive/blender/retopology/belt_low_parametric.py`](../../Pipeline/archive/blender/retopology/belt_low_parametric.py) | Low paramétrico de cinto ou tira com furos, ponta sobreposta, passador e fivela, medido no high. |
| [`archive/blender/retopology/buckle_frame.py`](../../Pipeline/archive/blender/retopology/buckle_frame.py) | Moldura de fivela paramétrica (trilhos, barra central, pino), versões high e low. |
| [`retopology/strap_band_builder.py`](../../Pipeline/retopology/strap_band_builder.py), `strap_tongue.py` | Tiras de couro em V e língua de tira, por varredura de uma seção medida. |
| [`retopology/pauldron_parametric.py`](../../Pipeline/retopology/pauldron_parametric.py), `pauldron_shell.py` | Ombreira sobre o suporte (cúpula, lâminas) ou como casca única ajustada à silhueta da referência. |
| [`archive/blender/retopology/retopo_digit_tubes.py`](../../Pipeline/archive/blender/retopology/retopo_digit_tubes.py) | Reconstrói dedos do low como tubos em anéis que seguem o high. |
| [`archive/blender/retopology/retopo_quadriflow.py`](../../Pipeline/archive/blender/retopology/retopo_quadriflow.py), `retopo_radial_grid.py` | Bases alternativas, só para experimento: a primeira falhou em túnica fina, a segunda perde camadas sobrepostas. |
| [`archive/blender/retopology/retopo_review_render.py`](../../Pipeline/archive/blender/retopology/retopo_review_render.py) | Vistas de revisão do low: sólido com a malha visível, ao lado do high. |
| [`archive/blender/qa/gate_preservation.py`](../../Pipeline/archive/blender/qa/gate_preservation.py) | Portão de preservação do high no low, somente leitura, com tolerâncias congeladas. |
| [`archive/blender/render/render_fidelity_pairs.py`](../../Pipeline/archive/blender/render/render_fidelity_pairs.py), `render_fidelity_sets.py` | Low com o normal aplicado contra o high: pares de render e números. |

## C.5 UV (Capítulo 9)

| Ferramenta | O que faz |
|---|---|
| [`creature/uz_uv.py`](../../Pipeline/creature/uz_uv.py) | UV da rota C no UzPainter: leva o low e as peças ao programa, com regras por nome de peça (densidade, direções, cortes), e traz a folha de volta conferindo que a malha não mudou. |
| [`uv/uv_by_construction.py`](../../Pipeline/archive/blender/uv/uv_by_construction.py) | UV por construção: cada material do low recebe o método comprovado do seu tipo, e tudo é empacotado num texture set. |
| [`uv/uv_construction_panels.py`](../../Pipeline/uv/uv_construction_panels.py) | UV por painéis de construção para peças rígidas (livros, baús, placas). |
| [`uv/uv_garment_pattern.py`](../../Pipeline/uv/uv_garment_pattern.py) | UV de roupa por molde de costura: calça, túnica, manga, bota, chapéu, capa. |
| [`uv/uv_fold_repair_pack.py`](../../Pipeline/uv/uv_fold_repair_pack.py) | Repara dobras (a ilha que passa por cima de si mesma) e empacota com margem em pixels. |
| [`uv/normalize_uv_islands.py`](../../Pipeline/uv/normalize_uv_islands.py) | Normaliza todas as ilhas pela área 3D avaliada, inclusive triângulos isolados. |
| [`uv/validate_uv_mesh.py`](../../Pipeline/uv/validate_uv_mesh.py) | Auditoria independente da UV: distorção, densidade, sobreposição exata (com faces vizinhas), ilhas, margem. |
| [`uv/uv_crease_regions.py`](../../Pipeline/archive/blender/uv/uv_crease_regions.py), `uv_region_unwrap.py`, `uv_strict_regions_blender.py` | Regiões de construção pelas dobras e uma ilha por região. |
| [`archive/blender/uv/uv_organic_charts.py`](../../Pipeline/archive/blender/uv/uv_organic_charts.py), `uv_xatlas_charts.py`, `uv_xatlas_apply.py` | Cartas orgânicas (ossos, corpos) e a cadeia xatlas (exportar triângulos, parametrizar, aplicar). |
| [`archive/blender/uv/uv_tube_seams.py`](../../Pipeline/archive/blender/uv/uv_tube_seams.py), `uv_ring_garment_seams.py` | Costuras de construção para peças tubulares (braçais) e peças em anel (faixa, cinto de tecido). |
| [`uv/uv_bijective_relax.py`](../../Pipeline/uv/uv_bijective_relax.py) | Relaxa uma carta de UV sem deixar nenhum triângulo virar; usado para abrir uma ilha por componente. |
| [`uv/uv_weld_micro.py`](../../Pipeline/archive/blender/uv/uv_weld_micro.py), `uv_pack_new_islands.py`, `uv_free_space_pack.py`, `uv_tight_islands.py` | Funde micro-ilhas, empacota ilhas novas na densidade da folha, usa o espaço livre sem mover as existentes e lista ilhas próximas demais. |
| [`archive/blender/uv/uv_split_texture_sets.py`](../../Pipeline/archive/blender/uv/uv_split_texture_sets.py), `uv_join_texture_sets.py` | Divide um low em objetos por texture set (ilhas inteiras) e junta de volta. |
| [`archive/blender/uv/retopo_uv_unwrap.py`](../../Pipeline/archive/blender/uv/retopo_uv_unwrap.py) | Desdobra o low pelas costuras marcadas, com medidas de validação e vistas com checker. |
| [`retopology/region_low_uv_stage.py`](../../Pipeline/archive/blender/retopology/region_low_uv_stage.py) | Etapa de low e UV da rota C sem o UzPainter: low por voxel, material de cada face pelo ID do high e UV por construção, num texture set. |
| [`qa/gate_prepaint.py`](../../Pipeline/qa/gate_prepaint.py), `texture_sets.py` | Portão de pré-pintura: audita low, UV e mapas bakeados, e libera ou bloqueia a pintura; divisão em texture sets sem alterar a UV. |

## C.6 Bake (Capítulo 10)

| Ferramenta | O que faz |
|---|---|
| [`creature/bake_stage.py`](../../Pipeline/creature/bake_stage.py) | Etapa de bake da rota C no UzPainter, a partir de um arquivo da criatura: os sete mapas, a comparação do low com o high e o piso de acertos. |
| [`creature/uz_bake.py`](../../Pipeline/creature/uz_bake.py), `uz_compose.py` | As duas partes dela: um passe de bake para cada distância de raio e a junção deles, texel por texel. |
| [`archive/blender/creature/high_fbx_blender.py`](../../Pipeline/creature/high_fbx.py), `bake_views_blender.py` | O high aceito em FBX, um material por região; low e high no mesmo clay, lado a lado. |
| [`painting/toolbox_bake_stage.py`](../../Pipeline/archive/blender/painting/toolbox_bake_stage.py) | O mesmo bake pelo UzToolbox. |
| [`archive/blender/painting/bake_normal_pair.py`](../../Pipeline/archive/blender/painting/bake_normal_pair.py), `bake_ao_pair.py` | Bake do normal e do AO só de geometria, no Blender em segundo plano, com relatório e reparo rastreável. |
| [`archive/blender/painting/part_bake_sets_blender.py`](../../Pipeline/archive/blender/painting/part_bake_sets_blender.py) | Normal e AO do high em cada conjunto de textura do low, no Blender, com gaiola e raio declarados. |

## C.7 Pintura e máscaras (Capítulo 11)

| Ferramenta | O que faz |
|---|---|
| [`UzPainter`](https://github.com/uzmigames/uzpainter) | O programa de pintura, por linha de comando: `Tools/uzpainter/zig-out/bin/UzPainter.exe --help`. |
| [`creature/uz_paint.py`](../../Pipeline/creature/uz_paint.py) | Pinta uma criatura no UzPainter a partir de dois arquivos de dados, passo a passo, e para no primeiro que falhar. Também põe no UzCatalog a pintura em andamento. |
| [`creature/paint_look.py`](../../Pipeline/creature/paint_look.py), `paint_record.py` | Pranchas da pintura no Blender a partir dos mapas exportados; registro do que foi pintado, com os mapas medidos. |
| [`creature/masklib.py`](../../Pipeline/creature/masklib.py) | Contas em 3D para máscaras de feição: ruído, transição, rachadura e árvore de veias. |
| [`painting/painter_mcp_client.py`](../../Pipeline/painting/painter_mcp_client.py), `paint_spec.py` | A guarda da rota, que só deixa pintar uma criatura dentro da tentativa aberta no controlador, e o contrato da pintura. |
| [`archive/blender/render/painted_board_blender.py`](../../Pipeline/archive/blender/render/painted_board_blender.py) | Prancha de revisão de uma criatura pintada a partir dos mapas exportados: iluminado, BaseColor sem luz e closes; cabelo com opacidade. |
| [`painting/garment_blender_io.py`](../../Pipeline/painting/garment_blender_io.py), `garment_material_masks.py` | Malha avaliada com UV e normais; máscaras de material em 3D para roupa, escritas na UV validada. |
| [`painting/book_material_masks.py`](../../Pipeline/painting/book_material_masks.py), `bone_material_masks.py`, `iron_material_masks.py`, `leather_metal_masks.py`, `leather_distress_masks.py`, `strap_band_masks.py`, `part_masks.py` | Máscaras por família de material (livro, osso, ferro martelado, couro com metal, couro gasto, tira em V, por ID de parte). |
| [`painting/normal_detail_masks.py`](../../Pipeline/painting/normal_detail_masks.py) | Máscaras de detalhe lidas do normal bakeado, mais a face interna de peças tubulares. |
| [`archive/blender/painting/bake_garment_edge_masks.py`](../../Pipeline/archive/blender/painting/bake_garment_edge_masks.py), `bake_garment_contact_mask.py` | Costuras e faixa de borda em escala física; sujeira de contato por distância às bainhas. |
| [`painting/regularize_garment_hem.py`](../../Pipeline/painting/regularize_garment_hem.py), `regularize_garment_trim.py` | Guia suavizada da bainha e reconstrução do acabamento por painel, sem mexer na malha ou na UV. |
| [`painting/dye_mask_pack.py`](../../Pipeline/painting/dye_mask_pack.py) | Máscara de tingimento para variantes de cor sobre a mesma UV. |

## C.8 Cabelo, pelo e penas (Capítulo 12)

| Ferramenta | O que faz |
|---|---|
| [`archive/blender/hair/groom_strands_blender.py`](../../Pipeline/archive/blender/hair/groom_strands_blender.py) | Groom: fios sobre a superfície, a partir de um arquivo de configuração, exportados em Alembic. |
| [`archive/blender/generation/hair_cards_blender.py`](../../Pipeline/archive/blender/generation/hair_cards_blender.py) | Cards de cabelo a partir das curvas, juntados ao low como material próprio; corte por contato com o osso e renders de revisão. |
| [`archive/blender/generation/hair_atlas_blender.py`](../../Pipeline/archive/blender/generation/hair_atlas_blender.py) | Atlas de fios renderizado de fios reais: cor, opacidade e gradiente raiz-ponta em colunas. |
| [`generation/quadruped_hair.py`](../../Pipeline/generation/quadruped_hair.py) | Curvas-guia do cabelo de um quadrúpede lidas do high (nuca, cernelha, base da cauda, patas): crina, topete, cauda e tufos, com semente fixa. |
| [`panel/hair_mesh.py`](../../Pipeline/panel/hair_mesh.py), `card_mesh.py` | Mostram o groom e os cards no UzCatalog, no modelo e nos clipes. |

## C.9 Rig e poses (Capítulo 13)

| Ferramenta | O que faz |
|---|---|
| [`rig/README.md`](../../Pipeline/rig/README.md) | Qual script serve a qual família de criatura, com os comandos. |
| [`rig/humanoid_rig_stage.py`](../../Pipeline/rig/humanoid_rig_stage.py), `auto_rig_humanoid_blender.py` | Rig do humanoide fechado: esqueleto da Unreal colocado por marcos, pesos por calor, contagem das pontas dos dedos, simetria e poses de amplitude. |
| [`rig/quadruped_rig_stage.py`](../../Pipeline/rig/quadruped_rig_stage.py) | Rig do quadrúpede de casco. |
| [`rig/chain_quadruped_rig_stage.py`](../../Pipeline/rig/chain_quadruped_rig_stage.py), `chain_quadruped_rig_blender.py`, `chain_quadruped_skeleton.py` | Rig do quadrúpede com cadeias: mede o esqueleto no low, calcula os pesos (até 8 por vértice) e roda as nove poses de amplitude. |
| [`rig/dome_quadruped_rig_stage.py`](../../Pipeline/rig/dome_quadruped_rig_stage.py), `tailed_biped_rig_stage.py`, `winged_biped_rig_stage.py`, `hexapod_rig_stage.py`, `serpent_rig_stage.py`, `hooked_serpent_rig_stage.py` | O mesmo para quadrúpede pesado, bípede com cauda, bípede com asas, criatura de seis pernas, serpente e serpente com ganchos. |
| [`rig/geodesic_labels.py`](../../Pipeline/rig/geodesic_labels.py), `lbs_weights.py`, `joint_transition_weights.py`, `rigid_plates.py` | Superfície dividida por osso, pesos, transição nas juntas e placas que se movem inteiras. |
| [`archive/blender/rig/build_controlrig.py`](../../Pipeline/archive/blender/rig/build_controlrig.py), `pose_to_controls.py` | Control rig Rigify sobre o esqueleto de exportação; carga de uma pose nos controles. |
| [`rig/grip_anat.py`](../../Pipeline/rig/grip_anat.py) | Pega anatômica: punho em volta do cabo, com palma e falanges apoiadas. |
| [`rig/rom_gate.py`](../../Pipeline/rig/rom_gate.py), `quadruped_rom_blender.py`, `rom_contacts.py`, `rom_skin_metrics.py` | Medição de uma malha sob poses de amplitude: arestas esticadas, faces viradas, cruzamentos novos. |
| [`archive/blender/rig/fit_pose_to_high.py`](../../Pipeline/archive/blender/rig/fit_pose_to_high.py), `export_pose_glb.py`, `render_pose_views.py` | Pose a partir de uma referência; exportação dela e vistas para a revisão. |
| [`archive/blender/rig/fbx_check.py`](../../Pipeline/archive/blender/rig/fbx_check.py) | Exporta e reimporta o FBX com os ajustes da Unreal para conferir ossos e pesos. |

## C.10 Animação (Capítulo 14)

| Ferramenta | O que faz |
|---|---|
| [`rig/chain_quadruped_anim_stage.py`](../../Pipeline/rig/chain_quadruped_anim_stage.py), `chain_quadruped_anim_blender.py` | Etapa de animação: lê o rig, gera os clipes, grava uma ação e um FBX por clipe, o manifesto dos clipes e as folhas de revisão. |
| [`rig/chain_quadruped_clips.py`](../../Pipeline/rig/chain_quadruped_clips.py) | Escreve e mede o conjunto de clipes sobre o esqueleto medido: pernas resolvidas, onda viajante nas cadeias, curvas, nado com linha d'água, marcadores e faixas. |
| [`rig/chain_quadruped_variants.py`](../../Pipeline/rig/chain_quadruped_variants.py), `chain_quadruped_passages.py` | As quebras do parado e os ataques; os clipes de partida, parada e troca de passada. |
| [`rig/tailed_biped_anim_stage.py`](../../Pipeline/rig/tailed_biped_anim_stage.py), `winged_biped_anim_stage.py`, `hexapod_anim_stage.py`, `serpent_clips.py`, `hooked_serpent_clips.py`, `dome_quadruped_clips.py` | Os clipes das outras famílias. |
| [`rig/limp_body.py`](../../Pipeline/rig/limp_body.py) | Corpo que cai: simula tronco e pernas como corpos rígidos medidos na malha, com músculos que enfraquecem, e devolve a queda para o clipe. |
| [`rig/limp_rope.py`](../../Pipeline/rig/limp_rope.py) | Cadeia solta: simula tentáculos como cordas sobre a pele do corpo, o chão e as outras cadeias (sono, morte e quedas). |
| [`rig/motion_continuity.py`](../../Pipeline/rig/motion_continuity.py), `fall_quality.py`, `limb_contacts.py`, `mesh_crossings.py` | Medem o que o olho sente: continuidade entre clipes, qualidade da queda, contato das patas e partes que se atravessam. |

## C.11 Engine e entrega (Capítulo 15)

| Ferramenta | O que faz |
|---|---|
| [`engine/engine_export_stage.py`](../../Pipeline/engine/engine_export_stage.py) | Exportação da rota C: a criatura rigada e pintada como uma malha combinada, em FBX e GLB, com os níveis de detalhe e o conjunto da UzEngine. |
| [`engine/final_delivery_stage.py`](../../Pipeline/engine/final_delivery_stage.py) | Copia o conjunto para a pasta `Final/` da criatura, com um manifesto de origem. |
| [`engine/ue_creature_live.py`](../../Pipeline/engine/ue_creature_live.py) | O pacote de jogo em um comando, na Unreal sem janela: traz a entrega para as pastas da criatura, monta o Physics Asset, o Control Rig e o Animation Blueprint e testa tudo com o jogo rodando. |
| [`engine/ue_creature_import.py`](../../Pipeline/engine/ue_creature_import.py), `ue_creature_control_rig.py`, `ue_audio.py` | As partes dele: importação com materiais e texturas, o Control Rig e os sons nas animações. |
| [`engine/ue_gait_live.py`](../../Pipeline/engine/ue_gait_live.py) | Na Unreal sem janela: anda, corre e para com a criatura e mede o tranco de cada troca de passada contra o maior dentro dos clipes. |
| [`engine/engine_check.py`](../../Pipeline/engine/engine_check.py) | Checagem na Unreal, sem janela: importa a entrega, confere e renderiza as poses para o G2. |
| [`engine/ragdoll_bodies.py`](../../Pipeline/engine/ragdoll_bodies.py), `ue_ragdoll.py` | Corpos físicos medidos no rig, por dentro da pele; o Physics Asset refeito a partir deles, com juntas limitadas e colisão só com o mundo. |
| [`engine/ue_animbp.py`](../../Pipeline/engine/ue_animbp.py), `ue_animbp_live.py` | Geram o Animation Blueprint, os blend spaces e as montages a partir dos clipes que existem; rodam uma simulação e conferem o que toca. |
| [`engine/ue_preview_run.py`](../../Pipeline/engine/ue_preview_run.py), `ue_preview.py` | Cena `Preview` por criatura no projeto único. |
| [`engine/ue_variants.py`](../../Pipeline/engine/ue_variants.py) | Variantes de cor de uma criatura como instâncias de material. |
| [`engine/export_skm_blender.py`](../../Pipeline/engine/export_skm_blender.py), `export_split_regions_blender.py` | Exportação da malha esquelética em centímetros, com a raiz neutra; divisão em partes de entrega só quando o dono pede. |
| [`engine/ue_metahuman_conform.py`](../../Pipeline/engine/ue_metahuman_conform.py) | Conforma um MetaHuman a uma malha-alvo e exporta (candidata; rodada uma vez). |
| [`audio/elevenlabs.py`](../../Pipeline/audio/elevenlabs.py), `level.py` | Sons a partir do plano da criatura; corte do silêncio, volume comum e cópia para `Final/Audios/`. |

## C.12 Condução da produção (Capítulos 16, 17, 19 e 21)

| Ferramenta | O que faz |
|---|---|
| [`Docs/Production-Spec.md`](../Production-Spec.md) | A especificação: as duas rotas, os passos da rota C, os portões e os papéis. |
| [`production/run.py`](../../Pipeline/production/run.py) | O controlador de produção: `init`, `status`, `next`, `submit`, `review`, `accept`, `decide`, `verify`, `can`. A única forma de um modelo novo avançar. |
| [`production/lean_review.py`](../../Pipeline/production/lean_review.py) | As duas revisões, de uma rodada cada, com os dois únicos motivos de reprovação. |
| [`production/guard_hook.py`](../../Pipeline/production/guard_hook.py) | No Claude Code, recusa escritas fora da tentativa aberta e alterações em arquivo registrado. |
| [`production/occurrences.py`](../../Pipeline/production/occurrences.py) | O registro de ocorrências de cada criatura: abrir, marcar em andamento, resolver e listar a versão atual de uma peça. |
| [`production/temp_cleanup.py`](../../Pipeline/production/temp_cleanup.py) | Limpa o rascunho ao fim de cada bloco. Os candidatos de ocorrências abertas ficam. |
| [`production/project_preview.py`](../../Pipeline/production/project_preview.py) | Atualiza a imagem de prévia da criatura. |
| [`generation/model_panel.py`](../../Pipeline/generation/model_panel.py) | O segundo olhar: o mesmo pedido e as mesmas imagens para um ou mais modelos, em paralelo. |
| [`mcp/codex_run.py`](../../Pipeline/mcp/codex_run.py) | Abre uma sessão do Codex com pasta de escrita, pedido, prazo e registro; dentro da produção, uma sessão por tentativa. Também faz imagens. |
| [`catalog/catalog.py`](../../Pipeline/catalog/catalog.py) | Constrói e pesquisa o catálogo de ferramentas. |

## C.13 Render e revisão (Capítulo 18)

| Ferramenta | O que faz |
|---|---|
| [`render/blender_render_standard.py`](../../Pipeline/render/blender_render_standard.py) | Aplica o padrão de comparação (e o `ref_match`) numa cena de trabalho do Blender. |
| [`archive/blender/render/make_studio_hdri.py`](../../Pipeline/archive/blender/render/make_studio_hdri.py) | Gera o HDRI de estúdio (EXR equirretangular, linear). |
| [`render/render_ref_view_crops.py`](../../Pipeline/render/render_ref_view_crops.py) | Renderiza a cena pelas câmeras ortográficas calibradas das vistas da referência, recortando a peça. |
| [`render/board_ref_vs_render.py`](../../Pipeline/render/board_ref_vs_render.py), `render_reference_board.py` | Monta a prancha: referência em cima, render da mesma vista embaixo, com medida de tom e saturação; pares de detalhe sem alterar cor nem perspectiva. |
| [`render/render_pbr_asset.py`](../../Pipeline/archive/blender/render/render_pbr_asset.py) | Recarrega os mapas exportados da pintura numa cena de revisão e renderiza no Cycles. |
| [`render/gpu_turn.py`](../../Pipeline/render/gpu_turn.py) | A vez na placa de vídeo: um render por vez no computador inteiro. |
| [`panel/portal.py`](../../Pipeline/panel/portal.py), `now.py` | A lista de modelos e as prévias 3D do UzCatalog; o aviso do que está sendo feito agora. |
| [`panel/sketch_scene.py`](../../Pipeline/panel/sketch_scene.py) | Leva o esboço da criatura (`Pre-high`) ao UzCatalog. |
| [`screenshots/compose.py`](../../Pipeline/screenshots/compose.py) | Monta o cenário de fotos de uma criatura a partir do arquivo dela, sem Blender, e tira as fotos rápidas. |
| [`screenshots/photograph.py`](../../Pipeline/screenshots/photograph.py), `stage.py` | A foto final em 4K, no Blender, do cenário que já está pronto; o estúdio comum a todas: chão, paredes, chamas, névoa, lâmpadas e câmera. |

## C.14 Cenários e props (Capítulos 24 e 25)

Os scripts de props servem a qualquer cenário: a variável de ambiente `PROPS_HOME` aponta a pasta dele (`Environments/<Nome>`).

| Ferramenta | O que faz |
|---|---|
| [`generation/local3d/make_props.py`](../../Pipeline/generation/local3d/make_props.py) | Da foto ao low com UV e materiais, num comando: chama o TRELLIS.2, limpa a malha e monta o prop. |
| [`generation/local3d/install.sh`](../../Pipeline/generation/local3d/install.sh), [`README.md`](../../Pipeline/generation/local3d/README.md) | Instala o TRELLIS.2 e o Direct3D-V3; uso, limites e licenças. |
| [`generation/local3d/card_guard.py`](../../Pipeline/generation/local3d/card_guard.py) | O vigia da placa de vídeo e da memória. |
| [`generation/local3d/shell.py`](../../Pipeline/generation/local3d/shell.py), `prop_high.py`, `loose.py`, `soft.py` | Preenchem o que é oco, põem a peça em metros, tiram pedaços soltos e apagam as linhas de contorno do gerador. |
| [`environment/props/pictures.py`](../../Pipeline/environment/props/pictures.py) | As fotos dos objetos, uma por peça, pelo GPT. |
| [`environment/props/make_all.py`](../../Pipeline/environment/props/make_all.py), `finish_all.py` | As duas filas: da foto ao low; tons, bake, pintura e entrega ao lado dela. |
| [`environment/props/props.py`](../../Pipeline/environment/props/props.py), `props_id.py`, `prop_id.py`, `areas.py` | Põem a peça em metros e descobrem o material de cada região, pela vista de ID e por medida. |
| [`environment/props/prop_mid.py`](../../Pipeline/environment/props/prop_mid.py), `prop_low.py`, `prop_charts.py`, `prop_uv.py` | Malha limpa, low, partes físicas e UV. |
| [`environment/props/prop_bake.py`](../../Pipeline/environment/props/prop_bake.py) | Bake dos props no UzPainter. |
| [`environment/props/tones.py`](../../Pipeline/environment/props/tones.py), `match_tones.py`, `try_paint.py` | Os tons de cada material medidos na foto; o teste das cores no modelo completo, antes do bake. |
| [`environment/props/prop_paint.py`](../../Pipeline/environment/props/prop_paint.py), `prop_refine.py`, `paint.py`, `paint_country.py`, `paint_flesh.py` | A pintura final no UzPainter, a versão refinada para peças vistas de perto e as receitas de cada material. |
| [`environment/props/prop_final.py`](../../Pipeline/environment/props/prop_final.py), `publish.py` | Níveis de detalhe, pasta `Final/` e imagem de prévia. |
| [`environment/props/prop_look.py`](../../Pipeline/environment/props/prop_look.py), `grid_view.py`, `close_view.py`, `slices.py` | Imagens de conferência de cada etapa, sem abrir janela. |
| [`environment/texel.py`](../../Pipeline/environment/texel.py) | Mede os pixels por centímetro de cada peça de um cenário, da pior para a melhor. |
| [`environment/settle.py`](../../Pipeline/environment/settle.py) | Assenta cada peça colocada no que a carrega e lista o que ficou solto. |
| [`environment/level/measure.py`](../../Pipeline/environment/level/measure.py) | Brilho de uma imagem, do centro à borda: a mesma medida na referência e na foto do level. |
| [`panel/level_scene.py`](../../Pipeline/panel/level_scene.py), `props_scene.py`, `map_steps.py` | O level inteiro e as peças dele em cenas do UzCatalog; a etapa de cada peça. |

## C.15 UzToolbox (Capítulo 20)

| Ferramenta | O que faz |
|---|---|
| [`UzToolbox`](https://github.com/uzmigames/uztoolbox), `UzAsset3D.exe` | Um executável do Windows, sem janela, com 41 operações (inspeção, referências e montagem, geometria, UV, bake, cabelo, rig, exportação, entrega, leitura do registro de produção) pela linha de comando, por um serviço de jobs local e por MCP. |
| [`README.md`, "Capabilities"](https://github.com/uzmigames/uztoolbox#capabilities) | A lista das operações, com as entradas e as saídas de cada uma. |
| [`catalog/`](https://github.com/uzmigames/uztoolbox/tree/main/catalog) | O UzCatalog, o visualizador de resultados (Capítulo 18). |
| [`RELEASE.md`](https://github.com/uzmigames/uztoolbox/blob/main/RELEASE.md) | Qualificação do pacote: compilação reprodutível, somas de verificação e o que ainda falta. |

## C.16 Instalação e manutenção

| Ferramenta | O que faz |
|---|---|
| [`setup/install.ps1`](../../setup/install.ps1) | Instala tudo o que falta; com `-Update`, atualiza e recompila (veja o [Guia de instalação](Guia-de-Instalacao.md)). |
| [`setup/check.py`](../../setup/check.py), `mcp_probe.py` | Dizem o que há, o que falta e se as pontes MCP respondem. |
| [`setup/sync_skills.py`](../../setup/sync_skills.py) | Copia os procedimentos de `.claude/skills/` para o Codex. |
| [`maintenance/check_links.py`](../../Pipeline/maintenance/check_links.py), `check_anchors.py` | Contam links e âncoras quebrados na documentação. |
