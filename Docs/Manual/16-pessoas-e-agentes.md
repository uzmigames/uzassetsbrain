# Capítulo 16 — Pessoas e agentes: papéis, decisões e coordenação

A produção tem uma pessoa, o dono, e um ou mais agentes de IA. O dono é quem pede o trabalho e o aprova. Este capítulo diz quem faz o quê, quem decide cada coisa e quais regras mantêm o trabalho andando até a entrega. Sem essa divisão, o dono vira gargalo de perguntas que os dados já responderam, e os agentes refazem o trabalho uns dos outros.

## Quem faz o quê

| Quem | O que faz |
|---|---|
| Dono | Pede, responde se o equipamento é separado, aprova as imagens e os gastos, e julga o resultado |
| Quem produz | A sessão que assumiu a criatura. Conduz do início à entrega, divide o trabalho, decide e responde pelos bloqueios |
| Trabalhadores | Agentes abertos por ela, uma tarefa cada, com pasta de escrita, entradas, saídas, checagem e prazo definidos antes |
| Segundo olhar | Um modelo forte que não produziu a peça. Confere o high, a pintura e as trocas de técnica |
| Painel | Dois modelos ou mais, chamados só quando a mesma etapa falhou duas vezes |

Qualquer agente pode produzir: Claude Code, Codex, Gemini CLI ou outro que leia arquivos e rode comandos. As regras são as mesmas para todos e estão em [`AGENTS.override.md`](../../AGENTS.override.md). Quando o agente aceita especialistas, há cinco prontos em `.claude/agents/`: modelagem, textura, rig e animação, engine e processo.

**Regra:** quem produz a peça não é quem dá o segundo olhar. **Por quê:** o autor tende a ver o que quis fazer e a escolher o enquadramento que favorece a peça.

![O dono decide o que é dele; quem produz conduz a criatura, divide as tarefas e pede o segundo olhar a outro modelo.](images/diag-papeis.svg)

## O que é do dono

Quatro coisas são só dele:

- **A pergunta do início.** Antes das referências de um personagem novo, ele responde se o equipamento é separado do corpo ou se o modelo é uma peça só. A resposta escolhe a rota (Capítulo 2). Itens de mão, selas e cabelo em cards ou groom são separados em qualquer resposta.
- **As imagens.** Nenhuma geração 3D começa antes que ele aprove as imagens de que ela parte. Variantes e extras que ele não pediu são propostos, não feitos.
- **O aceite.** Ele olha o high e a primeira pintura no UzCatalog assim que existem. O trabalho não espera a resposta, mas a palavra dele vale mais que a de qualquer revisor.
- **Dinheiro e contas.** Créditos, licenças e acesso a serviços. Nenhum agente gasta sem o sim dele; diga o preço antes. A falta de crédito é relatada como bloqueio, com a causa.

O que ele fixa como padrão ("sempre", "nunca", "de agora em diante") vai para a seção 5 de `AGENTS.override.md`, com o motivo, e não entra em votação.

## Quem decide cada coisa

| Assunto | Quem decide |
|---|---|
| Separar o equipamento ou fazer um modelo só | O dono, antes das referências |
| Imagens, créditos, contas | O dono |
| Próximo passo, técnica, escolha entre candidatas | Quem produz: decide, faz e relata |
| Resultado de uma etapa numérica | As checagens automáticas, mais o olhar de quem produziu |
| High (G1) e modelo pintado | Um revisor, uma rodada cada |
| Engine (G2) | As checagens automáticas e o olhar de quem produz; o dono confere a primeira criatura e uma amostra |
| Troca de técnica depois de duas falhas iguais, mais tentativas ou mais horas | O painel |
| Mexer no que já está pronto; recomeçar uma criatura | Só por ordem do dono |

**Regra:** não pergunte ao dono o que é de quem produz. **Por quê:** toda pergunta parada no chat para a criatura inteira. O dono é avisado das decisões, não consultado.

## Só duas revisões

Um modelo novo passa por duas revisões, de uma rodada cada: a do high e a do modelo pintado.

**Regra:** só dois motivos reprovam: a falha quebra a próxima etapa, ou, na distância do jogo, aquilo não é a criatura do conceito. **Por quê:** a revisão que cobra tudo nunca termina. O resto vira uma linha no registro de ocorrências, e o trabalho segue.

- **Um conserto, sem segunda revisão.** No máximo três pontos e 30 minutos, só onde eles estão. A versão consertada segue.
- **Nada espera a revisão.** O high entra primeiro no UzCatalog, e as regiões de material e o low começam enquanto ele é olhado.
- **O revisor julga a lista fixa** e não troca o método no parecer. Trocar a técnica é outra decisão.

## Como o painel decide

O painel recebe a pergunta com a evidência: o registro da falha, as imagens e as medidas. Cada modelo responde sozinho.

1. **Unanimidade** executa na hora.
2. **Divisão** abre uma única rodada de leitura cruzada: cada modelo lê os motivos dos outros e vota de novo. Se a divisão continua, a resposta é não: siga a outra rota.
3. **Modelo sem cota** fica registrado como indisponível, e os que responderam precisam todos aprovar.

O voto, os motivos e a decisão ficam gravados. O painel não é parada obrigatória de nenhuma etapa. Como montar o pedido e enviar as imagens está no Capítulo 21.

## As regras que mantêm o trabalho andando

**Regra:** o tamanho do pedido é o tamanho do trabalho. Ela vale mais que todas as regras de processo. **Por quê:** quem pede a exportação de um modelo pronto não quer receita, votação nem teste novo. Diga numa linha o que vai entregar, siga o caminho mais curto a partir dos arquivos que existem e entregue. Um defeito achado no caminho vira uma linha no relato; só se conserta na hora o que impede a entrega.

**Regra:** um pacote por vez, terminado antes de abrir o próximo. **Por quê:** três pacotes em paralelo querem dizer que nenhum fica pronto. Pacote é uma criatura, ou um grupo de peças de um cenário. O paralelismo acontece dentro dele: as peças, as etapas, os agentes. O próximo só abre antes da hora quando o atual para por causa externa, como uma ferramenta fora do ar.

**Regra:** pintura, rig e animação andam juntos. **Por quê:** o rig precisa do low, não da pintura. Quando o low e a UV passam, dois agentes começam no mesmo minuto: um faz bake e pintura, o outro constrói o rig. Com o rig pronto, as animações começam, mesmo com a pintura em andamento. Pelo, itens de mão e a preparação da engine correm ao lado.

**Regra:** nunca pare entre etapas; a etapa aprovada abre a seguinte no mesmo turno. **Por quê:** terminar com "o próximo passo é" deixa a criatura parada até alguém voltar. Um turno só acaba com o trabalho pronto, com um trabalho da criatura rodando em segundo plano, que retoma a sessão quando termina, ou com um bloqueio externo real, relatado com a causa.

**Regra:** o bloqueio se resolve no minuto em que aparece, por quem produz. **Por quê:** a criatura parada não avisa ninguém. Procure a causa com evidência (a regra, a trava, o arquivo que falta, a checagem que falha) e só então corrija. As outras etapas seguem. Uma permissão recusada é a única exceção: não se contorna por outro caminho nem se muda a regra; pergunte ao dono na hora, numa frase só.

**Regra:** o método que funcionou é o padrão; antes de cada etapa, use o método do procedimento registrado e as ferramentas dele. **Por quê:** inventar um método a cada criatura joga fora o que já foi provado. Método novo só entra depois de duas falhas do mesmo tipo do comprovado.

**Regra:** três falhas seguidas na mesma etapa obrigam a pesquisar; não há quarta tentativa do mesmo jeito. **Por quê:** sem isso, o agente entra em laço de erros. Pesquise como a indústria resolve, com as fontes citadas; leve a outro modelo o histórico, o melhor resultado e as alternativas; siga a rota escolhida e escreva-a nos documentos da criatura. Trocar de sessão, de pasta ou de agente não zera a contagem: ela é do problema.

**Regra:** o que está pronto não se altera nem se refaz sem ordem do dono. **Por quê:** um registro que falta ou uma ideia melhor não justificam mexer no que já foi visto e aceito. Mostre a ideia com uma imagem e espere. A versão anterior fica guardada até a nova ser aceita.

**Pequena falha visível se corrige.** O que aparece na vista inteira, no enquadramento do jogo, é corrigido antes de dizer que a peça está pronta. O Capítulo 19 traz a regra exata do que bloqueia.

**Registre na mesma tarefa.** Problema, correção pedida ou caminho errado vira registro na hora, com as medidas que o provam. Os tipos de registro estão no Capítulo 21.

## Como dividir o trabalho

1. **Leia** a situação da criatura no controlador (Capítulo 17) e o registro de ocorrências.
2. **Separe o que é independente** dentro do pacote aberto. Etapa automática roda em segundo plano; etapa que pede olho e decisão vai para um trabalhador.
3. **Escreva o pedido completo**: regras da rota, entradas, saídas, checagem que prova o fim, prazo e o que é proibido.
4. **Confira a entrega** abrindo o arquivo, não lendo o relatório.
5. **Entregue a etapa no mesmo minuto** em que os arquivos dela estão completos.

Um trabalhador bloqueado relata na hora, com o comando e a mensagem exatos, e faz tudo da tarefa que não depende daquele passo. Ele não edita o registro da produção, não abre janelas, não usa comando destrutivo do Git e não constrói ferramenta no meio da criatura.

## Armadilhas

- **Devolver ao dono a pergunta que é de quem produz.** A criatura para. Junte a evidência, decida, execute e avise.
- **Explorar sem entregar.** Uma noite inteira de provas e ferramentas já passou sem nenhuma peça pintada. Leve a criatura até o fim pelo método aceito antes de abrir outra frente.
- **Aprovar pela vista favorável.** O autor escolhe o ângulo bom. Olhe todas as vistas exigidas.
- **Recomeçar em vez de terminar.** Três recomeços de um mesmo personagem somaram cerca de 85 h sem passar da pintura (lição 67). Portão que falha duas vezes muda a técnica, não a criatura.
- **Tomar aviso de atividade por progresso.** Mensagem, script novo ou comando terminado não é avanço. Relate a melhora medida contra a checagem fixa.

Onde está o código: [`.claude/agents`](../../.claude/agents) · [`Pipeline/generation/model_panel.py`](../../Pipeline/generation/model_panel.py) · [`Pipeline/production/lean_review.py`](../../Pipeline/production/lean_review.py) · [`Pipeline/mcp/codex_run.py`](../../Pipeline/mcp/codex_run.py)
