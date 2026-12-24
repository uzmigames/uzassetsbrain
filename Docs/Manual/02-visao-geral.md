# Capítulo 2 — Visão geral: duas rotas, dez etapas, dois portões

A pipeline recebe um conceito e entrega uma criatura funcionando na engine. O caminho tem três decisões simples de entender: qual rota seguir, em que ordem as etapas acontecem e onde alguém precisa olhar antes de continuar. Este capítulo é o mapa; os capítulos 3 a 15 são o território.

## Escolha a rota antes de tudo

| Rota | Quando | Como se constrói |
|---|---|---|
| **C, criatura fechada** | Monstros e NPCs que nunca trocam equipamento no jogo. É o padrão. | Uma geração do personagem inteiro e uma malha só, do high até a engine |
| **P, equipamento de jogador** | Equipamento que o jogador veste | Um corpo-base comum já rigado; a roupa gerada uma vez sobre a pose dessa base e dividida por slot de jogo (elmo, corpo, calçado) |

**Regra:** no início de cada projeto, pergunte ao dono se o equipamento é separado do corpo ou se o modelo é uma peça só. **Por quê:** a resposta escolhe a rota inteira, e só ele sabe como o modelo será usado no jogo.

Três coisas são separadas em qualquer rota:

- **itens de mão:** armas, escudos, cajados, livros, lanternas;
- **selas e arreios** de montaria;
- **cabelo feito em cards ou groom** (tiras com textura de mecha, ou fios). Esse cabelo nunca entra no high. Só cabelo esculpido, fixo e estilizado pode vir na geração.

Uma criatura fechada com anatomia humana realista também parte de uma base, a MetaHuman (Capítulo 4).

**Estado da rota P.** O corpo-base dos jogadores é próprio, uma malha só para todas as raças e sexos, e não o MetaHuman. O padrão está em [`Docs/Player-Character-Guide.md`](../Player-Character-Guide.md) e ainda é um projeto, sem prova completa. Os exemplos de equipamento deste livro foram medidos sobre a base MetaHuman; o método de encaixe, pesos e divisão é o mesmo.

## O caminho da criatura fechada

![A rota C do conceito à pasta final, com os dois portões visuais e o que a rota P acrescenta.](images/diag-fluxo-pipeline.svg)

| Etapa | O que produz | Como se verifica | Tempo alvo | Capítulo |
|---|---|---|---|---|
| 1. Referências | A imagem canônica e as vistas da pose de descanso | Um revisor | 45 min | 3 |
| 2. High | O modelo denso, gerado de uma vez na qualidade máxima; os olhos conferidos e postos como esferas | **Portão G1** e contagens | 30 min | 5 |
| 3. ID por região | O high dividido por material | Olhar o ID iluminado | 20 min | 6 |
| 4. Low e LODs | A malha leve do jogo e seus níveis de detalhe | As mesmas contagens do high | 20 min | 8 |
| 5. UV | Cada objeto físico aberto e todos numa folha só | Medidas e a imagem da folha | 20 min | 9 |
| 6. Bake | O detalhe do high em mapas do low | Cobertura sem falhas | 15 min | 10 |
| 7. Pintura | BaseColor, Normal e ORM finais | **Um revisor**, sem luz e iluminada, no enquadramento do jogo | 45 a 90 min | 11 |
| 8. Rig | Esqueleto, pesos e poses de teste | Amplitude de movimento renderizada | 20 min | 13 |
| 9. Animação e engine | Os clipes, a física e a montagem na Unreal | **Portão G2** | 20 min | 14 e 15 |
| 10. Pasta final | Todos os arquivos de entrega | Lista de arquivos | | 15 |

A meta é de 3 a 6 horas por criatura. Ela não está provada: a primeira criatura de uma equipe leva mais. Os 20 minutos da etapa 9 são da exportação e da checagem na engine; o conjunto de animações tem o próprio trabalho.

**Um esboço vem antes do high.** Logo depois das referências, os volumes da criatura são montados por script em formas simples, no tamanho real e com cores chapadas tiradas do conceito (no máximo 15 minutos). Esse esboço, chamado **pré-high**, aparece no visualizador e é trocado pela versão mais nova de cada etapa. Ele não é revisado, não alimenta o high e nada espera por ele.

**Pintura, rig e animação andam juntos.** Quando o low e a UV passam, um trabalhador segue para o bake e a pintura, e outro monta o rig no mesmo low. Os clipes começam assim que o rig fica pronto, mesmo com a pintura em andamento.

O cabelo em cards ou groom entra depois do low e tem capítulo próprio (Capítulo 12).

## O que a rota P acrescenta

A rota P usa as mesmas etapas, com cinco diferenças:

1. **A base vem primeiro.** Renders do corpo-base (frente, costas, lados e esqueleto sobreposto) ditam a pose de todas as vistas (Capítulo 4).
2. **A roupa é gerada uma vez, vazia,** na pose da base. Uma peça que cobre muito as outras, como elmo ou capa, pode ter geração própria (Capítulo 5).
3. **O ID por região divide a roupa por slot:** elmo, roupa do corpo (ou calça e peito) e calçado (Capítulo 6).
4. **As peças são encaixadas na base** antes do low, só com posição, rotação e escala uniforme (Capítulo 7).
5. **Os pesos vêm da base,** por transferência, e cada slot guarda a própria fonte, o próprio pivô e as próprias texturas (Capítulos 13 e 15).

## Dois portões visuais, o resto em números

Um portão é o ponto em que alguém compara o resultado salvo com a referência antes de liberar a etapa seguinte. São dois:

- **G1, no high:** um revisor, na vista inteira, contra as referências, mais as contagens automáticas de dedos, chifres, tiras e apêndices.
- **G2, na engine:** as checagens automáticas e o olhar de quem produziu sobre o render na Unreal, no enquadramento do jogo, com a malha deformando nas poses de teste. O dono olha o piloto e depois uma amostra.

Entre os dois, o modelo pintado também passa por um revisor. São duas revisões por criatura, o high e a pintura, com uma rodada cada. As outras etapas têm checagens numéricas automáticas e uma olhada de quem produziu. Revisar tudo não melhora o resultado: com três revisores em toda etapa, 85% das rodadas reprovavam e o trabalho seguia mesmo assim.

O trabalho não fica parado esperando a revisão: as regiões de material e o low começam enquanto o high é revisado. Uma reprovação pede um conserto só, de no máximo três pontos e 30 minutos, e a versão consertada segue sem segunda revisão.

**O que bloqueia:** o defeito visível na vista inteira, no enquadramento do jogo, ou o que quebra uma etapa seguinte. Detalhe cosmético que só aparece em close é anotado e não segura a criatura.

O Capítulo 19 traz a tabela completa das verificações.

## Quando algo falha

**Regra:** corrija a falha na etapa que a produziu. **Por quê:** pintura, luz ou equipamento por cima não tornam boa uma construção defeituosa.

Mudar a forma ou a UV reabre tudo o que vem depois. Uma aprovação antiga não vale para um arquivo modificado. E a insistência tem limite:

- **Duas falhas do mesmo tipo** mudam a técnica, por decisão do painel de modelos. Não há terceiro remendo do mesmo método.
- **Três falhas seguidas** obrigam a pesquisar como a indústria resolve e a comparar alternativas antes de tentar de novo.
- **Recomeçar a criatura** não é resposta. Três recomeços do mesmo personagem custaram mais do que teria custado terminar qualquer um deles.

Quem decide cada coisa está no Capítulo 16. O programa que aplica a sequência, o controlador de produção, está no Capítulo 17.

## Armadilhas

- **Começar pela geração, sem escolher a rota.** Um monstro gerado em peças vira uma montagem que ninguém pediu. Faça a pergunta da separação antes das referências.
- **Aprovar pelos números.** Uma UV com todas as medidas certas pode estar picada em centenas de ilhas. Olhe a imagem.
- **Consertar na etapa errada.** Uma borda de material ruim na pintura quase sempre é um rótulo errado no high (Capítulo 6).
- **Polir close enquanto a criatura não existe.** Leve a criatura inteira até a engine; o que o jogador vê decide o que merece mais trabalho.

Antes de começar: [Apêndice B, item B.2](B-checklists.md).

Onde está o código: [`Docs/Production-Spec.md`](../../Docs/Production-Spec.md) · [`Pipeline/production/run.py`](../../Pipeline/production/run.py)
