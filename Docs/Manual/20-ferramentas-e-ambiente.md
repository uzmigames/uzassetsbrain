# Capítulo 20 — Ferramentas, ambiente e arquivos

Este capítulo mostra os programas da produção, como os agentes os operam, onde cada arquivo mora e quanto tempo ele vive. É o que permite retomar uma criatura em outra sessão ou em outra máquina sem adivinhar nada. Para instalar tudo, siga o [Guia de instalação](Guia-de-Instalacao.md).

## A função de cada ferramenta

| Ferramenta | O que faz na produção |
|---|---|
| Direct3D-V3 1.1 | Gera o high de criaturas, personagens, equipamento e itens de mão, no próprio computador e sem crédito (Capítulo 5) |
| TRELLIS.2 | Gera os objetos de cenário a partir de uma foto, no próprio computador e sem crédito (Capítulo 25); é também a segunda opção para o high |
| Meshy | Serviço pago que gera 3D; só entra quando os dois geradores locais não bastam (Capítulo 5) |
| Blender 5.2 | Montagem, medição, rig, animação, validação e exportação, quase sempre sem janela |
| UzToolbox (`UzAsset3D.exe`) | Mede malha e UV, simplifica, faz o bake e gera arquivos de entrega |
| UzCatalog | Mostra as criaturas e os cenários, prontos e em andamento; vem com o UzToolbox (Capítulo 18) |
| UzPainter | UV do low, bake dos sete mapas, máscaras, pintura editável e exportação, por linha de comando (Capítulos 9 a 11) |
| Unreal Engine 5.9 | Engine principal: importação, física, animação e verificação final |
| Godot | Alternativa para um teste específico; não vem na instalação |
| Python 3.13 | Verificação e processamento fora dos programas |
| Claude Code, Codex ou Gemini CLI | O agente que opera as ferramentas |
| 9Router | Serviço local que leva pedidos de imagem ao GPT, pela conta ChatGPT de quem usa, e perguntas a outros modelos |
| ElevenLabs | Serviço pago que gera os sons (Capítulo 15) |

A versão da engine nunca volta para trás.

MCP (Model Context Protocol) é a ponte que deixa um agente operar um programa por comandos estruturados. O repositório registra cinco, os mesmos para Claude Code, Codex e Gemini CLI:

| Ponte | Para quê | Precisa de |
|---|---|---|
| `uzpainter` | Olhar por dentro de um projeto de pintura e fazer pequenas mudanças | O UzPainter compilado |
| `uztoolbox` | As operações do UzToolbox, com os relatórios | O UzToolbox compilado |
| `blender` | Ver e testar algo num Blender aberto | Blender aberto, com o complemento ligado (porta 9876) |
| `unreal` | O editor aberto: assets, cenas, Blueprints, imagens | Unreal aberta com `Unreal/Brain.uproject` (`http://localhost:8000/mcp`) |
| `rulebook` | Tarefas que atravessam várias sessões | Node |

O trabalho repetido não passa pela ponte: bake, pintura e exportação rodam pela linha de comando, sem janela. Os detalhes de cada uma estão em [`Docs/MCP.md`](../MCP.md).

Duas pegadinhas. O Python de dentro do Blender tem numpy, mas não scipy; script que precisa de scipy roda no Python do sistema. E o encerramento do cliente da ponte não prova que a operação terminou: confirme que o trabalho interno acabou e que o arquivo foi gravado antes de anunciar o resultado.

**Regra:** antes de escrever um script para uma etapa, veja se o UzToolbox já tem a operação, ou se `Pipeline/` já tem o script. **Por quê:** o que existe já foi testado, preserva as fontes e escreve o relatório; um script novo começa sem nada disso. Para procurar por palavra: `python Pipeline/catalog/catalog.py search PALAVRAS`.

## Os geradores locais: Direct3D-V3 e TRELLIS.2

Os dois são modelos abertos que transformam imagem em modelo 3D. O Direct3D-V3 lê até quatro lados do mesmo corpo e faz o high das criaturas; o TRELLIS.2 lê uma foto e faz os props. Ficam inteiros dentro do repositório, em `Tools/local3d/`, e rodam sem janela.

| O que pedem | Quanto |
|---|---|
| Placa de vídeo | NVIDIA. A medida foi feita numa RTX 4090 de 24 GB, que chegou a 21 GB ocupados nos props; placa menor não foi testada |
| Memória | O computador do teste tem 127 GB; com menos não foi testado. O Direct3D-V3 usou 19,5 GB dela além da placa |
| Disco | 18 GB para os props: 13 dos pesos do TRELLIS.2 e 5 dos programas. Mais 33 GB para as criaturas |
| Internet | Só para instalar |
| Licença | MIT. A parte que lê a imagem tem licença própria da Meta, que permite uso comercial e proíbe uso militar |

O instalador os traz com `-Props3D` (só o TRELLIS.2) ou `-Creatures3D` (os dois). Os comandos de geração estão em [`Pipeline/generation/local3d/README.md`](../../Pipeline/generation/local3d/README.md).

**Regra:** para interromper uma geração, crie o arquivo de parada; não mate o programa. **Por quê:** o encerramento forçado deixou erro no driver da placa de vídeo.

## Blender sem janela

O processo privado do Blender roda em segundo plano, com a configuração de fábrica, sem carregar a ponte compartilhada. Ele lê arquivos salvos e estáveis e grava só as saídas da própria tarefa. Três cuidados:

1. Use caminho absoluto em entrada, saída e render. Com caminho relativo, imagens já foram parar em `C:\`.
2. Desligue a cópia de segurança e a prévia do arquivo (`save_version=0` e `file_preview_type='NONE'`), que só acumulam lixo.
3. Encerre os processos que você abriu, e só eles.

**Regra:** um Blender por vez na placa de vídeo. **Por quê:** cinco renders lado a lado ocuparam 23,7 GB da placa e deixaram o computador sem uso, e não terminaram antes. A trava é `Pipeline/render/gpu_turn.py`: o render espera a vez. Os scripts do repositório já a usam; um script seu chama `gpu_turn.queue()` ao ligar a placa, e `gpu_turn.bake(...)` no lugar do bake do Blender.

**Regra:** nenhuma ferramenta abre janela do Blender ou da Unreal por conta própria, nem controla mouse, teclado ou foco. **Por quê:** o dono trabalha na mesma máquina. O resultado se acompanha pelo UzCatalog e pela imagem de prévia da criatura (Capítulo 18). A pintura também roda sem janela.

Quando o dono pede o Blender ligado à ponte, a sessão nunca é reiniciada com a configuração de fábrica, porque isso desliga a ponte. O uso dos programas compartilhados está no Capítulo 21.

## A caixa de ferramentas: UzToolbox

O [UzToolbox](https://github.com/uzmigames/uztoolbox) junta num único programa do Windows as medições e operações que antes viviam em scripts soltos. É da Uzmi Games e tem código aberto, com licença Apache 2.0, como o UzPainter. O programa se chama `UzAsset3D.exe`: tem cerca de 6 MB e roda sem Visual Studio, Python ou Node. A compilação é reprodutível: duas compilações limpas geram os mesmos bytes.

O mesmo conjunto de operações tem três portas de entrada: a linha de comando, para o artista e para scripts; um serviço local de trabalhos, para tarefas longas, que só escuta na própria máquina e exige uma chave de acesso; e o MCP, para os agentes. As três dão o mesmo relatório para a mesma entrada. `Toolbox/out/Release/UzAsset3D.exe operations` lista tudo, com as entradas e os parâmetros de cada operação.

**Regra:** toda operação que grava usa uma pasta nova, nunca sobrescreve e confere por hash que as fontes saíram intactas. **Por quê:** um relatório que pode apagar a fonte, ou que diz "ok" sem ter conferido, já custou retrabalho.

São 41 operações:

| Família | O que faz |
|---|---|
| Inspeção e UV | Contagens, densidade, sobreposição, ilhas, checker por ladrilho, cartas automáticas e reparos de UV |
| Geometria | Validação, simplificação com costuras protegidas, cadeia de níveis de detalhe, retopologia por voxels, camadas de roupa que não se cruzam |
| Bake | Normal, AO, curvatura, espessura, posição, ID e o mapa de raios perdidos |
| Referências e montagem | Confere o pacote de referências, mede peças, aplica movimentos rígidos e grava as seis vistas |
| Cabelo | Atlas de fios, cards, níveis de detalhe e os cards seguindo o rig |
| Rig | Valida o esqueleto, calcula e transfere pesos, roda as poses de amplitude |
| Exportação e entrega | GLB com pele e texturas, consolidação numa malha só e os arquivos da UzEngine |
| Produção | Lê o registro de produção, sem escrever nada |

O código de saída é 0 quando não há defeito, 2 quando a checagem achou defeito e 1 quando a entrada ou a execução falhou. Cuidado: nas checagens em Python, os números 1 e 2 têm o sentido trocado (Capítulo 19).

### Instalação

O instalador do repositório baixa e compila o UzToolbox em `Toolbox/`, onde as etapas o procuram. Para compilar à mão, instale o Visual Studio 2022 com as ferramentas de C++, o SDK do Windows e o CMake 3.24 ou mais novo, e rode dentro de `Toolbox/`:

```powershell
cmake -S . -B out -G "Visual Studio 17 2022" -A x64
cmake --build out --config Release --parallel
```

Os testes dele pedem também o PowerShell 7.
### Limites

Conheça os limites antes de confiar:

- Relatório do UzToolbox é diagnóstico, nunca aprovação artística nem liberação de etapa. Quem move a criatura é o controlador de produção.
- Ele não escreve FBX; a exportação passa pelo Blender sem janela.
- As cartas automáticas de UV não servem como UV final (Capítulo 9).
- A retopologia por voxels só aceita sólido fechado. Camada fina, vão estreito e dedo podem sumir ou se fundir, então a contagem de partes continua obrigatória.
- A simplificação já colou a frente e o verso de um tecido fino numa mesma aresta. A operação hoje detecta isso, trava a região e refaz.

Sem argumentos, ele mostra o uso e termina. A bancada de inspeção de UV, que é uma janela, só abre quando alguém pede.

## Onde cada arquivo mora

![Onde cada coisa mora no repositório. No git vai só texto; modelos e imagens ficam no disco.](images/diag-pastas.svg)

| Caminho | Conteúdo |
|---|---|
| `Creatures/<Família>/<Criatura>/Concept/` | Conceito e referências |
| `…/Project/` | Produção: etapas e tentativas, escritas só pelo controlador |
| `…/Docs/` | Guia, contrato, análises, ocorrências e aprendizados da criatura |
| `…/Temp/` | Rascunho da criatura |
| `…/Final/` | Entrega: FBX do low e do high, texturas, arquivos da UzEngine e projeto de pintura |
| `…/preview.png` | Um render do modelo pintado, inteiro e bem iluminado, refeito a cada mudança aceita |
| `Environments/<Nome>/` | Um cenário: conceito, peças, props e a lista de cenas do UzCatalog |
| `SmartMaterials/<Tema>/<Material>/` | A biblioteca de materiais: cada pintura aprovada deixa os dela aqui (Capítulo 11) |
| `Docs/` | Só o que vale para vários modelos: manual, guias, lições |
| `Pipeline/<etapa>/` | Ferramentas reutilizáveis, uma pasta por etapa |
| `Toolbox/`, `Tools/` | Os programas que o instalador traz |
| `Unreal/Brain.uproject` | O projeto Unreal único |
| `_tmp/` | Rascunho |

**Regra:** tudo que é de uma criatura mora na pasta dela, inclusive sela, arreio e armas. **Por quê:** espalhados pela raiz, esses arquivos viraram um acúmulo desorganizado.

**Regra:** nada do trabalho vive fora da pasta do repositório: nem script, nem cópia, nem pasta temporária. **Por quê:** o que fica fora não é visto pela limpeza, pelo Git nem pela próxima sessão.

**Regra:** um projeto Unreal só, com uma pasta por criatura em `/Game/<Criatura>/`. **Por quê:** a manutenção fica num lugar só, e cada criatura ainda sai isolada para o pacote do produto. As subpastas são fixas e estão no Capítulo 15; pasta de teste não fica em `/Game`.

Uma ferramenta reutilizável não leva versão no nome e recebe os arquivos como argumentos. Experimento que funcionou uma vez ainda não é ferramenta.

## O que vai para o Git

O Git guarda texto: regras, documentos, scripts, pedidos, relatórios e registros.

| Tipo | Exemplos | Onde fica |
|---|---|---|
| Texto compartilhado | Guias, scripts, relatórios, registros | Git |
| Projetos de autoria | `.blend`, `.uzp` | Disco |
| Exportações e imagens | `.glb`, `.fbx`, texturas, renders, `Final/` | Disco |
| Chaves e programas | `.env`, `Toolbox/`, `Tools/` | Máquina, nunca no Git |
| Rascunho | `_tmp/`, `Temp/` | Disco |

Clonar o repositório, portanto, não traz modelo nenhum, e o Git não protege contra a perda do disco: faça a cópia de segurança à parte. Se o dono indica uma pasta compartilhada, cada `Final/` nova é copiada para lá no mesmo bloco de trabalho e conferida arquivo por arquivo.

**Regra:** decisão, procedimento e registro ficam no repositório. **Por quê:** a memória local de um agente não viaja com o Git e não pode ser a única fonte para continuar uma criatura.

## O rascunho tem prazo de validade

A pasta `_tmp/` já chegou a cerca de 42 GB. Hoje o rascunho vence:

| Onde | Quanto vive |
|---|---|
| `_tmp/` | 24 horas, textos incluídos |
| `Temp/` da criatura | 24 horas; registro em texto de até 1 MiB vive 7 dias |
| Candidata de ocorrência aberta, com os arquivos ao lado dela | Até a ocorrência ser resolvida |

A limpeza (`python Pipeline/production/temp_cleanup.py --apply`) roda depois de cada etapa aprovada, no fim de cada bloco de trabalho e assim que a sessão recebe o aviso de rascunho vencido. Além disso, cada sessão apaga os próprios arquivos de `_tmp/` quando a tarefa acaba.

**Regra:** o que precisa durar nunca fica no rascunho. **Por quê:** a composição inteira de um personagem já se perdeu assim. Antes de fechar o bloco, mova:

- evidência e decisão para `Docs/` da criatura;
- entrada de teste para a pasta de testes da ferramenta;
- programa instalado para `Tools/`;
- script reutilizável para `Pipeline/`.

Nenhum documento, receita ou ocorrência cita um caminho de rascunho como o lugar onde algo está guardado.

**Regra:** a iteração substituída sai na hora. **Por quê:** o maior acúmulo vem de versões que ninguém mais vai abrir. Quando uma iteração passa ou um resultado é mostrado, apague no mesmo bloco as que ela substitui: pilotos de rig, UV e animação, renders já vistos, cópias descompactadas e atores de teste na cena da engine. Ficam a iteração atual, as entradas em uso, as candidatas de ocorrência aberta e a arte final.

A limpeza automática só alcança o rascunho; uma vez ela tocou em tentativas registradas e apagou histórico (lição 75). Se uma compilação em andamento usa arquivos antigos, proteja a pasta dela durante a limpeza e tire a proteção no fim. Para apagar qualquer coisa fora do rascunho, é preciso autorização, e antes vale o teste de recuperação: refazer a saída só com os arquivos duráveis e comparar byte a byte. Terminada a criatura, a pasta `Temp/` inteira sai, depois de guardado o que se aprendeu (Capítulo 15).

## Máquina nova, passo a passo

1. Clone o repositório e peça a instalação ao agente, como no [Guia de instalação](Guia-de-Instalacao.md).
2. Rode `python setup/check.py`: ele diz o que há, o que falta e o que só o dono pode trazer.
3. Traga à parte os arquivos pesados das criaturas em andamento e confira quais entradas a etapa atual pede.
4. Rode a consulta de estado da criatura (Capítulo 17) antes de retomar. Não reconstrua o estado de memória.

Blender e Unreal instalados fora do lugar de costume se indicam pelas variáveis `UZ_BLENDER` e `UZ_UNREAL_EDITOR`, com o caminho do executável.

## Armadilhas

- **Escolher o arquivo pelo maior número.** A tentativa mais nova pode ter falhado. O arquivo que vale é o registrado pelo controlador ou o apontado pela ocorrência aberta.
- **Várias exportações de pintura sem olhar a memória.** Cada uma pode ocupar 34 GB. O script `uz_paint.py` já espera até caber mais uma na memória livre. Quem chama o programa à mão dá um teto, com `--memory-gb 8` logo depois de `UzPainter.exe`. O resultado é o mesmo; só demora mais.
- **Teste que só passa na sua máquina.** O Git ignora `.blend` e `.png`, e o arquivo de exemplo do teste pode nunca ter sido enviado (lição 77). Confira os ignorados antes de entregar.
- **Lista de ferramentas não é aprovação.** O que `catalog.py` mostra pode ser só candidato. Leia o estado da ferramenta antes de usar.

Onde está o código: [`uzmigames/uzpainter`](https://github.com/uzmigames/uzpainter) · [`uzmigames/uztoolbox`](https://github.com/uzmigames/uztoolbox) · [`RELEASE.md` do UzToolbox](https://github.com/uzmigames/uztoolbox/blob/main/RELEASE.md) · [`Docs/MCP.md`](../MCP.md) · [`setup`](../../setup) · [`Pipeline/render/gpu_turn.py`](../../Pipeline/render/gpu_turn.py) · [`Pipeline/catalog/catalog.py`](../../Pipeline/catalog/catalog.py) · [`Pipeline/production/temp_cleanup.py`](../../Pipeline/production/temp_cleanup.py)
