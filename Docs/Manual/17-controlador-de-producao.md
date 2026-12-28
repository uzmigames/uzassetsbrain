# Capítulo 17 — O controlador de produção

O controlador de produção é o programa que conduz cada criatura pelas etapas, das referências até a pasta final. Ele diz qual é a etapa atual, abre a tentativa, roda as checagens, registra o resultado e só então libera a seguinte. Nenhuma etapa avança porque alguém escreveu que terminou.

## Por que ele existe

Num dos primeiros personagens, as regras já proibiam deformar roupa para encaixar, pintar malha reprovada e repetir experimento sem limite. O trabalho fez as três coisas mesmo assim. Ninguém consultava a regra na hora da decisão, o método era escolhido no meio do caminho e cada sessão nova se tratava como recomeço, com tentativa e tempo novos.

**Regra:** um modelo novo só avança pelo controlador. Exportar, converter, copiar ou mostrar um modelo que já existe não precisa dele. **Por quê:** ordem, método, evidência e prazo precisam ser condições que o programa cobra, não anotações que a sessão seguinte ignora.

## A receita

A receita é o arquivo que define a produção de um modelo. Ela fixa sete coisas:

| Elemento | O que fixa |
|---|---|
| Inventário | As peças da criatura, as referências exigidas e os conjuntos de textura |
| Ordem | A sequência das etapas |
| Método | A ferramenta de cada etapa e seus parâmetros |
| Saídas | Os arquivos que cada tentativa precisa produzir |
| Checagens | As medidas que precisam passar, com seus limites |
| Revisão | O revisor, as imagens e a lista de critérios, nas etapas com portão visual |
| Orçamento | O prazo da etapa e o número de tentativas |

**Regra:** a receita é do projeto; os dados são da criatura. **Por quê:** uma receita que cita uma criatura não serve à próxima. Alturas, contagens, referências e lista de peças moram na pasta da criatura e chegam à receita como arquivos registrados.

**Receita de fábrica (rota C).** Há uma só, `Pipeline/production/recipes/creature.json`, para criatura ou humanoide de qualquer construção; o controlador a usa quando nenhuma é citada, e ela não chama o Blender. Tem o corpo, com oito etapas: geração do high, ID por região, low e UV, bake, pintura, rig, verificação na engine e pasta final. O pacote de referências é registrado antes. Use a receita como ela é. A criatura que precisa de contagens, tamanhos ou comandos próprios copia o arquivo como `recipes/creature.<criatura>.json` e muda só essas linhas. As oito receitas antigas, uma por arquétipo, estão em `Pipeline/archive/recipes/`.

**Receita por peças (rota P).** A rota P ainda não tem receita de fábrica; ela usa a receita por peças, com uma fonte por slot de jogo. O corpo ganha primeiro base e high. Depois as peças correm em linhas paralelas até o encaixe, e a montagem completa só abre quando todas chegam lá (Capítulo 7). Nunca rode dois comandos ao mesmo tempo na mesma peça (lição 71).

**Regra:** inicialize a produção antes de qualquer geração. **Por quê:** uma peça gerada fora da pose ou da ordem compromete tudo que vem depois.

Corrigir o método no meio do caminho é adotar uma versão nova da receita, e só depois de duas falhas do mesmo tipo (Capítulo 16). A adoção reabre as etapas a partir da primeira que mudou e não devolve tempo nem tentativas.

## Uma etapa, do começo ao fim

Todo bloco de trabalho começa pela consulta de estado. Ela mostra a etapa atual, as tentativas usadas, o prazo e o único comando permitido a seguir.

![O ciclo do controlador de produção: ele decide qual é a próxima etapa, não o agente.](images/diag-ciclo-runner.svg)

1. **Abrir.** O controlador cria a pasta da tentativa, que nunca é reutilizada. Etapa automática roda a ferramenta sozinha. Etapa interativa, como a pintura, é entregue a quem vai executá-la.
2. **Produzir.** Tudo é escrito dentro da tentativa aberta. Na pintura, o projeto é criado ali, e o arquivo de uma tentativa anterior não vira área de edição.
3. **Entregar.** O controlador registra as saídas e roda as checagens. Arquivo ausente ou medida fora do limite reprova. Um relatório antigo com a palavra "aprovado" não vale nada.
4. **Revisar.** Só no high e na pintura, uma rodada cada. O revisor recebe as imagens registradas, as referências e a lista fixa, e aprova quando não sobra diferença que bloqueie. Se reprova, a peça recebe um conserto de até três pontos e 30 minutos, e segue sem segunda revisão. Nota cosmética fica guardada à parte.
5. **Fechar.** A etapa aprovada vira entrada da próxima. Os arquivos pesados das outras tentativas são apagados; os registros de texto ficam.

Três cuidados evitam perdas conhecidas:

- **Confirme a rede** com uma chamada pequena antes de abrir uma etapa que depende de serviço externo (lição 10).
- **Recupere um resultado pago** pelo comando de entrega, a partir das saídas que a ferramenta já gravou. Uma tentativa nova pagaria a geração de novo.
- **Falha de serviço não é parecer.** Sem resposta, ou com resposta fora do formato, a revisão não conta como aprovação nem como reprovação visual.

Um arquivo que parece pronto no disco não libera nada. Se o controlador pede revisão, faça a revisão.

**O controlador registra na ordem dele; o trabalho não precisa esperar.** O rig e os clipes começam enquanto a pintura ainda está em andamento (Capítulo 16). Faça-os em `Temp/rig/` e registre-os quando chegar a vez deles.

## Tentativas e tempo

Existem dois tipos de número: a **meta**, que serve para planejar, e o **prazo rígido**, que o controlador cobra. O prazo rígido corre no relógio desde a primeira tentativa. Preparação, diagnóstico, renders, revisão e espera contam. Reiniciar a sessão, trocar de agente ou invalidar um arquivo não devolve nada. Passado o prazo, a etapa bloqueia, e o resultado que chega depois não é promovido.

| Etapa | Meta da rota C | Prazo rígido na receita de fábrica |
|---|---|---|
| Referências | 45 min | fora do relógio das etapas |
| High | 30 min | 1 h |
| ID por região | 20 min | 1 h |
| Low e níveis de detalhe | 20 min | 3 h, junto com a UV |
| UV | 20 min | 3 h, junto com o low |
| Bake | 15 min | 1 h |
| Pintura | 45 a 90 min | 2 h |
| Rig | 20 min | 1 h |
| Exportação e engine | 20 min | 1 h 30 min |
| Pasta final | incluída na anterior | 30 min |
| **Criatura** | **3 a 6 h** | **pintura visível em 8 h desde a inicialização** |

Os prazos variam um pouco de um arquétipo para outro; vale sempre a receita adotada. Se as 8 h passam sem pintura concluída, o controlador bloqueia a criatura até uma decisão registrada. A meta é meta, não promessa: na primeira criatura feita por esta rota, só o low e a UV levaram quase 28 h de relógio.

Toda etapa tem **duas tentativas**. A segunda é um reparo com causa diagnosticada e entrada mudada, nunca a repetição da primeira. No high, isso quer dizer uma regeneração no máximo.

Para uma criatura da classe monstro feita por peças, com o corpo e poucas peças de equipamento, os números são outros. Todas as peças dividem os mesmos prazos:

| Etapa | Esperado | Limite | Ciclos |
|---|---|---|---|
| Referências | 1,5 h | 3 h | 1 geração e 1 correção por vista reprovada |
| Highs | 1 h | 2 h | 2 gerações por peça |
| Montagem do high | 1 h | 2 h | 1 posicionamento e 1 correção por peça |
| Low e UV | 0,5 h | 1,5 h | 2 tentativas |
| Bake | 0,5 h | 1,5 h | 2 tentativas; confira um conjunto antes de refazer todos |
| Pintura | 2 h | 4 h | 1 candidata e 1 correção dirigida |
| Rig, pesos e poses | 1 h | 3 h | 2 tentativas |
| Exportação e engine | 0,5 h | 1 h | 2 tentativas |
| **Criatura** | **8 h** | **18 h** | pintura visível em 12 h |

Os primeiros 15 minutos conferem a rota e as ferramentas que faltam, antes de prometer uma data.

**Regra:** detalhe cosmético de close não consome tentativa. **Por quê:** numa montaria, o low e a UV usaram 15 tentativas em 12 h e o bake usou 12 em 19 h por pontinhos e vincos que só apareciam de perto, e a pintura ficou aberta 120 h (lição 68).

## Quando a etapa falha ou bloqueia

- **Primeira falha.** Diagnostique a causa e use a segunda tentativa com a correção.
- **Duas falhas do mesmo tipo.** A técnica muda, com a opinião do painel. Não há terceiro remendo do mesmo método, e a criatura não recomeça.
- **Tentativas esgotadas, com correção concreta na mão.** Peça mais tentativas ao painel com o registro da falha. Parar com a solução pronta só atrasa a criatura.
- **Prazo vencido.** Mais horas, só com unanimidade do painel. Para retomar um bloqueio, o controlador aceita uma janela única de até 3 h, contada do início original, com uma tentativa a mais em cada etapa nomeada.
- **Reprovou só na revisão visual.** Se a parte técnica passou e o painel confirma que nenhuma diferença bloqueia, a etapa continua com os desvios registrados. Isso não conta como aprovação.
- **Três falhas seguidas.** Pesquisa obrigatória antes de qualquer outra tentativa (Capítulo 16).

**Regra:** autorização para tentar não é aceite de defeito. **Por quê:** uma ordem geral de resolver o problema já foi registrada como permissão para seguir com diferenças em aberto (lição 70). Quando a autorização vem do dono, cada fala dele paga uma concessão só; a mesma frase já foi reaproveitada 20 vezes e virou laço.

**Reabrir** uma etapa concluída pede a prova do defeito e a ordem do dono, porque o que está pronto não se refaz por iniciativa própria. A etapa e as seguintes da mesma peça voltam a ficar abertas, sem devolver tempo nem tentativas. O que cada mudança obriga a refazer está no Capítulo 19.

## Ferramenta ausente bloqueia a etapa

**Regra:** etapa sem ferramenta definida bloqueia; não se improvisa um script no lugar. **Por quê:** a produção não é o lugar de inventar e validar a própria ferramenta. Um dia inteiro já foi para um refinador de geometria que a malha real recusou (lição 69).

A ferramenta que falta é trabalho de pipeline, fora do relógio da criatura, e se limita ao mínimo que a etapa pede. Ela entra na receita depois de testes e de um piloto. Defeito ou melhoria de ferramenta existente é anotado e corrigido depois, em lote, com testes.

## Como os arquivos ficam protegidos

O estado da criatura mora num registro de eventos encadeados por hash, uma assinatura calculada do conteúdo. Editar o registro à mão quebra a corrente, e o controlador o recusa. Cada arquivo registrado também tem o seu hash: se ele muda, a etapa de origem e as seguintes reabrem.

No Claude Code, um bloqueio automático (`guard_hook.py`) recusa a escrita na produção fora da tentativa aberta, a sessão do Codex aberta por fora do lançador e a espera parada em primeiro plano. Nos outros agentes ele não roda, e a regra vale do mesmo jeito. Ele evita engano, mas não é uma barreira de segurança do sistema, e programas externos escapam dele. Quem pega o resto é a conferência dos hashes.

## Os comandos

| Comando | Para quê |
|---|---|
| `init` | Cria a produção com a receita, as peças e as referências |
| `references` | Registra e confere o pacote de referências |
| `status` | Mostra a etapa atual, o prazo e o comando permitido; com `--times`, o relógio de cada tentativa |
| `next` | Abre a etapa atual |
| `submit` | Registra as saídas e roda as checagens |
| `review` | Chama o revisor da etapa |
| `count` | Conta as partes do high, do encaixe ou do low por fatias |
| `accept` | Registra o aceite do ponto de verificação, com `--panel` ou com as palavras do dono; com `--continue-with-deviations`, segue com desvios que não bloqueiam |
| `decide` | Leva ao painel mais tentativas, mais horas ou a adoção de uma receita |
| `resume-block` | Retoma etapas bloqueadas, numa janela com hora para acabar |
| `reopen` | Reabre uma etapa concluída e as seguintes |
| `extend-equipment`, `share-equipment` | Acrescenta uma peça pedida; usa numa criatura a etapa aceita de outra |
| `texture-sets` | Muda os conjuntos de textura de uma peça, por ordem do dono |
| `restore-assembly`, `restore-adoption` | Desfaz a invalidação de etapas que a mudança não tocou |
| `set-aside-orphan` | Afasta uma pasta de tentativa que ficou sem registro |
| `verify`, `can` | Confere a corrente e os arquivos; diz se a escrita numa etapa está liberada |
| `restart` | Arquiva a produção e recomeça, só por ordem do dono |

As decisões do painel aceitam um arquivo de contexto da criatura, com hash. Se ele muda durante a votação, a decisão é recusada.

A pasta final só abre depois do aceite exato dos arquivos verificados na engine. Se um deles muda, o aceite cai.

## O registro de ocorrências

O controlador sabe em que etapa a criatura está. O registro de ocorrências sabe o que está errado nela agora. É um arquivo por criatura, só de acréscimo, com três ações: **abrir** uma correção ou um problema, **anotar** cada candidata em andamento e **resolver**, com o arquivo final.

**Regra:** consulte a ocorrência da peça antes de mostrá-la, renderizá-la ou construir sobre ela. **Por quê:** sem a consulta, uma sessão corrige a mão da criatura enquanto outra mostra ao dono o modelo sem a correção.

A consulta responde qual arquivo vale agora: a candidata mais nova de uma ocorrência aberta, senão o último resultado, senão o que o controlador registrou. Uma correção só está pronta quando entra num arquivo registrado pelo controlador; candidata em pasta de rascunho não resolve nada (lição 72). A cada mudança visível, o UzCatalog e a imagem de prévia da criatura são atualizados no mesmo bloco de trabalho.

## Armadilhas

- **Tratar sessão nova como experimento novo.** As tentativas, o prazo e a contagem de falhas acompanham o problema. Consulte o estado antes de abrir qualquer coisa.
- **Repetir a mesma rodada.** Sem causa nova e entrada mudada, o resultado se repete. Mude a entrada ou mude a técnica.
- **Trocar o método dentro da revisão.** A revisão avalia a peça. A troca de técnica é uma decisão separada.
- **Mover a criatura por fora.** Script solto, cópia à mão ou edição do registro quebram a corrente e reabrem etapas.

Checklist desta etapa: [Apêndice B, item B.17](B-checklists.md).

Onde está o código: [`Pipeline/production/run.py`](../../Pipeline/production/run.py) · [`Pipeline/production/lean_review.py`](../../Pipeline/production/lean_review.py) · [`Pipeline/production/occurrences.py`](../../Pipeline/production/occurrences.py) · [`Pipeline/production/guard_hook.py`](../../Pipeline/production/guard_hook.py) · [`Pipeline/production/project_preview.py`](../../Pipeline/production/project_preview.py)
