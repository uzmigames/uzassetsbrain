# Apêndice A — Glossário

Termos em ordem alfabética, com uma definição curta e o capítulo que explica cada um.

**A-pose.** Pose de descanso com os braços abaixados em diagonal e os pés afastados. É nela que corpo e roupas são construídos (Capítulo 4).

**Alça.** Furo que atravessa a superfície, como o de uma rosquinha; a abertura entre dois tendões, por exemplo. O número de alças é o gênus da malha. Superfície com alça não abre numa ilha só sem um corte que a atravesse (Capítulo 9).

**Anisotropia.** Diferença de escala entre as direções de uma ilha de UV. Perto de 1, a textura não estica (Capítulo 9).

**AO (ambient occlusion, oclusão ambiente).** Mapa que escurece onde a luz do ambiente chega menos: cavidades, dobras, contatos. Zero numa superfície em uso é raio perdido, não sombra (Capítulo 10).

**Arquétipo.** Família de construção com receita própria: humanoide, quadrúpede, hexápode (Capítulo 17).

**Atlas de fios.** Textura dos cards de cabelo, feita de fios renderizados em colunas, com cor, opacidade e gradiente da raiz à ponta (Capítulo 12).

**Auditoria de sobreposição.** Revisão da montagem inteira numa cena só, com uma cor chapada por peça. Conta os triângulos cruzados entre vizinhas e mostra cada foco em close (Capítulo 7).

**Bake.** Transferência do detalhe do high para texturas do low: normal, AO, curvatura, posição, espessura e ID (Capítulo 10).

**BaseColor.** Canal de cor do material, sem iluminação. Na revisão, é olhado sem luz antes do material iluminado (Capítulo 11).

**Baseline.** Versão aprovada que serve de comparação e ponto de retorno. Nunca é editada; a correção nasce como versão nova (Capítulo 19).

**Bind pose.** Pose em que a malha foi ligada ao esqueleto. Aqui, coincide com a pose de descanso (Capítulo 4).

**Blend space.** Recurso da Unreal que mistura clipes por dois valores; aqui, taxa de giro e velocidade (Capítulo 15).

**Bloco (cenário).** Sala, escada ou vão de ponte pronto para encaixar em outros. Na Unreal, é um Blueprint com pedras, luzes e soquetes (Capítulo 24).

**Cage (gaiola).** Envelope que define até onde os raios do bake procuram o high a partir do low. Calibra-se pela escala e pela espessura da peça (Capítulo 10).

**Caminhante automático.** Script que percorre as linhas de caminhada de um level em passos curtos e mede a largura livre (Capítulo 24).

**Card de cabelo.** Tira de geometria que segue uma mecha e mostra os fios pela opacidade do atlas. Serve a criaturas repetidas em cena e a níveis de detalhe (Capítulo 12).

**Catálogo de ferramentas.** Índice dos scripts do repositório, gerado por `Pipeline/catalog/catalog.py`. Consulte-o antes de fazer algo de novo (Capítulo 20). Não confunda com o UzCatalog, o visualizador.

**Checker.** Textura quadriculada para revisar a UV. Quadrados iguais indicam densidade uniforme; as letras mostram rotação e espelhamento (Capítulo 9).

**Cenário de fotos.** Lugar em 3D montado para fotografar uma criatura pronta. Fica na aba `screenshots` do UzCatalog, ao vivo (Capítulo 18).

**Clay (argila).** Render com material cinza neutro, sem textura, para julgar forma, silhueta e proporção (Capítulo 18).

**Conjunto de clipes.** As animações que toda criatura entrega: parado, locomoção com curvas e ré, pulo, nado, sono, combate e morte (Capítulo 14).

**Contrato da criatura.** Registro das decisões tomadas antes da geração: altura, classe, orçamento, contagens, materiais e o que é peça separada (Capítulo 3).

**Contrato de features.** Lista de cada elemento de construção que a referência mostra, como friso, tira, rebite e fivela, com o material e as faces do high que o sustentam, ou o veredito de que ele não existe. É o portão R1 (Capítulo 6).

**Control rig.** Camada de controles sobre o esqueleto, usada para posar e animar. Ninguém gira direto um osso de exportação (Capítulo 13).

**Controlador de produção.** Programa que conduz a criatura pelas etapas: abre a tentativa, cobra prazo e saídas, roda as checagens, registra o resultado e só então libera a etapa seguinte (Capítulo 17).

**Corda (cadeia solta).** Tentáculo ou cauda sem músculo, simulado como linha de pontos com comprimento e dobra limitados, que deita sobre o corpo e o chão (Capítulo 14).

**Corte de cobertura.** Remoção, numa cópia, da geometria que uma camada externa esconde. É a forma certa de resolver sobreposição; deformar a peça é proibido (Capítulo 7).

**Costura da física.** Quadro de um clipe em que a animação escrita assume o corpo simulado. Nenhum osso pode saltar ali (Capítulo 14).

**Curva-guia.** Curva penteada sobre o high, ou lida de um busto gerado só para isso, que define por onde o cabelo cai. Cards e groom saem das mesmas curvas (Capítulo 12).

**Dardo.** Corte curto que vai da ponta de um gancho ou espinho até a borda da ilha, para a ponta abrir sem esmagar (Capítulo 9).

**Densidade de texels.** Quantos pixels de textura cobrem um centímetro de superfície (px/cm). O contrato de cada criatura fixa o piso (Capítulo 9).

**Direct3D-V3.** Modelo aberto que gera 3D a partir de até quatro lados do mesmo corpo, no próprio computador e sem crédito. É a origem dos highs de criaturas, personagens e equipamento (Capítulos 5 e 20).

**Emissivo.** Quarto mapa do conjunto de texturas, usado só no que brilha. É preto no resto, e a intensidade se ajusta na engine (Capítulo 11).

**Encaixe.** Colocação de uma peça sobre outra só com posição, rotação e escala uniforme, mais cortes de cobertura (Capítulo 7).

**Feição fina.** Elemento com menos de 8 px de largura na textura de 4K, como friso, rebite ou contorno do olho. Recebe rótulo por lista de faces (Capítulo 6).

**Física gravada.** Movimento simulado uma vez, fora do jogo, e guardado como quadros comuns do clipe. Assim são feitas as quedas de que a criatura se levanta (Capítulo 14).

**Folha de peças.** Imagem da rota P com as peças separadas por slot, numa escala só. Fixa agrupamento e proporção, nunca detalhe (Capítulo 3).

**Fração de apoio (duty).** Parte do ciclo de locomoção em que uma pata fica no chão (Capítulo 14).

**G1.** Portão visual do high: um revisor compara a vista inteira com as referências, e as contagens automáticas conferem dedos, chifres e tiras (Capítulo 19).

**G2.** Portão da engine: as checagens automáticas e o olhar de quem produz, no enquadramento do jogo, com a malha deformando nas poses de teste. O dono olha a primeira criatura e uma amostra (Capítulo 19).

**glTF / GLB.** Formato de troca de modelos 3D; o GLB é a versão num arquivo só. É o que os geradores entregam (Capítulo 5).

**Groom.** Cabelo feito de fios, exportado das curvas-guia e renderizado assim pela Unreal. É a escolha para close e cinemática (Capítulo 12).

**Hash.** Assinatura calculada do conteúdo de um arquivo. Se um byte muda, ela muda; é o que liga aprovação e arquivo (Capítulo 19).

**High poly (high).** Modelo denso, fonte de forma e detalhe. Sai da geração na qualidade máxima e nunca economiza triângulo (Capítulo 5).

**ID por região.** Mapa em que cada material tem uma cor chapada. Nasce no high, dividido em regiões pelas dobras; a construção decide o material de cada uma. Depois do bake, vira as máscaras da pintura (Capítulo 6).

**IK Rig e IK Retargeter.** Ferramentas da Unreal que passam animação de um esqueleto para outro. Com os nomes do Mannequin, as cadeias se mapeiam sozinhas (Capítulo 15).

**Ilha.** Região contínua da malha aberta no plano da UV (Capítulo 9).

**Instância.** Cópia leve de um modelo dentro da engine. Repete o mesmo desenho muitas vezes a baixo custo (Capítulo 24).

**Lição.** Falha já ocorrida, com sintoma, causa e o que fazer. As do livro estão no Capítulo 23; as completas ficam em cartões, em `Docs/Lessons/` (Capítulo 21).

**Linha d'água.** Altura da superfície da água acima do chão de descanso, declarada por cada clipe de nado (Capítulo 14).

**Lista de faces.** Seleção explícita de faces do high, com o rótulo antigo e o novo, uma por defeito. Prova que nada fora dela mudou (Capítulo 6).

**LOD (nível de detalhe).** Versão da malha para uma distância. O LOD0 é o mais detalhado (Capítulo 8).

**Low poly (low).** Malha leve que vai para o jogo. Com o normal map aplicado, precisa ler igual ao high (Capítulo 8).

**Luz de rebalta.** Lâmpada pequena no chão, à frente da criatura, que tira barriga e queixo do preto nas fotos de divulgação (Capítulo 18).

**Manifesto.** Registro de uma versão: arquivos com hash, malhas, portões com revisor e evidência, exportações (Capítulo 19).

**Mannequin (Manny).** Personagem padrão da Unreal 5. Os nomes e a hierarquia do esqueleto dele são o padrão dos humanoides (Capítulo 13).

**Marca.** Ponto dentro de um bloco que diz que criatura entra ali: grupo, elite, ninho ou chefe (Capítulo 24).

**Marcador.** Evento nomeado num quadro do clipe, que o jogo escuta: passo, contato do ataque, impacto, batida do corpo no chão (Capítulo 14).

**MCP (Model Context Protocol).** Protocolo pelo qual os agentes operam Blender, Unreal e as outras ferramentas, sem mouse nem teclado (Capítulo 20).

**Meshy.** Serviço pago que gera 3D a partir de imagens. Entra só quando o Direct3D-V3 e o TRELLIS.2 não bastam (Capítulo 5).

**MetaHuman.** Sistema de humanos digitais da Epic. Serve de referência de anatomia e de destino de exportação; não é a base dos personagens de jogador (Capítulo 4).

**Montage.** Clipe avulso tocado por cima da máquina de estados da Unreal: ataques, sustos e quedas (Capítulo 15).

**Montagem.** Posicionamento dos highs separados numa cena vazia, uma peça por vez, na A-pose da base (Capítulo 7).

**Multivista.** Vistas do mesmo sujeito com a câmera girando em volta dele: frente, costas, lados e, quando preciso, três quartos (Capítulo 3).

**Nanite.** Sistema da Unreal que mostra malhas muito densas ajustando o detalhe à distância. Godot e Unity não o têm (Capítulo 25).

**Normal map.** Textura que guarda a direção da superfície do high e dá relevo ao low sem geometria. Não recupera silhueta perdida (Capítulo 10).

**Ocorrência.** Correção ou problema aberto de uma peça, no registro da criatura. Consulte antes de mostrar ou construir sobre ela (Capítulo 17).

**Onda viajante.** Animação de cadeia em que a curva corre da base à ponta, com atraso por osso, e o tentáculo dobra em S (Capítulo 14).

**ORM.** Textura com três canais: oclusão no vermelho, rugosidade no verde e metal no azul (Capítulo 15).

**Pacote de referências.** As imagens que precisam existir antes do 3D. Na rota C, a referência canônica e as vistas em A-pose (Capítulo 3).

**Padding (margem).** Faixa livre em volta de cada ilha, para a cor não vazar entre elas. Meça no resultado, não no parâmetro (Capítulo 9).

**Painel de modelos.** Dois modelos de IA ou mais, consultados com a mesma pergunta e a mesma evidência. Só é chamado quando a mesma etapa falhou duas vezes (Capítulo 16).

**Par.** Mãos, botas, luvas, ombreiras: os dois lados são preparados e gerados juntos, nas posições da A-pose (Capítulo 3).

**Pasta final.** Pasta de entrega da criatura: high e low em FBX, texturas, conjunto da UzEngine, projeto de pintura e, em modelo de várias partes, a montagem (Capítulo 15).

**PBR (physically based rendering).** Material descrito por canais físicos: cor, relevo, rugosidade, metal, oclusão (Capítulo 11).

**Perfil de produção (`uzp-production-1`).** Regras com que o UzPainter pinta e exporta uma criatura, sempre do mesmo jeito (Capítulo 11).

**Physics Asset.** Cápsulas e juntas ligadas à malha na Unreal. É o que o ragdoll simula; aqui, é medido no rig, por dentro da pele (Capítulo 15).

**Pintura provisória.** Cor calculada por script nos vértices de um prop, para montar e iluminar o level antes da pintura no UzPainter (Capítulo 25).

**Plano (do UzPainter).** Arquivo de texto, em formato JSON, que diz ao programa o que fazer: as peças da UV, as distâncias do bake, as camadas da pintura. O mesmo plano dá o mesmo resultado (Capítulos 9 e 10).

**Portão.** Checagem escrita que fecha uma etapa. Sem aprovação, o trabalho volta à etapa que causou o problema (Capítulo 19).

**Portões R1 a R6.** Seis checagens que levam a borda de material do rótulo do high até o mapa exportado. R1 e R2 ficam no Capítulo 6; R3 a R6, no Capítulo 11.

**Pose de descanso (rest pose).** Pose neutra do rig. Tudo é construído nela, com cadeias retas e abertas; as outras poses vêm do rig (Capítulo 4).

**Prancha (board).** Imagem de revisão com a referência ao lado do render, na mesma vista e no mesmo enquadramento (Capítulo 18).

**Pre-high.** Esboço da criatura ou do cenário em formas simples, no tamanho real e com cores chapadas, visto no UzCatalog antes do high. Cada parte é trocada pelo estado mais novo dela até a versão final (Capítulo 18).

**Prévia pintada.** Pintura de teste para julgar um high, a pedido do dono. Nunca vai para a produção (Capítulo 11).

**Produzir, quem produz.** A sessão de agente que assumiu a criatura e responde por ela até a entrega (Capítulo 16).

**Prop.** Objeto de cenário que não é parede nem chão, como baú, braseiro ou estátua (Capítulo 25).

**Ragdoll.** Corpo que deixa de seguir a animação e cai pela física do jogo (Capítulo 15).

**Receita.** Arquivo que define a produção de um arquétipo: peças, ordem, método, saídas, checagens, revisão e orçamento. É do projeto, nunca de uma criatura (Capítulo 17).

**Recibo de exportação.** Arquivo que o UzPainter grava com os mapas. Diz de que versão do projeto eles saíram e quais camadas usam regra própria do programa (Capítulo 11).

**Referência canônica.** Imagem que define a identidade da criatura e serve de alvo final (Capítulo 3).

**ref_match.** Padrão de render das comparações: mesma luz, mesmo enquadramento e mesmo fundo para referência e modelo (Capítulo 18).

**Retopologia.** Construção do low a partir do high, por simplificação, voxel ou reconstrução das partes (Capítulo 8).

**Rigify.** Extensão do Blender que gera o control rig a partir de um esqueleto gabarito (Capítulo 13).

**ROM (amplitude de movimento).** Conjunto de poses extremas que testa pesos e cobertura (Capítulo 13).

**Rota C.** Rota da criatura fechada, o padrão para monstros e NPCs: uma geração do personagem inteiro e uma malha só até a engine (Capítulo 2).

**Rota P.** Rota do equipamento de jogador: a roupa é gerada uma vez, vazia, sobre um corpo-base comum e dividida por slot de jogo (Capítulo 2).

**Rotulador.** Ferramenta que divide o high em regiões pelas dobras e propõe um material para cada uma (Capítulo 6).

**Seam (costura de UV).** Aresta onde a superfície é cortada para abrir no plano. Segue a construção e fica escondida (Capítulo 9).

**Seleção de cor (Color Selection).** Máscara de pintura que isola uma cor do ID. Depois de um bake novo, precisa apontar para o ID atual (Capítulo 11).

**Skinning (pesos).** Ligação de cada vértice a um ou mais ossos, com a influência de cada um (Capítulo 13).

**Slot de jogo.** Lugar de uma peça no equipamento: elmo, roupa do corpo, calçado, item de mão. O equipamento se divide por slot, não por camada (Capítulo 3).

**Socket.** Ponto de encaixe nomeado num osso, onde um item rígido é preso no jogo (Capítulo 13).

**Soquete de bloco.** Ponto de porta de um bloco, com posição, altura, tipo e direção. Dois blocos se unem quando os soquetes se encontram (Capítulo 24).

**Swatch.** Amostra plana de cor de um material, tirada da referência, com tamanho físico declarado (Capítulo 11).

**Texel.** Pixel da textura aplicado sobre a superfície (Capítulo 9).

**Texture set.** Conjunto de mapas de uma peça. O padrão é um por peça; um segundo só para shader diferente, como olhos ou cabelo com transparência (Capítulo 9).

**TRELLIS.2.** Modelo aberto que gera 3D a partir de uma imagem, no próprio computador e sem crédito. É a origem dos props e a segunda opção para o high (Capítulos 5, 20 e 25).

**UDIM.** Numeração que junta várias páginas de textura num material. Não é usada aqui: cada peça tem uma folha só (Capítulo 9).

**UV.** Superfície do modelo aberta no plano da textura (Capítulo 9).

**UV por objeto.** Divisão em vigor: cada peça física é desdobrada como objeto próprio, e todas vão juntas para a folha única (Capítulo 9).

**UzCatalog.** Visualizador dos resultados. Lista as criaturas e os cenários e mostra o modelo 3D mais novo de cada um. Faz parte do UzToolbox (Capítulo 18).

**UzEngine.** Engine própria da Uzmi Games. Tem formatos próprios de malha, esqueleto, textura e material, que entram na pasta final quando ela é usada (Capítulo 15).

**UzPainter.** Programa de pintura PBR da Uzmi Games, de código aberto (Apache 2.0) e operado por linha de comando. Abre a UV do low, assa os mapas do high, monta a pilha de camadas e exporta os mapas (Capítulos 9 a 11).

**UzToolbox.** Programa da Uzmi Games, de código aberto (Apache 2.0) e sem janela, com as operações de medição e geração da pipeline. O executável se chama `UzAsset3D.exe`. Quem move a criatura entre etapas continua sendo o controlador (Capítulo 20).

**Vista de ID.** Imagem com a silhueta exata de uma vista e uma cor chapada por material. Ajuda a propor o material das regiões (Capítulo 6).

**Vista sem cabelo.** Vista na mesma pose, sem o cabelo que será feito em cards ou groom. É a que vai para o gerador (Capítulo 12).

**Voxel remesh.** Reconstrução da malha numa grade de células de tamanho fixo. Remove ruído menor que a célula, mas também funde vãos menores que ela (Capítulo 8).
