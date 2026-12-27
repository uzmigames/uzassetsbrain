# Capítulo 11 — Pintura PBR no UzPainter

A pintura cria os mapas PBR, as texturas que descrevem o material por canais: cor, relevo, brilho. Ela constrói o caráter da superfície, com profundidade e desgaste distribuído. Ela não conserta silhueta perdida, camada removida nem encaixe errado.

| Ficha da etapa | |
|---|---|
| Entra | O low (modelo leve) com UV e bake aprovados (Capítulos 9 e 10), o ID por região (Capítulo 6) e as referências (Capítulo 3) |
| Sai | O projeto editável do UzPainter, os mapas exportados com o recibo e as imagens de revisão, para a engine (Capítulo 15) |
| Rota C (criatura fechada) | Um texture set, um material por região do ID |
| Rota P (equipamento) | Igual, com um texture set por slot |
| Verificação | Portões R3 a R6, olhar de quem produz e um revisor no modelo pintado; o G2 confere na engine |
| Tempo | 45 a 90 min |

Os canais principais:

| Canal | Função |
|---|---|
| BaseColor | Cor base, sem luz embutida |
| Normal | Direção da superfície; soma o detalhe do high e o relevo pintado |
| Height | Relevo por valores de altura |
| Roughness | Rugosidade; controla o reflexo |
| Metallic | Resposta metálica |
| AO | Oclusão ambiente: a sombra dos cantos onde a luz não chega |

## O que precisa estar pronto

Antes de começar a pintura, olhe três coisas com os próprios olhos: o low com o normal ao lado do high, o ID iluminado ao lado da referência e a imagem da folha de UV. Não troque essa inspeção pelo resultado de um script.

**Regra:** não pinte sobre uma falha de construção. **Por quê:** textura não recupera camada ausente, abertura errada nem deformação. Se a geometria mudou depois da aprovação, volte à etapa que a aprovou e refaça o que depende dela.

Depois prepare o trabalho:

1. **Leia a referência ampliada 4×.** Liste cada característica do material com escala em milímetros, cor, lugar e distribuição: trama, manchas, bainhas, cavidades, corrosão.
2. **Escolha a receita de partida.** Receita é a pilha de camadas já aceita de uma peça parecida: tecido, feltro, couro, carne. Copie o método, não a cor nem a sujeira. Os materiais já aceitos ficam no acervo [`SmartMaterials/`](../../SmartMaterials/README.md): um registro por material, com as camadas, as máscaras e os tamanhos em centímetros. Uma pintura aprovada deixa ali os materiais novos que criou.
3. **Trabalhe um material de cada vez.** Termine e compare com a referência antes de abrir o próximo.

**Regra:** pinte sempre no UzPainter. **Por quê:** é lá que a pilha fica editável. Uma composição feita fora da pilha, por script ou no Blender, serve para checar máscara, nunca para iterar cor, apresentar ou exportar.

**Regra:** pequena falha visível se corrige antes de chamar a peça de pronta. **Por quê:** o padrão é o de um jogo AAA. Só o que aparece apenas em close, fora do enquadramento do jogo, é registrado e segue.

Checagem técnica aprovada não garante pintura boa. Um par de ombreiras passou em UV, bake e exportação e foi rejeitado por falta de cavidades (lição 40).

## O programa: UzPainter

O [UzPainter](https://github.com/uzmigames/uzpainter) é o programa de pintura da Uzmi Games: código aberto, com licença Apache 2.0. Pintar aqui não depende de nenhum programa pago.

Tudo roda por linha de comando, sem abrir janela. Um arquivo descreve as camadas; o programa monta a pilha, guarda o projeto editável e exporta os mapas. A exportação roda no processador, e a placa de vídeo fica livre.

### Instalação

O instalador do repositório baixa e compila o programa em `Tools/uzpainter` (veja o [Guia de Instalação](Guia-de-Instalacao.md)). Ele só roda em Windows 10 ou 11 de 64 bits. Para conferir, no PowerShell, na raiz do repositório:

```powershell
$uzp = "Tools/uzpainter/zig-out/bin/UzPainter.exe"
& $uzp selftest
& $uzp capabilities | Select-String "uzp-production-1" -Quiet
```

A última linha precisa responder `True`. Ela procura o perfil de produção, `uzp-production-1`: as regras com que o programa pinta uma criatura do começo ao fim. Se compilar à mão, use sempre `ReleaseFast`; sem isso, uma exportação de 4096 não terminou em 20 minutos. Mantenha a pasta `zig-out/bin` inteira, porque o executável depende dos arquivos ao lado dele.

### Os comandos de uma pintura

Cada pintura tem uma pasta de trabalho com dois arquivos: `lane.json` diz onde estão o bake, a legenda do ID e a malha, e `stack.json` descreve as camadas de cada material. Um script só, igual para todas as criaturas, roda os passos na ordem em que você os escreve:

```powershell
python Pipeline/creature/uz_paint.py <pasta da pintura> create maps poll id-export channels fallback region:Pele region:Osso save export
```

O programa abre sem janela, com prioridade baixa. Pinte vários materiais na mesma chamada: uma região leva de 10 a 30 segundos, e uma exportação, minutos. Os passos:

| Passo | O que faz |
|---|---|
| `create` | Cria o projeto a partir do low, em 4096, com normal OpenGL |
| `maps` | Importa os mapas do bake e salva o projeto |
| `id-map` | Troca o ID do projeto por um corrigido; as máscaras seguem as bordas novas |
| `poll` | Confere se o bake terminou e quais mapas estão ligados |
| `id-export` | Exporta o ID, para a conferência do portão R3 |
| `channels`, `fallback` | Cria o canal Emissive; põe uma base neutra embaixo de tudo, para as costuras |
| `region:NOME` | Monta um material: a máscara por seleção de cor e as camadas dele |
| `glow` | Monta a camada de brilho |
| `progress` | Mostra a pintura como está no visualizador, com o que falta em cinza |
| `save`, `export` | Salva o projeto; exporta BaseColor, Normal, ORM, AO e Emissive |

Para ajustar um material, mude a pilha e repita `region` com o nome dele: só aquele grupo é refeito. Depois, `save` e `export`.

O formato do projeto é o `.uzp`, um arquivo único com histórico.

Um script avulso roda direto no programa. Nesse caso, peça o perfil, porque ele não é o padrão:

```powershell
& $uzp run script.py --evaluator-profile uzp-production-1
& $uzp inspect projeto.uzp --verify
```

**Regra:** duas exportações só rodam lado a lado enquanto a memória livre comporta mais uma. **Por quê:** a exportação dos cinco mapas em 4096 levou 3,4 minutos num processador de 32 threads e chegou a 34 GB de memória. O script mede a memória e espera sozinho; os passos leves não esperam.

### O que ele não faz

- **Não abre arquivos do Substance Painter.** Projeto `.spp` e smart material ficam de fora. Uma pintura nova começa no passo `create`.
- **Recusa o que não conhece.** Não há traço à mão, âncora nem máscara de comparação. Das máscaras inteligentes, aceita `Dirt Cavities`, `Edges Uber`, `Occlusion Strong` e `Water Drips`; dos grunges, `grunge_dirt_large`, `grunge_dust_small`, `grunge_humidity`, `grunge_leaks`, `veins` e `veiny`. Para o resto, calcule a máscara e importe a imagem.
- **Não repete o Substance Painter ponto a ponto.** Esses grunges e máscaras são desenhos próprios. Uma pintura antiga refeita nele fica próxima, não igual. Numa criatura medida, o AO saiu idêntico, 99,98% do ID também, e a semelhança estrutural dos renders ficou entre 0,965 e 0,984, onde 1 é igual. O ponto mais fraco é o contraste fino da cor.
- **Não mostra a pintura numa janela.** A prévia do programa não exibe os projetos desta rota. A conferência é feita nos mapas exportados.

Cada exportação grava um recibo, `receipt.json`. A lista `uncertified` dele nomeia as camadas pintadas por regra própria do UzPainter. O arquivo pode ir para a produção, mas não serve como prova de igualdade com o Substance Painter.

## Máscaras: o ID separa os materiais

Crie um grupo de camadas por material. A máscara de cada grupo é uma seleção de cor sobre o mapa de ID, com uma cor por região. Use tolerância baixa: 0,4 fazia as máscaras vizinhas se sobreporem, e 0,05 separou cada material.

**Regra:** isole cada material em todos os canais. **Por quê:** uma base sem máscara vaza relevo e normal por baixo dos outros materiais, mesmo quando a cor parece certa. Confira BaseColor, Height, Normal, Roughness e Metallic um por um.

Três cuidados:

- **Todas as máscaras no ID atual.** Depois de uma correção de rótulo, as máscaras de raiz e as aninhadas precisam apontar para o ID novo. Numa pintura de personagem inteiro foram 18.
- **Nada de máscaras de grupo complementares.** Na junção delas, a base de baixo pode aparecer.
- **Metal não é Metallic.** A máscara de ferro não vira o canal Metallic direto. Sujeira e oxidação sobre metal usam Metallic 0.

**Regra:** borda de material errada volta para o rótulo do high; depois, novo bake só do ID. **Por quê:** a tinta segue o ID, e corrigir o rótulo atualiza a pilha sem repintar. O procedimento está no Capítulo 6.

Às vezes as faces do high não conseguem seguir uma borda que a referência confirma. Só nesse caso crie uma máscara local na pilha, com nome, limite e imagem de antes e depois. O normal, o AO e a curvatura do bake podem guiar essa máscara. Ajuste automático do ID inteiro pela geometria não é aceito.

### Máscaras de detalhe dentro do material

O ID diz onde está o tecido. A trama, a mancha e o desgaste pedem máscaras próprias, uma por característica da lista. Calcule-as em 3D, por ponto da superfície, a partir de geometria real:

- relevo e cristas do normal do high, para tranças e costuras;
- distância medida sobre a superfície até a borda, para faixas e bainhas;
- convexidade, para pregas e desgaste;
- AO, para cavidades;
- ruído 3D com semente fixa, para quebrar a repetição.

A máscara calculada em 3D atravessa cortes e rotações das ilhas de UV sem emenda. Exporte em 4K e 16 bits. Siga a referência, não uma lista automática de efeitos.

**Regra:** a bainha segue o painel da roupa, não o rasgo. **Por quê:** a distância até a borda mais próxima desenha laços em volta de cada furo. Construa um guia suavizado por painel, com largura física constante, e exclua furos e recortes antes de medir a faixa. Revise a máscara chapada antes do material completo.

## Cor: valores da referência, matéria dos swatches

A referência e a textura gerada dão valores de cor. Elas nunca decidem onde um material começa, e a imagem não é projetada como pintura.

O caráter do material vem de swatches: amostras planas, sem sombra, feitas a partir da referência, com escala física declarada. Projete-as em 3D pelos três eixos (projeção triplanar), para não depender da UV.

**Regra:** a cor característica sai de um swatch derivado da referência, nunca de ruído genérico. **Por quê:** ruído procedural não reproduz martelado, manchas nem ferrugem localizada (lição 41).

Para cada swatch:

1. Descreva a construção no pedido. Feltro pede fibras curtas e densas; tecido tramado pede fios entrelaçados.
2. Decida a escala por peça. Os 15 cm que serviram a um chapéu não são um padrão.
3. Confira as dimensões reais da imagem recebida. O pedido não garante o tamanho.
4. Teste a repetição 2×2 e o deslocamento de meio tile.
5. Compare a distribuição de tons com um recorte da referência.
6. Guarde imagem, pedido, referências e assinatura do arquivo.

O swatch não é uma medição de cor real, e a cor dele nunca vira altura sozinha.

## Pilha de camadas e profundidade

Monte cada grupo de baixo para cima, sempre com camadas editáveis.

1. **Base:** um swatch projetado, com cor, relevo e rugosidade. Preenchimento chapado, sem relevo nem variação de rugosidade, não conta como material.
2. **Variação ampla:** tingimento e manchas.
3. **Desgaste intermediário:** abrasão, corrosão, cavidades, bordas gastas.
4. **Detalhe fino:** fibra, grão, poro.
5. **AO e cavidade sobre a cor**, em camadas próprias e moderadas.
6. **Sujeira**, por último.

Ative os canais de uma camada antes de definir cores e fontes. Na ordem contrária, os valores são zerados e o preenchimento sai branco.

### Três escalas de relevo

| Escala | O que entra |
|---|---|
| Ampla | Tingimento, manchas, desgaste distribuído |
| Intermediária | Corrosão, cavidades, abrasão |
| Fina | Grão, fibra, poro, microfissura |

Cerca de 80% da leitura está nas formas médias e grandes. Ruído fino sobre cor chapada não substitui a escala intermediária, e pontos coloridos não são corrosão. Uma cavidade de verdade tem Normal e Height coerentes, recesso escurecido e rugosidade que acompanha.

Se a peça ficou lisa, confira nesta ordem: canais ativos, modo de mistura e opacidade do Height, máscaras e escala da projeção.

### Contato, sujeira e tom

**Regra:** a peça precisa ler bem até sob luz chapada. **Por quê:** a luz do jogo muda, e recessos e materiais não podem depender dela. Por isso o AO e a cavidade fina escurecem o BaseColor, com moderação: em excesso, estragam a leitura sob luz direta. Antes de usar o AO, confirme que não sobrou falha de raio (Capítulo 10).

Construa a sujeira em hierarquia:

1. poeira clara e fosca nas superfícies voltadas para cima;
2. terra média nas cavidades;
3. imundície escura e oleosa no fundo dos vincos;
4. partículas esparsas.

Inclua só o desgaste que a referência sustenta.

**Regra:** uma camada de tom mexe só na cor. **Por quê:** numa armadura, um tom de ouro em opacidade total escrevia cor e rugosidade. Todos os 924.412 texels (pixels de textura) do miolo ficaram com o mesmo RGB e a mesma rugosidade, e o ouro parecia uma chapa (lição 44). Com o tom só na cor, o RGB mais frequente caiu para 5,2% do miolo, e a rugosidade passou a variar de 78 a 84 entre os percentis 5 e 95, numa escala de 0 a 255 (antes, 92 nos dois).

### Casos por material

O método é o mesmo; o que muda é onde o detalhe mora.

| Material | O que decide |
|---|---|
| Tecido em camadas | O grão segue os painéis da UV; cor e relevo em camadas separadas; bainha por guia suavizado |
| Feltro | Fibras curtas e densas, em swatch com escala física |
| Couro | Grão e craquelado na escala de uso; num braçal, o craquelado viveu quase todo em BaseColor e Roughness |
| Metal | Martelado preservado, ferrugem concentrada, bordas gastas |
| Osso | Cavidades e manchas em relevo e cor; exige densidade antes da tinta, e um esqueleto inteiro numa folha de 4K ficou borrado no crânio |
| Pele, músculo, quitina | A receita de carne molhada, na próxima seção |

## Carne de criatura: molhada e escura

Fantasia sombria pede carne úmida, escura e saturada. Uma primeira pintura saiu seca, com rugosidade alta e relevo de pele ruidoso, e foi recusada (lição 46). A segunda passada virou o padrão.

**Regra:** toda criatura com carne, pele, músculo, quitina ou osso começa da [receita de carne molhada](../../.claude/skills/pbr-painting/recipes/wet-flesh.json). **Por quê:** o método que já foi aceito é o ponto de partida; inventar outra pilha a cada criatura repete erros já pagos (Capítulo 16).

A receita é uma pilha por região do ID: pele, músculo, carapaça, osso e, quando há, a parte que brilha. Cada região começa de um swatch em projeção triplanar. Às vezes só o relevo e a rugosidade dele são usados, com a cor trocada por um valor fixo. Por cima entram preenchimentos com máscaras de grunge (texturas de desgaste) ou máscaras inteligentes. O que faz a superfície parecer molhada e viva:

| Ingrediente | Como entra |
|---|---|
| Relevo de carne | Swatch de músculo estriado. Swatch de pele cheio de ruído lê como casca de árvore |
| Base | Vermelho escuro e saturado |
| Oclusão | Desvio de cor para o violeta nos recessos, com máscara de oclusão forte |
| Veias | Grunge de veias, violeta escuro, rugosidade baixa |
| Rugosidade da carne | Base molhada de 0,26 a 0,34, com manchas quase espelhadas de 0,05 a 0,1 (umidade, escorridos, gotas) |
| Sangue | Nos sulcos, rugosidade 0,1 |
| Quitina (carapaça) | Rugosidade 0,42, com arestas polidas a 0,22; nunca fosca a 0,9 |
| Dentes, garras, osso pequeno | Base marfim, relevo do swatch fraco (0,08) e em ladrilho pequeno, raiz escura de gengiva pela oclusão, sangue seco a 0,4 no recesso |

O relevo fica fraco nas peças pequenas por um motivo medido: relevo forte nos dentes alimentou a máscara de cavidade e pintou listras pretas.

Use os mapas de uma criatura aceita como faixa de comparação:

| Medida nos mapas | Percentis | Valores |
|---|---|---|
| Valor (claridade da cor) | 5, 50 e 95 | 0,12, 0,29 e 0,53 |
| Saturação | 50 e 90 | 0,50 e 0,82 |
| Brilho (1 menos a rugosidade) | 10, 50 e 90 | 0,33, 0,58 e 0,84 |

**Regra:** meça uma referência nos mapas, não num render de apresentação. **Por quê:** a luz de estúdio de um visualizador clareia tudo e esconde o tom escuro. O valor e a rugosidade só aparecem certos nos próprios mapas.

## Brilho emissivo

Uma parte que emite luz pede um quarto mapa, o Emissive: em sRGB, preto fora do brilho, com master de 4096 e entrega na mesma resolução dos outros. A intensidade fica num parâmetro do material na engine, nunca pintada na cor base.

A máscara tem duas partes: a região do núcleo, por seleção de cor no ID, e um decaimento sobre as superfícies internas vizinhas. Máscara pintada à mão para esconder um ID errado não é aceita.

**Regra:** só acende o texel que enxerga o núcleo. **Por quê:** distância pura atravessa parede. Numa criatura com o brilho dentro do tronco, o primeiro decaimento tinha um piso de 0,15 e nenhuma oclusão, e a carne a até 9 cm da borda da cavidade ficou laranja (lição 47).

Para calcular, lance raios do texel até amostras do núcleo e use só as que não encontram a malha no caminho. A intensidade é:

```text
brilho = (1 − d/R)² × (0,15 + 0,85 × orientação)
```

`d` é a distância até o núcleo e `R`, o alcance: naquela criatura, 9 cm, com um raio maior para as costelas em volta do brilho. `orientação` diz quanto a superfície está virada para o núcleo. A conferência foi direta: nenhum texel aceso que não seja osso a mais de 10 cm do núcleo.

Faixas de outro material nas costelas ou metade de uma cavidade rotulada como pele são defeitos de ID. Eles se resolvem no Capítulo 6, não na tinta.

## Revisão: sem luz primeiro

**Regra:** revise o BaseColor sem luz antes do PBR iluminado. **Por quê:** o relevo pega luz exatamente onde a máscara está quebrada e esconde o contorno ruim. Sem luz, o serrilhado aparece inteiro (lição 45).

Faça a revisão nesta ordem:

1. **BaseColor sem luz**, no mapa exportado: contornos, vazamentos, manchas soltas, costuras.
2. **Relevo em separado**, em material neutro.
3. **PBR iluminado** sob a luz padrão de comparação, ao lado da referência (Capítulo 18).
4. **Mapas finais no low exato**, o da entrega: material iluminado e BaseColor sem luz, de frente, costas, perfis e três quartos, com closes das partes difíceis.

O último passo não é formalidade. Já houve variação de cor invisível no programa de pintura e visível no render final. O cabelo em cards entra nessa prancha com a opacidade como transparência.

Compare tom e distribuição com a referência, não uma nota isolada. Um braçal passou da meta de granulação e ficou salpicado e mais laranja que a referência (lição 41).

Quatro portões fecham a pintura. Os dois primeiros, R1 e R2, foram cumpridos no Capítulo 6.

| Portão | Passa quando |
|---|---|
| R3: o ID chega inteiro às máscaras | Zero discordâncias entre o high rotulado e o ID bakeado, no miolo de cada material. Toda máscara aponta para o ID atual. Fora de uma faixa de 2 texels na borda, cada texel tem um único dono |
| R4: nada de rerrotular por heurística; o acabamento sobrevive | Nenhuma correção ativa por recorte, mancha ou vizinho. Toda mudança de dono depois do bake é uma máscara local com nome e limite. Ajuste de cor não toca rugosidade, metal, altura nem normal. Um material que deve variar reprova quando um único RGB cobre mais de 98% do miolo e a rugosidade quase não muda |
| R5: canais seguros | Nenhum texel do Normal com azul até 127, nem na margem das ilhas. Nenhum erro de metal e não metal sem explicação. Nenhum vazamento novo nas costuras. Malha e UV iguais às aprovadas |
| R6: sem luz primeiro, os mapas exportados fecham | Mapas exportados na malha de entrega, sem luz e em PBR: frente, costas, os dois lados e cada close do contrato de features. Nenhuma falha visível aberta. PBR iluminado sozinho nunca aprova |

Nem toda checagem tem ferramenta. O que não foi medido fica "pendente", nunca "passou".

Com os portões fechados, um revisor compara o modelo pintado com a referência, no enquadramento do jogo, numa rodada só (Capítulo 2). A última palavra sobre o visual é do dono.

## Exportação e variantes

O master sai em 4096. Para a autoria, exporte PNG de 16 bits: BaseColor, Normal, Metallic, Roughness, Displacement e AO.

Para a Unreal, o conjunto é BaseColor, Normal e ORM em PNG de 8 bits, mais o Emissive quando há brilho. ORM junta Occlusion, Roughness e Metallic num mapa só, com sRGB desligado. A resolução de entrega depende da classe da criatura (Capítulo 15).

Salve o projeto e os mapas na mesma rodada. Projeto de uma versão com mapas de outra é a origem de muita comparação inválida.

As camadas por característica permitem variantes de cor sem refazer máscaras. De uma só túnica saíram sete. Preserve a pilha editável para produzir essas variantes.

Mudança de geometria ou de UV exige recarregar a malha, refazer bakes e máscaras e conferir a transferência das camadas. Não estique uma roupa já pintada para acomodar um acessório novo.

## Caso especial: prévia pintada de um high

Quando não há acordo sobre gerar um high de novo, uma pintura rápida pode responder antes de outra geração. Numa montaria de esqueleto exposto, a prévia usou uma cópia de trabalho:

- o high reduzido para 240 mil triângulos, com UV automática;
- o normal assado com 6 mm de cage e 14 mm de raio, sem raio perdido;
- uma pilha de osso já aceita, com cores tiradas da vista de descanso;
- cascos e orelhas separados por máscaras de posição em 3D.

Pintada sob a luz padrão, a construção se leu, e a produção seguiu com aquele high. As diferenças ficaram registradas.

**Regra:** a prévia só existe com o pedido do dono registrado, e nada dela vai para a produção. **Por quê:** ela pula etapas e verificações. A UV automática e as máscaras por posição só são aceitáveis ali porque o resultado é jogado fora. A pintura de verdade é refeita pela etapa normal.

## Armadilhas

- **Contorno remendado na folha de UV.** Trocar rótulos por vizinhança ou mancha não melhora a borda (lição 16). Corrija o rótulo no high e refaça só o bake do ID.
- **Preenchimento branco e relevo morto.** Os canais foram ativados depois das cores. Ative primeiro e confira a exportação real.
- **Material com um valor só.** Uma camada em opacidade total escreveu cor e rugosidade por cima da variação. Limite o tom à cor.
- **Defeito coberto por luz, ruído ou câmera.** A falha volta na engine. Revise sem luz e em todas as vistas.
- **Composto apresentado como pintura.** Imagem montada fora da pilha só serve para checar máscara. A autoria de cor fica na pilha.
- **Relevo pequeno virando sujeira.** Relevo forte em dente ou rebite alimenta a máscara de cavidade. Enfraqueça o relevo nas peças pequenas.

Checklist desta etapa: [Apêndice B, item B.11](B-checklists.md).

Onde está o código: [`uzmigames/uzpainter`](https://github.com/uzmigames/uzpainter) · [`Pipeline/creature/uz_paint.py`](../../Pipeline/creature/uz_paint.py) · [`SmartMaterials/README.md`](../../SmartMaterials/README.md) · [`Pipeline/creature/paint_look.py`](../../Pipeline/creature/paint_look.py) · [`Pipeline/archive/blender/painting/feature_masks_blender.py`](../../Pipeline/archive/blender/painting/feature_masks_blender.py) · [`Pipeline/painting/garment_material_masks.py`](../../Pipeline/painting/garment_material_masks.py) · [`Pipeline/painting/regularize_garment_hem.py`](../../Pipeline/painting/regularize_garment_hem.py) · [`Pipeline/archive/blender/render/painted_board_blender.py`](../../Pipeline/archive/blender/render/painted_board_blender.py)
