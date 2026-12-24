# Guia de instalação

Este guia deixa um agente de IA operando as ferramentas de modelagem no seu Windows: medição de malha, UV, bake, pintura, rig, animação e geração de modelos 3D. Quem instala é o próprio agente. Você baixa o repositório, abre o agente na pasta e pede. Aqui está o que só uma pessoa pode fazer, e o que esperar de cada parte.

O repositório é público: <https://github.com/uzmigames/uzassetsbrain>. Ele traz as regras, os procedimentos, os scripts e as lições. Não traz modelos nem texturas: esses você vai fazer.

Conferido em dezembro de 2026. Os comandos são para o **PowerShell**.

## O que cada peça faz

| Peça | Função | Precisa? |
|---|---|---|
| Claude Code, Codex ou Gemini CLI | O agente: lê arquivos, decide e executa os comandos | Sim, um deles |
| [UzToolbox](https://github.com/uzmigames/uztoolbox) | Mede e simplifica malha, faz níveis de detalhe, bake, pesos de rig e exportação | Sim |
| UzCatalog | O visualizador: mostra cada modelo e em que etapa ele está. Vem com o UzToolbox | Sim |
| [UzPainter](https://github.com/uzmigames/uzpainter) | UV, bake, pintura em camadas e exportação dos mapas PBR, sem janela | Sim |
| Blender 5.2 | Montagem, rig, animação e FBX | Sim |
| [TRELLIS.2](https://huggingface.co/microsoft/TRELLIS.2-4B) | Gera objetos de cenário a partir de uma imagem, no seu computador e sem crédito | Se for gerar props; pede placa NVIDIA |
| [Direct3D-V3](https://github.com/DreamTechAI/Direct3D-V3) | Gera o modelo de alta resolução de criaturas e personagens a partir de quatro vistas, no seu computador e sem crédito | Se for gerar criaturas; pede placa NVIDIA |
| GPT (imagens) | Conceito e vistas de referência | Se você não tiver as suas imagens |
| Meshy | Serviço pago que gera modelos na internet | Só se os dois geradores locais não bastarem ou não rodarem aí |
| ElevenLabs | Serviço pago que faz os sons das criaturas | Só se quiser sons |
| Unreal Engine 5.9 | Recebe a criatura pronta: física, Control Rig, Animation Blueprint | Só para a etapa da engine |

O instalador traz tudo o que é programa livre. Contas, chaves e a Unreal ficam com você.

## Antes de começar

**Computador**

- Windows 10 ou 11, 64 bits.
- Placa de vídeo com DirectX 12 e Shader Model 6.6, com o driver atualizado.
- Disco: cerca de 10 GB para a base, mais 18 GB para o gerador de props e mais 33 GB para o de criaturas.
- Memória: quanto mais, melhor. Uma exportação de cinco mapas em 4K já chegou a 34 GB. Com menos dá para limitar o uso (veja [Problemas comuns](#problemas-comuns)); ela só demora mais.
- **Para os geradores locais:** placa NVIDIA com driver para CUDA 13. Eles rodaram numa RTX 4090 de 24 GB, que chegou a 21 GB ocupados, num computador com 127 GB de memória. Uma peça só começa quando a placa tem 14 GB livres e o Windows tem 45 GB para dar. Placa e memória menores não foram testadas.

**Contas**

| Conta | Para quê |
|---|---|
| Claude (Pro ou acima, ou conta de API), ou ChatGPT para o Codex, ou Google para o Gemini CLI | Obrigatória: é o agente |
| ChatGPT | Gerar as imagens de referência |
| Epic Games | Instalar a Unreal |
| Meshy e ElevenLabs | Geração paga de modelos e de sons, se for usar |

O GitHub não pede conta para baixar o repositório. Planos e preços mudam: confira no site de cada serviço. O plano grátis do Claude não inclui o Claude Code.

## Passo 1: o Git e o agente

Abra o PowerShell e instale o Git:

```powershell
winget install -e --id Git.Git
```

Depois, **um** dos agentes. O Claude Code não precisa de mais nada:

```powershell
irm https://claude.ai/install.ps1 | iex
```

O Codex e o Gemini CLI precisam do Node antes:

```powershell
winget install -e --id OpenJS.NodeJS.LTS   # e abra um terminal novo
npm install -g @openai/codex               # Codex
npm install -g @google/gemini-cli          # ou Gemini CLI
```

**Feche o terminal e abra outro**, para ele enxergar os programas novos.

## Passo 2: baixar o repositório

Escolha uma pasta num disco com espaço, de preferência com caminho curto e sem acentos:

```powershell
cd C:\
git clone https://github.com/uzmigames/uzassetsbrain.git
cd uzassetsbrain
```

Quase tudo o que vem a seguir é instalado dentro desta pasta. Ela é também a pasta de trabalho: as suas criaturas e os seus cenários vão morar nela.

## Passo 3: pedir a instalação

Abra o agente **dentro da pasta**:

```powershell
claude     # ou: codex, gemini
```

Na primeira vez ele abre o navegador para o login e pergunta se você confia na pasta. Aceite, e escreva:

> Instala tudo.

O agente lê as instruções em `INSTALL.md`, vê o que já existe no computador e conta o que vai fazer. Depois faz uma única pergunta: quais geradores de 3D você quer.

| Resposta | Disco | Quando escolher |
|---|---|---|
| Nenhum | Nada a mais | Sem placa NVIDIA, ou se você já tem os modelos |
| Só props | 18 GB | Objetos e peças de cenário, a partir de uma imagem |
| Props e criaturas | 51 GB | Também criaturas e personagens, a partir de quatro vistas |

A resposta não é definitiva: dá para pedir os geradores depois.

Então ele roda o instalador. O que esperar:

- **O Windows pede permissão** algumas vezes, numa janela à parte. Só você pode aceitar; se a janela ficar sem resposta, a instalação espera.
- **O maior download da base é o compilador de C++** da Microsoft. Os geradores baixam mais ainda. Pode deixar rodando.
- **O agente também pede permissão** antes de rodar comandos. Leia antes de aceitar, principalmente no começo.
- **Os pacotes de Python ficam em versões fixas** no Python do sistema. Se você tem outros projetos nesse mesmo Python, eles também passam a ver essas versões.

Se uma parte falhar, as outras seguem, e o resumo no fim diz o nome dela. Peça ao agente que ache a causa e rode de novo: o que já está instalado não é refeito, e um download interrompido continua de onde parou.

**Sem o agente.** O instalador é um script comum, e você pode rodá-lo à mão:

```powershell
powershell -ExecutionPolicy Bypass -File setup/install.ps1                 # tudo, menos os geradores
powershell -ExecutionPolicy Bypass -File setup/install.ps1 -Props3D        # com o TRELLIS.2
powershell -ExecutionPolicy Bypass -File setup/install.ps1 -Creatures3D    # com o TRELLIS.2 e o Direct3D-V3
```

## Passo 4: o que só você pode fazer

Nada aqui impede de começar. Faça o que o seu trabalho pedir.

**As chaves.** O instalador cria na raiz da pasta um arquivo chamado `.env`, com o nome de cada chave e o valor em branco. Abra no Bloco de Notas e cole as que você tiver:

```powershell
notepad .env
```

| Linha | De onde vem | Para quê |
|---|---|---|
| `NINEROUTER_API_KEY` | Painel do 9Router, logo abaixo | Imagens pelo GPT, por comando |
| `MESHY_API_KEY` | Página *API Keys* da plataforma da Meshy ([documentação](https://docs.meshy.ai/en/api/quick-start)); aparece uma única vez, copie na hora | Geração paga, a última saída |
| `ELEVENLABS_API_KEY` | Painel da ElevenLabs | Sons |

**Nunca cole uma chave na conversa com o agente** nem mande o `.env` para alguém. O arquivo fica fora do Git. Se uma chave vazar, apague-a no site e crie outra.

**As imagens.** Elas são sempre feitas pelo GPT. Há três caminhos:

- **Codex:** já faz imagens com a sua conta do ChatGPT. Não há nada a instalar.
- **[9Router](https://github.com/decolua/9router):** um programa local que usa a sua conta do ChatGPT e atende por comando. Serve ao Claude Code e ao Gemini CLI.

  ```powershell
  npm install -g 9router
  9router
  ```

  O painel abre em `http://localhost:20128`. Conecte a conta em *Providers → Connect Codex* e copie a chave do painel para o `.env`.
- **As suas próprias imagens:** salve na pasta `Concept/` da criatura e diga ao agente onde estão.

**A placa de vídeo.** Atualize o driver pelo aplicativo da NVIDIA. Sem um driver para CUDA 13, os geradores locais não rodam.

**A Unreal.** Instale a 5.9 pelo Epic Games Launcher. Se ela ou o Blender ficarem fora da pasta padrão, o instalador procura e guarda o caminho; se não achar, informe:

```powershell
[Environment]::SetEnvironmentVariable("UZ_UNREAL_EDITOR", "D:\Jogos\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe", "User")
[Environment]::SetEnvironmentVariable("UZ_BLENDER", "D:\Programas\Blender 5.2\blender.exe", "User")
```

O projeto `Unreal/Brain.uproject` já liga os complementos necessários e abre a ponte com o agente junto com o editor. Num projeto seu, ligue em *Edit → Plugins* o *Unreal MCP* e o *All Toolsets* ([documentação da Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-mcp-in-unreal-editor)).

**O Blender.** O instalador põe nele o complemento [MCP for Blender](https://github.com/ahujasid/mcp-for-blender), um projeto de terceiros, com a coleta de dados desligada. Para conferir, abra o Blender, aperte `N` na janela 3D e procure a aba **MCP for Blender**. A ponte executa Python no arquivo aberto: **salve o seu trabalho antes** de deixar o agente mexer. A maior parte da pipeline não precisa dela, porque roda o Blender sem janela.

## Passo 5: abrir de novo e conferir

As pontes entre o agente e os programas (os servidores MCP) são lidas quando uma sessão começa. Feche o agente e abra outra vez **na mesma pasta**. O Claude Code pergunta se você aceita os servidores do projeto: aceite.

| Agente | Como ver as pontes |
|---|---|
| Claude Code | `/mcp`, dentro da sessão |
| Codex | `codex mcp list`, no terminal |
| Gemini CLI | `/mcp`, dentro da sessão |

A ponte `blender` só funciona com o Blender aberto, e a `unreal`, com o editor aberto. É normal que elas falhem fora disso.

Para conferir o resto:

```powershell
python setup/check.py
python setup/mcp_probe.py
```

O primeiro lista o que há e o que falta, e deve terminar com `ready to work`. O segundo deve responder `ok` para `uzpainter` e `uztoolbox`.

## Primeiro uso

Comece por algo que não gasta nada nem altera nada. Ponha um modelo `.glb` parado na pasta; a medição de malha e UV recusa arquivo com esqueleto ou animação. Peça:

> Meça o modelo low.glb com o UzToolbox e me explique, em palavras simples, o que está bom e o que está ruim na malha e na UV.

Quando o UzToolbox termina com código 2, ele não falhou: a medição rodou e achou um defeito, que está no relatório. Falha de verdade é o código 1.

Depois, vá aumentando:

> Faça três níveis de detalhe do low.glb numa pasta nova e compare a contagem de triângulos.

> Quero um baú de madeira com ferragens, de 1 metro de largura. Me mostre a imagem antes de gerar o 3D.

> Quero criar uma criatura. Antes de gerar qualquer coisa, me diga as etapas, o tempo, o que cada uma gasta e onde você vai esperar o meu ok.

O que ajuda desde o primeiro dia:

- **Aprove a imagem antes do 3D.** O modelo sai dela, e o gerador inventa o que ela não mostra. Na Meshy, cada geração gasta crédito.
- **Olhe as imagens que o agente mostra** e diga o que está errado com as suas palavras. Ele faz o trabalho; o olho é seu.
- **Diga "sempre", "nunca" ou "daqui em diante"** quando for uma regra sua. O agente a escreve na seção 5 de `AGENTS.override.md`, e as próximas sessões a seguem.
- **Acompanhe no UzCatalog,** `Toolbox\out\catalog\Release\UzCatalog.exe`: ele mostra em que etapa está cada modelo.
- **Guarde uma cópia dos seus modelos.** O Git leva só texto e código; modelos, texturas e imagens ficam no seu disco.

A ordem de uma criatura é esta: referências → modelo de alta resolução → malha leve → UV → bake → pintura → rig → animação → exportação. O rig anda junto com a pintura. O [Capítulo 2](02-visao-geral.md) explica o caminho inteiro.

## Problemas comuns

| O que aparece | Causa | O que fazer |
|---|---|---|
| `winget` não é reconhecido | Windows antigo | Instale o "Instalador de Aplicativo" pela Microsoft Store |
| `claude`, `git` ou `npm` não é reconhecido | O terminal foi aberto antes da instalação | Feche e abra o terminal |
| `python` abre a Microsoft Store, ou responde outra versão | O atalho da loja, ou um Python antigo na frente | Configurações → Aplicativos → Aliases de execução: desligue `python`; deixe o Python 3.13 primeiro no `PATH` |
| O compilador continua faltando | A instalação foi recusada, ou pede para reiniciar | Aceite a janela do Windows, ou reinicie, e rode o instalador de novo |
| O CMake não encontra `Visual Studio 17 2022` | Há outra edição do Visual Studio | Rode o instalador: ele põe o compilador de 2022 ao lado da sua |
| O `selftest` do UzPainter falha na placa de vídeo | Driver antigo, ou placa sem Shader Model 6.6 | Atualize o driver. `selftest --no-gpu` mostra se o resto está bom |
| O Blender ou a Unreal não é encontrado | Está em outra pasta | Informe `UZ_BLENDER` ou `UZ_UNREAL_EDITOR` (Passo 4) e abra um terminal novo |
| `CUDA False` ao instalar um gerador | Sem placa NVIDIA, ou driver antigo | Driver para CUDA 13. Sem uma placa dessas não há gerador local |
| O download dos pesos cai no meio | A rede | O mesmo comando de novo: ele continua |
| O gerador de 3D espera e não começa | A placa ou a memória está ocupada | Feche o que não estiver usando, como a Unreal ou um jogo. Ele espera até meia hora |
| A memória acaba na exportação do UzPainter | Os mapas em 4K pedem muita memória | Peça ao agente para usar `--memory-gb 12`. O resultado não muda, só demora mais |
| Uma ponte MCP não conecta | A sessão começou antes da instalação, ou a pasta não é confiável | Feche o agente, abra de novo na pasta e aceite confiar nela |
| `Python packages load` falta no `check.py` | Outro projeto trocou a versão do numpy | `python -m pip install -r setup/requirements.txt` |

Se for outra coisa, cole a mensagem de erro inteira para o agente e peça que ele ache a causa. Só tire dela qualquer chave que aparecer.

## Para atualizar

Peça ao agente: *"Atualiza tudo."* Ou, à mão:

```powershell
git pull
powershell -ExecutionPolicy Bypass -File setup/install.ps1 -Update
```

O `-Update` baixa e compila de novo o UzToolbox e o UzPainter. Os seus modelos não são tocados.

## Para remover

Guarde antes o que você fez em `Creatures/`, `Environments/` e `SmartMaterials/`, e apague a pasta. Fora dela ficam:

- os programas instalados pelo `winget`;
- os pacotes de Python de `setup/requirements.txt`;
- o complemento MCP for Blender, nas preferências do Blender;
- as variáveis `UZ_BLENDER` e `UZ_UNREAL_EDITOR`, se foram criadas.
