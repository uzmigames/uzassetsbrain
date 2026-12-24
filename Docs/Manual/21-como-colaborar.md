# Capítulo 21 — Como colaborar: sessões, painel e documentação

As conversas dos agentes não se sincronizam sozinhas. Este capítulo mostra como várias sessões dividem a mesma pasta e os programas da mesma máquina, pedem trabalho umas às outras e registram o que aprenderam. Os papéis e as decisões estão no Capítulo 16.

![A pasta é o que as sessões têm em comum: registros em arquivos, uma vez por programa compartilhado e um pedido completo por trabalhador.](images/diag-colaboracao.svg)

## O que uma sessão sabe da outra

Uma sessão só conhece o que está em arquivo. O que ficou só na conversa não existe para as outras, nem para a mesma sessão amanhã.

| Pergunta | Onde está a resposta |
|---|---|
| Em que etapa está a criatura, e o que fazer agora? | O controlador, `run.py status` (Capítulo 17) |
| O que está errado nela, e qual arquivo vale? | O registro de ocorrências |
| O que está rodando neste minuto? | Os avisos do UzCatalog, feitos por `Pipeline/panel/now.py` |
| Quem está usando a placa de vídeo? | `python Pipeline/render/gpu_turn.py` |
| O que o dono decidiu para sempre? | A seção 5 de [`AGENTS.override.md`](../../AGENTS.override.md) |

**Regra:** nunca sobrescreva nem descarte o trabalho de outro agente. **Por quê:** a pasta do projeto é uma só, e a mudança que você não reconhece pode ser a única cópia do trabalho de uma sessão ao lado. Crie uma versão nova e avise.

Diagnosticar um problema não dá posse do conserto; combine a passagem antes de editar um arquivo de outra frente. Na passagem de bastão, diga em separado: o arquivo aberto, o estado salvo, os mapas exportados, as imagens revisadas e o aceite do dono, se houver. Salvar um arquivo não prova entrega.

## Programas compartilhados e processos próprios

Só uma sessão usa um programa aberto por vez. A trava, um registro de uso exclusivo, protege esse acesso. Ela não dá posse de arquivos nem autorização para apagar.

**Blender aberto.** Quem vai alterar a cena avisa, trabalha, salva e libera. Ler a cena ou capturar uma imagem não exige exclusividade. O processo privado, sem janela, também não, se lê só arquivos salvos e estáveis, não toca a instância aberta e escreve só no próprio rascunho ou em versões novas da sua frente.

**Blender na placa de vídeo.** Render e bake esperam a vez em `gpu_turn.py` (Capítulo 20). No máximo dois por sessão: um trabalhando e um na fila, porque cada um segura a própria cena na memória.

**Unreal.** O projeto é um só, e duas sessões nele ao mesmo tempo se atropelam. Os scripts de `Pipeline/engine/` pegam e devolvem a trava sozinhos. Nada se altera enquanto alguém joga no editor.

**UzPainter.** Não é um programa compartilhado: cada pintura roda no próprio processo, com o próprio arquivo de sessão. O que se divide é a memória da máquina, e o script de pintura espera até caber mais uma exportação. A ordem de trabalho é fixa:

1. Rodar os passos da pintura, um por vez, e parar no primeiro que falhar.
2. Salvar o projeto.
3. Exportar os mapas e ler o recibo.
4. Olhar os mapas exportados.
5. Registrar arquivo, rodada e pendências.

Trava presa só se recupera depois de confirmar que todos os que escrevem pararam; a idade da trava não é prova.

## Como pedir trabalho a um agente

Um pedido completo declara:

- o que entregar e a checagem que prova que terminou;
- os arquivos de entrada, com o caminho;
- a pasta em que a sessão pode escrever e onde ficam as saídas;
- o prazo e o que já foi tentado, com o resultado;
- o que é proibido: apagar, controlar programa compartilhado e usar comando destrutivo do Git.

O pedido e o registro da execução ficam guardados juntos. O trabalhador não viu a conversa: o que não está no pedido, ele não sabe. Ponha todas as tarefas da etapa num pedido só.

Quem trabalha no Claude Code e quer um trabalhador do Codex abre a sessão pelo lançador, `Pipeline/mcp/codex_run.py`. **Por quê:** ele aplica o limite de escrita, o prazo e a etapa aberta no controlador.

**Regra:** revise a saída de outro agente antes de usá-la ou mostrá-la. **Por quê:** quem produz tende a ver o que quis fazer. Relatório de "concluído" não substitui abrir o arquivo.

## Como consultar outro modelo

O script `Pipeline/generation/model_panel.py` manda o mesmo pedido, com as mesmas imagens, a um ou mais modelos. Os modelos Claude respondem pelo próprio Claude Code; os outros, pelo 9Router. As regras de decisão estão no Capítulo 16. O lado prático:

- Mande a todos o mesmo texto e as mesmas imagens. O modelo consultado não procura arquivos: o que não foi anexado não existe para ele.
- Escreva uma pergunta fechada, com o registro da falha, as medidas, as alternativas, o custo e o risco de cada uma.
- Na leitura cruzada, cada modelo recebe os pareceres dos outros e dá o voto final.
- Envie imagens em JPEG, com cerca de 760 px. Acima de uns 5 MB no total, o roteador recusa.
- Receba a resposta em fluxo contínuo. Há modelos que passam de 30 s até a primeira palavra, e sem fluxo a chamada expira.
- A chave vem do arquivo `.env` e nunca aparece em registro, documento ou conversa.

## Documentar faz parte da entrega

Problema, correção pedida ou desvio gera registro na mesma tarefa. Quem encontra registra o diagnóstico; quem corrige acrescenta o resultado que se pode verificar.

| Registro | Para que serve |
|---|---|
| Regras da casa, `AGENTS.override.md` | O que é obrigatório sempre; as regras do dono, na seção 5 |
| Procedimento registrado (skill) | O método aceito de uma etapa, escrito a partir dos arquivos reais |
| Guia e contrato da criatura | As decisões que valem só para ela |
| Registro de ocorrências | O que está errado ou em correção agora (Capítulo 17) |
| `Docs/<Nome>-Learnings.md`, na pasta da criatura | O que ela ensinou, escrito quando o projeto fecha (Capítulo 15) |
| Cartão de lição, em [`Docs/Lessons/`](../Lessons/README.md) | Sintoma, causa, correção, checagem e limite do que serve a outros modelos |
| Manifesto | As versões e os arquivos de uma entrega (Capítulo 19) |

O cartão de lição separa causa confirmada de hipótese e correção validada de pendente. Teste sintético não prova render nem aprovação artística. Antes de abrir um cartão, procure o assunto e atualize o que já existe. Lição que muda a rota vira mudança na especificação, não só um cartão.

Registre todo parâmetro que foge do padrão. Uma recuperação divergiu em quatro de quinze máscaras porque a receita omitia as 120 iterações usadas e rodou com 40.

## Língua e Git

**Regra:** o que se escreve no repositório fica em inglês; a conversa segue a língua do dono, e este manual é em português. **Por quê:** qualquer agente e qualquer pessoa de fora consegue ler os registros, e o dono lê a resposta na língua dele.

No Git, um commit por unidade terminada, no mesmo bloco de trabalho, só com os próprios arquivos e pelo caminho deles. Nunca `git add -A` quando várias sessões dividem a pasta. O envio (push) só acontece quando o dono pede.

Operação destrutiva exige autorização expressa do dono: descartar mudanças, limpeza forçada, envio forçado, reescrever ramo compartilhado, guardar mudanças de lado, apagar ramo e trocar de ramo com mudanças alheias na pasta. Ninguém apaga nem move a pasta `.git`. O que entra e o que não entra no Git está no Capítulo 20.

## Armadilhas

- **Mapas iguais aos da rodada anterior.** Um passo falhou e ninguém leu, ou a mudança não entrou na pilha. Leia no mapa novo um texel onde a mudança tem de aparecer.
- **Esperar parado.** Trabalho longo roda em segundo plano, com prazo e processo identificado; o aviso de término retoma a sessão. No prazo, encerre só os processos que são seus.
- **Guardar uma decisão na memória do agente.** Ela não viaja com o Git, e o próximo agente não a vê. Escreva no repositório.

Onde está o código: [`Pipeline/mcp/codex_run.py`](../../Pipeline/mcp/codex_run.py) · [`Pipeline/generation/model_panel.py`](../../Pipeline/generation/model_panel.py) · [`Pipeline/production/occurrences.py`](../../Pipeline/production/occurrences.py) · [`Pipeline/panel/now.py`](../../Pipeline/panel/now.py) · [`Pipeline/catalog/catalog.py`](../../Pipeline/catalog/catalog.py)
