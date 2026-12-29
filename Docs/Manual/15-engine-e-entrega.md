# Capítulo 15 — Engine e entrega (Unreal 5.9)

Esta etapa leva a criatura pintada, rigada e animada para a Unreal, confere se ela chegou inteira e a deixa pronta para um jogo: física de queda, controles, controlador de animação e o conjunto de clipes. Ela termina na pasta `Final/`, com tudo o que se entrega e guarda. A engine principal é a Unreal 5.9, operada pelos agentes por meio do MCP dela (Capítulo 20). A Godot fica para testes que se adaptem melhor a ela.

| Ficha da etapa | |
|---|---|
| Entra | O rig com pesos (Capítulo 13), os clipes (Capítulo 14), os mapas pintados (Capítulo 11) e o high (Capítulo 5) |
| Sai | A criatura montada na pasta dela na Unreal e a pasta `Final/` completa |
| Rota C (criatura fechada) | Uma malha esquelética só; dividir em partes, apenas se o dono pediu |
| Rota P (equipamento) | Cada peça com arquivo, origem e texturas próprios, presa ao corpo do jogador |
| Verificação | Conferência numérica da importação e portão G2: o olhar de quem produz, no enquadramento do jogo |
| Tempo | 20 minutos para exportar e conferir na engine |

## Uma pasta por criatura

**Regra:** todas as criaturas entram em `Unreal/Brain.uproject`, cada uma em `/Game/<Criatura>/`. Nada dela fica fora dessa pasta, e nenhuma pasta de teste fica em `/Game`. **Por quê:** um projeto central é mais fácil de manter, e a separação permite levar cada criatura sozinha para o pacote de venda.

| Pasta | Conteúdo |
|---|---|
| `Animations/` | Clipes, blend spaces e montages |
| `Audios/` | Sons, presos às animações nos momentos deles |
| `Blueprints/` | Animation Blueprint e Blueprint do personagem |
| `Materials/` | Material base e instâncias |
| `Meshes/` | Malha esquelética |
| `Rigs/` | Esqueleto, Physics Asset, IK Rig e Control Rig |
| `Scenes/` | Preview e cenas de exemplo |
| `StaticMeshes/` | Equipamentos rígidos |
| `Textures/` | Texturas por parte |

O projeto não fica no git, por ser binário. Tudo que os scripts geram pode ser reconstruído.

**Regra:** a versão da Unreal de um projeto só avança. **Por quê:** voltar quebra o projeto. Depois de avançar, confira a API da versão instalada: o retarget já mudou sem aviso entre versões.

## Exportar de uma cópia corrigida

A exportação (`Pipeline/engine/export_scene.py`) lê o rig do documento de cena (`.uzsource`), sem abrir janela, e trabalha numa cópia. A fonte precisa ser um arquivo permanente. Ele recusa fontes da pasta temporária, porque uma composição já se perdeu assim.

Na cópia, a pose é zerada e saem só os ossos de deformação, sem os ossos terminais automáticos (leaf bones). O objeto da armadura se chama `Armature`, porque a Unreal elimina esse objeto e joga as transformações dele no osso raiz. É aí que nasce o defeito clássico: um FBX em metros chega com o `root` em escala 100 e girado 90°, e os pontos de encaixe saem cem vezes menores.

A correção é feita pelo próprio exportador, sempre na cópia:

1. O arquivo sai em centímetros, com ossos e malhas na mesma escala.
2. O `root`, que não carrega pesos, fica com a matriz de descanso na identidade: sem deslocamento, giro ou escala extra.
3. O FBX é escrito por `Pipeline/scene/fbx.py` e lido de volta antes de valer.

**Regra:** confira a pose lida dentro da Unreal, nunca só pela releitura do arquivo no programa que o escreveu. **Por quê:** quem escreveu desfaz a própria conversão e esconde o defeito (lição 61). Num rig novo, confirme antes que o `root` não tem pesos.

Da cena para a Unreal, a posição vira `(x, −y, z) × 100`, de metros para centímetros. Num esqueleto humanoide, o erro medido foi de 0,0 cm em pelve, cabeça, mãos e pé. Junto do FBX sai um arquivo de descanso com as matrizes dos ossos, os slots de material e as dimensões, usado para converter pontos de encaixe e conferir a importação. Os níveis de detalhe (LOD) pedidos pela classe da criatura (Capítulo 8) saem na mesma exportação, um arquivo por nível.

### Criatura montada por partes

A meta é uma malha esquelética combinada, com um material ou poucos. As fontes continuam separadas e editáveis; a junção acontece só na cópia.

- Combine sem soldar, refazer a malha ou deformar formas aprovadas. Componentes desconectados são aceitos.
- Não construa anatomia escondida: só o que aparece e a sobreposição sob golas, mangas e aberturas. O esqueleto continua completo.
- Juntar objetos não reduz materiais. Unir slots exige um atlas validado, sem perda de aparência.
- Depois de juntar, confira de novo aparência, normais, pesos e cobertura em movimento.

## Importar e conferir

A importação cria a malha com esqueleto e Physics Asset (o conjunto de corpos físicos ligado a ela), usa as normais do arquivo e gera tangentes MikkTSpace. Itens rígidos entram como malha estática `SM_`, com a origem na empunhadura.

Dois comportamentos do Interchange, o importador da Unreal, pedem cuidado:

- **Ele cria um material vazio por slot**, e alguns slots ficam presos neles. Atribua as instâncias certas por último e releia depois de salvar.
- **Ele conserva a pose antiga** quando se reimporta sobre um esqueleto existente. Apague antes a pasta de malhas gerada. A exclusão só pode atingir conteúdo gerado e recuperável, nunca trabalho editado à mão.

A conferência compara o que a Unreal leu com o que saiu da cena:

| Item | Passa quando |
|---|---|
| Ossos | Mesmo conjunto e mesma hierarquia; posição com erro de até 0,1 cm |
| `root` | Posição, giro e escala na identidade |
| Dimensões | Diferença de até 0,5% ou 1 mm |
| Altura | Diferença de até 5% em relação ao contrato |
| Malha | Uma só, com todos os slots preenchidos pela instância certa |
| Texturas | O mesmo arquivo da entrega, com cor, compressão e canal verde corretos |

A releitura acontece também num processo novo da Unreal, com o que ficou salvo. Um material correto na memória pode não ter ido para o disco. Não confira dados de malha no modo sem gráficos (`NullRHI`): nele, a contagem de canais de UV deu zero até para o cubo padrão da engine.

## Materiais e texturas

A automação cria um material base (`M_<Criatura>_Master`) e uma instância por parte (`MI_<Criatura>_<Parte>`). Os mapas têm nomes e tratamento fixos:

| Mapa | Conteúdo | Na Unreal |
|---|---|---|
| `T_<Criatura>_<Parte>_BaseColor` | Cor base | sRGB ligado |
| `..._Normal` | Relevo fino, convenção OpenGL | sRGB desligado, canal verde invertido (flip green) |
| `..._ORM` | Oclusão ambiente no R, rugosidade no G, metal no B | sRGB desligado |
| `..._Emissive`, só em criatura que brilha | Cor do brilho | sRGB ligado, multiplicado por um parâmetro de intensidade |

sRGB é o tratamento das imagens de cor; mapa de dados não pode recebê-lo. A entrega tem 8 bits por canal, na resolução da classe. Fontes de 16 bits são só lidas e reduzidas na cópia. Sem oclusão ambiente, o canal R recebe branco, e a ausência fica registrada. O cabelo em cards tem material próprio (Capítulo 12).

**Regra:** todos os mapas vêm da mesma rodada de pintura. **Por quê:** a cor de uma rodada com o relevo de outra quebra a coerência da entrega (Capítulo 19).

## O pacote de jogo

**Regra:** toda criatura termina na Unreal com Physics Asset, Control Rig, Animation Blueprint e o conjunto de clipes do Capítulo 14. **Por quê:** quem recebe a criatura precisa poder controlá-la, empurrá-la e montar nela sem trabalho extra.

Um comando só monta o pacote e o experimenta com o jogo rodando: `Pipeline/engine/ue_creature_live.py` importa, cria os pontos de encaixe, os corpos físicos, o Control Rig e o Animation Blueprint. `ue_gait_live.py` mede as trocas de passada.

![O pacote de jogo: as seis partes que toda criatura leva para a Unreal, e o que a loja pede a mais.](images/diag-pacote-pronto.svg)

### Physics Asset: corpos medidos na pele

O Physics Asset serve para colisão, para empurrões e para o ragdoll, o corpo que deixa de seguir a animação e cai pela física. A morte do jogo não usa o ragdoll, porque ela é um clipe escrito até o fim (Capítulo 14); mesmo assim, o conjunto físico sai testado, para quem quiser usá-lo.

O Physics Asset automático da Unreal não serve. Num quadrúpede de 2,5 m, as cápsulas dos pés passavam de 6,1 a 7,2 cm abaixo da sola; o piso do editor segue os corpos físicos, e a criatura parecia flutuar (lição 62).

O nosso é montado a partir de um arquivo de corpos medido no rig:

1. **Uma cápsula por osso principal.** Tronco, as quatro patas até os dedos e cada osso de cada cadeia. Osso sem corpo (`root`, mandíbula, escápula) segue o ancestral mais próximo.
2. **Raio por dentro da pele.** É a mediana da distância dos vértices do osso até ele. A pata termina 0,5 cm acima da sola.
3. **Sem sobreposição entre corpos não vizinhos.** Os raios encolhem até se separarem, nunca abaixo de 45% do medido. Os pares que ainda se tocam ficam com a colisão desligada.
4. **Juntas limitadas nos três eixos**, com limite duro. O limite suave que a junta nova traz vem desligado, porque o peso do corpo o vence.
5. **Colisão só com o mundo.** Com os corpos batendo entre si, o ragdoll se empurrava a 2 a 9 m/s sem parar (lição 64).
6. **Amortecimento.** Linear 0,1 e angular 0,5; nas cadeias, 1,0 e 4,0, com detecção contínua de colisão (CCD), porque corpos finos e leves giram e atravessam o chão. Um corpo que afunda no chão é devolvido a no máximo 30 cm/s.
7. **Eixos conferidos.** O espaço do rig é levado ao da malha pelo encaixe das cabeças dos ossos. Um erro acima de 0,5 cm interrompe a montagem.

Num quadrúpede com seis tentáculos, isso deu 74 cápsulas, 73 juntas e 9 pares com a colisão desligada.

| Classe de osso | Dobra: estende, flexiona (graus) | Giro lateral, torção (graus) |
|---|---|---|
| Braço e coxa | 45, 45 | 25, 10 |
| Antebraço, canela e punho | 10, 90 | 8, 5 |
| Jarrete | 10, 70 | 8, 5 |
| Mão e pé | 30, 50 | 10, 5 |
| Dedos | 30, 45 | 8, 5 |

| Classe de osso sem dobradiça | Giro 1, giro 2, torção (graus) |
|---|---|
| Coluna e peito | 20, 20, 10 |
| Pescoço | 35, 35, 15 |
| Cabeça | 30, 30, 15 |
| Cadeia (tentáculo) | 35, 35, 10 |

**Regra:** junta de perna é dobradiça, com um lado longo e um curto. **Por quê:** com limites iguais nos dois lados, as pernas travavam como colunas, e a criatura morta ficava de pé como uma mesa.

**Regra:** entre dois corpos ligados, o mais pesado tem no máximo 8 vezes a massa do mais leve. **Por quê:** a raiz de um tentáculo presa à coluna dava 336 para 1, e o corpo caído pulava (lição 64). Com o limite, o pico de velocidade depois de assentar caiu de 205 a 680 cm/s para 10,4 cm/s. Em repouso, algumas dobradiças ainda passam do limite: até 16° no punho e 10° no braço e na coxa.

**Regra:** teste o ragdoll com a malha atualizando os ossos, e meça os ângulos das juntas além das alturas. **Por quê:** a Unreal não atualiza os ossos de uma malha fora da câmera. Num teste, as patas pareciam um metro dentro do chão, com os corpos deitados sobre ele (lição 63). Só alturas também já aprovaram juntas soltas. Use a opção `AlwaysTickPoseAndRefreshBones` na malha de teste, ou leia os próprios corpos, e olhe a pose assentada.

### Control Rig

O Control Rig, a camada de controles para animar dentro da Unreal, fica em `Rigs/`. A prova é objetiva: mover um controle precisa mover o osso mais de 5 cm. O script `ue_creature_control_rig.py` o constrói a partir do esqueleto da criatura.

### Animation Blueprint

O Animation Blueprint é o controlador que escolhe qual animação toca. Um script o gera a partir dos clipes importados e o reescreve a cada execução, então basta rodar de novo quando chegam clipes novos.

- **Dois blend spaces**, espaços em que dois valores misturam os clipes: locomoção e nado. O eixo X é a taxa de giro, e o Y, a velocidade para a frente, negativa na ré. Cada clipe entra no ponto que ele declara.
- **Uma máquina de estados:** locomoção, giro parado, um estado por quebra do parado, pulo, nado, sono e morte.
- **Montages**, clipes avulsos tocados por cima dos estados: ataques, sustos, reação a golpe e quedas.
- **Limiares.** Abaixo de 10 cm/s, a criatura está parada. Um giro parado acima de 30°/s entra no giro no lugar e sai abaixo da metade. As entradas são suavizadas em 0,15 s.
- **O parado se sorteia sozinho.** Parada, a criatura toca uma quebra a cada 8 a 14 s, nunca a mesma duas vezes seguidas.
- **O sorteio é testado com o jogo rodando.** Compilar não prova a escolha. Um script põe a criatura parada numa simulação e lê o estado: num teste de três minutos, saíram onze quebras, das quatro que existiam, sem repetir nenhuma em seguida.
- **Clipe que falta não vira estado vazio.** O estado não é criado, e as transições contornam.

**Regra:** confira o sinal do giro. **Por quê:** nos nossos clipes, o giro positivo é para a esquerda; na Unreal, para a direita. O gerador inverte o sinal; quem monta à mão inverte também.

Na morte, o Blueprint toca `death` uma vez, inteiro, e segura a última pose. Ao renascer, a criatura volta à locomoção.

### Sons

Os sons partem de um plano da criatura, `Audios/plan.json`, com um item por clipe e por momento. Eles são gerados, nivelados e postos em `Final/Audios/`; na Unreal, vão para a pasta `Audios/` e tocam pelas animações, nos marcadores do Capítulo 14. Um som só está pronto quando está nos dois lugares. Diga o custo em créditos antes de gerar um conjunto inteiro.

## Portão G2 e render de preview

O G2 é o último portão da criatura. Quem produz olha a malha importada na Unreal, não a da cena, no enquadramento do jogo e em sete poses: o descanso e seis do teste de amplitude (Capítulo 13). O dono confere a primeira criatura e, depois, uma amostra. A pergunta tem três partes: a identidade, a proporção e a pintura batem com o canônico? Todo material está no lugar? A pele cobre tudo quando a criatura se move?

O nível de preview nasce do modelo Basic da Unreal, com a criatura na origem e sem luz criada por script. Uma versão com luzes roteirizadas deu uma cena ruim e foi descartada.

**Regra:** a imagem que prova sai da Movie Render Queue, a fila de render da Unreal, com câmeras temporárias. **Por quê:** a captura simples (SceneCapture) não reproduz o aquecimento do Lumen, a iluminação global da engine, nem a exposição da janela.

Espere a compilação das texturas antes de renderizar; um teste pegou a versão mais reduzida da textura, e o material pareceu cor chapada. Mantenha o editor aberto até o aviso de conclusão da fila; fechar ao fim do script cancela os renders pendentes. A comparação com a referência segue o Capítulo 18.

## Retarget e equipamento de jogador (rota P)

**Retarget** é levar animação de um esqueleto a outro. O teste cria os IK Rigs do Manny e do personagem, que descrevem as cadeias de ossos, e um IK Retargeter entre eles, com a A-pose como referência. Ele prova só o caminho técnico. Um Manny desarmado não tem a postura nem o peso de um mago com cajado: a mão cai, e o cajado fica na horizontal. Antes de chamar a animação equipada de pronta, falta uma camada de pose de empunhadura.

**Itens rígidos.** A origem do item de mão fica no centro da empunhadura, sobre o eixo da peça, para o mesmo item entrar na mão de qualquer personagem.

| Convenção | Projeto | glTF |
|---|---|---|
| Ponta da peça | +Z | +Y |
| Frente | −Y | +Z |
| Unidade | Metros, transformação na identidade | Metros |

Peças de cabeça saem no tamanho equipado, com a origem no centro da abertura. Mudar a origem gera uma versão nova por movimento rígido, com forma, UV, normais e texturas idênticas. Os pontos de encaixe (Capítulo 13) são convertidos para o espaço da Unreal na importação.

**Roupas deformáveis** seguem o corpo por Leader Pose, em que uma malha copia a pose da malha líder. Só funciona com ossos que o líder tem; os outros ficam presos na raiz e esticam a malha.

## A pasta Final

A pasta é feita assim que low, pintura, rig e clipes estão prontos, sem esperar a engine:

| Conteúdo | Arquivos |
|---|---|
| Low | `SKM_<Nome>.fbx`, malha com esqueleto e pesos, o mesmo em `.glb` e um arquivo por nível de detalhe |
| High | `<Nome>_High.fbx` |
| Texturas PBR para a Unreal | BaseColor, Normal e ORM, mais Emissive quando houver, na resolução da classe; os masters em `master/` |
| Pelo ou penas | Cards ou groom, com os níveis mais leves, quando a criatura tem (Capítulo 12) |
| Animações | Os clipes em FBX e o registro deles, em `animations/` |
| Sons | Os arquivos nivelados, em `Audios/`, quando a criatura tem |
| Conjunto da UzEngine | `.uzmesh`, esqueleto, `.uztexture` e `.uzmat`, em `uzengine/`, quando ele é usado |
| Montagem | O documento de cena da montagem, só em modelo de várias partes |
| Projeto de pintura | O projeto editável do UzPainter |
| Registros | Dados da pose de descanso e um manifesto com a origem e a assinatura (hash) de cada arquivo |

**Regra:** a pasta só recebe o conjunto completo, com cada arquivo igual ao que foi conferido. **Por quê:** a cópia é recusada se faltar um mapa ou um nível de detalhe, ou se um arquivo mudou depois da conferência. Uma entrega parcial pareceria pronta.

Depois da cópia, atualize o UzCatalog e olhe: a criatura só está pronta quando ele mostra `finished` (Capítulo 18). O `preview.png`, render do modelo pintado, vai para a raiz da pasta dela.

### Os formatos da UzEngine

A UzEngine é a engine própria da Uzmi Games. Quem usa só a Unreal, a Unity ou a Godot pode pular esta parte. O conjunto dela é convertido do mesmo GLB da entrega: a malha (`.uzmesh`), o esqueleto, uma `.uztexture` por mapa e o material (`.uzmat`). O que ainda não está pronto:

- **Esqueleto com dois nomes.** A documentação pede `.uzskeleton`, em texto; a engine lê `.uzskel`, binário. A entrega leva o que a engine lê e registra a diferença.
- **Só a malha principal é convertida.** Níveis de detalhe, animações e Physics Asset ficam de fora.
- **Um material por malha.** A engine aplica o primeiro material a todas as seções, então um modelo com vários não aparece igual.
- **O brilho pintado não passa pelo UzToolbox.** O conversor dele grava um emissivo preto, e a conferência recusa o conjunto de uma criatura que brilha. O UzPainter grava o emissivo.
- **Aparência não provada.** A conversão é conferida arquivo a arquivo. Carregar uma criatura na engine e comparar o sombreamento é um passo posterior.

As texturas e o material também saem do UzPainter, a partir dos PNG exportados:

```powershell
UzPainter.exe cook-uzengine --set Fera --out uzengine --normal-convention opengl --albedo mapas/Fera_BaseColor.png --normal mapas/Fera_Normal.png --orm mapas/Fera_ORM.png --emissive mapas/Fera_Emissive.png
python -m tools.consumers.uzengine uzengine --maps mapas --normal-convention opengl
```

O primeiro comando grava as `.uztexture` e o `.uzmat`. A convenção do normal é obrigatória, porque os arquivos não dizem qual é. O segundo, rodado na pasta do código do UzPainter, lê o conjunto como a engine leria e aponta textura trocada, canal fora de ordem e normal com o verde invertido. Malha e esqueleto continuam saindo do UzToolbox.

### Do pacote ao produto de loja

A pasta `Final/` não é o produto à venda. Uma criatura de loja traz também variantes de cor, animações com root motion (o deslocamento levado pelo osso raiz), um Blueprint do personagem, cena de exemplo e imagens de apresentação ([`Docs/Screenshots-Guide.md`](../Screenshots-Guide.md)). Esse acabamento é feito à mão: a cena usa câmera cinematográfica e Lumen, e as ferramentas Migrate e Zip Project separam e empacotam a criatura.

## Fechar o projeto

**Regra:** com a pasta `Final/` pronta, feche o projeto da criatura no mesmo bloco de trabalho. **Por quê:** o que se aprendeu some junto com os rascunhos, e os rascunhos ocupam dezenas de gigabytes.

1. **Escreva** `Docs/<Nome>-Learnings.md` na pasta da criatura: o resultado em números, o que funcionou, o que falhou com causa e cura, o que fazer diferente na próxima.
2. **Mova** de `Temp/` para `Docs/` o que tem valor: medidas, decisões, scripts reaproveitáveis e fontes editáveis que só existam ali.
3. **Reaponte** ocorrências e documentos que citam `Temp/`.
4. **Apague** `Temp/` inteira. `Project/`, `Final/`, `Docs/` e `Concept/` ficam.
5. **Compartilhe** a lição que serve a outros modelos em [`Docs/Lessons/`](../Lessons/README.md).

## Armadilhas

- **`root` com escala 100 e giro de 90°.** O FBX saiu em metros. Exporte da cópia corrigida e confira dentro da Unreal.
- **Criatura cinza ou com slot vazio.** O Interchange deixou materiais dele nos slots. Atribua as instâncias por último e releia depois de salvar.
- **Criatura flutuando no editor.** As cápsulas dos pés passam da sola. Meça os corpos na pele.
- **Patas dentro do chão no teste de ragdoll.** A malha está fora da câmera e não atualiza os ossos. Force a atualização ou leia os corpos.
- **Render chapado, escuro ou cancelado.** Textura ainda compilando, captura fora da Movie Render Queue ou editor fechado cedo.
- **Importação aprovada tratada como entrega.** Ela prova escala, ossos e materiais. Faltam o pacote de jogo e o G2.

Checklist desta etapa: [Apêndice B, item B.15](B-checklists.md).

Onde está o código: [`Pipeline/engine/engine_export_stage.py`](../../Pipeline/engine/engine_export_stage.py) · [`Pipeline/engine/export_scene.py`](../../Pipeline/engine/export_scene.py) · [`Pipeline/engine/engine_check.py`](../../Pipeline/engine/engine_check.py) · [`Pipeline/engine/ue_creature_import.py`](../../Pipeline/engine/ue_creature_import.py) · [`Pipeline/engine/ue_preview_run.py`](../../Pipeline/engine/ue_preview_run.py) · [`Pipeline/engine/ragdoll_bodies.py`](../../Pipeline/engine/ragdoll_bodies.py) · [`Pipeline/engine/ue_ragdoll.py`](../../Pipeline/engine/ue_ragdoll.py) · [`Pipeline/engine/ue_creature_control_rig.py`](../../Pipeline/engine/ue_creature_control_rig.py) · [`Pipeline/engine/ue_animbp.py`](../../Pipeline/engine/ue_animbp.py) · [`Pipeline/engine/ue_creature_live.py`](../../Pipeline/engine/ue_creature_live.py) · [`Pipeline/engine/ue_gait_live.py`](../../Pipeline/engine/ue_gait_live.py) · [`Pipeline/engine/ue_audio.py`](../../Pipeline/engine/ue_audio.py) · [`Pipeline/audio/elevenlabs.py`](../../Pipeline/audio/elevenlabs.py) · [`Pipeline/audio/level.py`](../../Pipeline/audio/level.py) · [`Pipeline/engine/final_delivery_stage.py`](../../Pipeline/engine/final_delivery_stage.py)
