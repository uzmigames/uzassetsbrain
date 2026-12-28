# Capítulo 8 — Low poly: retopologia e orçamento

O low poly é a malha leve que vai para o jogo. Esta etapa reconstrói o high (o modelo denso, fonte do detalhe) com menos triângulos, sem perder a construção. Ela existe porque o high tem milhões de triângulos e a engine precisa de uma malha dentro de um orçamento, com a mesma silhueta.

| Ficha da etapa | |
|---|---|
| Entra | High aceito no G1, com material e região em cada face (Capítulos 5 e 6); com peças separadas, a montagem aceita (Capítulo 7) |
| Sai | Low no maior nível de detalhe, com material e região em cada face, para a UV (Capítulo 9) |
| Rota C (criatura fechada) | Uma malha só, a criatura inteira |
| Rota P (equipamento) | Um low por slot de jogo, com o método do tipo de peça |
| Verificação | Contagens iguais no high e no low, distância medida nas duas direções, orçamento da classe, olhar de quem produz |
| Tempo | 20 minutos, com os LODs |

## O que o low precisa preservar

A geometria do low define a silhueta, os volumes, as aberturas, a espessura e as superfícies que vão deformar. O high fornece o detalhe fino, que chega ao low como textura.

O normal map é a textura que simula relevo na iluminação. Ele não cria uma lapela removida, não reabre um furo fechado, não separa dedos fundidos e não devolve espessura a camadas coladas.

**Regra:** o low com o normal map aplicado deve ser idêntico ou muito próximo do high, sob a mesma câmera e a mesma luz. **Por quê:** é o low que aparece no jogo, e a textura não recupera a construção que a redução apagou.

Orçamento e fidelidade andam juntos. Uma malha pequena que perdeu suporte, camadas ou aberturas está reprovada, mesmo com a contagem certa de triângulos.

## Conte a construção no high e no low

**Regra:** conte as partes no high e de novo no low: dedos das mãos e dos pés, chifres, tiras. Uma contagem que cai reprova o low. **Por quê:** a redução cola partes vizinhas, e uma silhueta fundida não volta com textura.

O número certo vem do contrato da criatura. Mão humana tem cinco dedos, a não ser que o contrato diga outra coisa; numa criatura, vale o desenho dela.

A contagem é automática. A ferramenta corta a malha em 14 alturas, de 3% a 90% da altura total, e conta as seções separadas em cada corte. Seções com menos de 3 mm de perímetro são migalhas e não entram. Se um corte do low tem menos seções que o do high, a etapa falha.

Num cavaleiro estilizado, uma reconstrução com células de 3 mm perdeu seções em duas dessas alturas. Num quadrúpede com tentáculos, a primeira redução falhou em 2 das 14. A correção foi localizada, como mostra a seção sobre a criatura inteira.

## Orçamento por classe e LODs

LOD significa nível de detalhe: versões da malha para distâncias diferentes. O LOD0 é o mais detalhado e o que esta etapa entrega. O limite de triângulos vale para o low; o high nunca economiza.

| Classe | Conjuntos de textura | Textura mestre / entrega | Triângulos no LOD0 | LODs |
|---|---|---|---|---|
| Criatura pequena, até 2 m | 1 | 4K / 2K | 20 mil a 60 mil | 3 a 4 |
| Média, de 2 a 4 m | 1 | 4K / 2K a 4K | 40 mil a 120 mil | 4 |
| Grande, acima de 4 m | 1 | 4K / 4K | 75 mil a 200 mil | 4 |
| Conjunto de equipamento | 1 | 4K / 2K | 15 mil a 35 mil | 3 |
| Item de mão | 1 | 4K / 1K a 2K | 2 mil a 15 mil | 3 |

Um segundo conjunto só existe para um material de comportamento diferente, como o cabelo com transparência ou os olhos.

A classe entra no contrato antes da geração. Se chegar à contagem exige apagar construção, a peça falha: registre o conflito em vez de aumentar o teto por conta própria ou aceitar a perda.

Os LODs seguintes saem da simplificação do LOD0, com as costuras da UV protegidas. A simplificação pode virar ou sobrepor ilhas da UV e ainda assim terminar sem erro. Por isso cada nível passa de novo pelas checagens de UV e de geometria, e a troca de um nível para outro é olhada no enquadramento do jogo.

Há um limite prático. Num low de 42.712 triângulos, o LOD1 com metade dos triângulos (21.348) passou em tudo usando a mesma UV. Abaixo de 26% a 28% do LOD0, a UV original não se sustentou. Os níveis mais baixos pedem UV e bake próprios, e essa rota ainda não foi provada numa entrega.

## Escolha o método pelo tipo de peça

Antes de reduzir, identifique as partes rígidas, as superfícies finas, as camadas sobrepostas e as regiões que vão deformar. Trabalhe sempre em cópias.

| Tipo de peça | Método | Por quê |
|---|---|---|
| Criatura inteira | Simplificação do próprio high, com as contagens protegidas | Mantém aberturas e partes finas que uma grade fundiria |
| Orgânico com ruído na superfície | Reconstrução volumétrica, suavização, redução e reprojeção | Remove o ruído antes de reduzir |
| Peça rígida simples | Redução de faces com limpeza e reprojeção | Funciona quando o contorno sobrevive |
| Cinto, fivela, tiras | Reconstrução medida no high | Recupera a separação que a redução apaga |
| Roupa gerada em camadas | Simplificação da superfície inteira, densa o bastante para separar as camadas | Nada escondido é cortado, nada se cruza |
| Roupa que precisa de loops de deformação | Retopologia manual ou assistida | Dá controle sobre camadas, espessura e dobras das juntas |

Cada face do low recebe o material e a região da face do high voltada para ela. É isso que mantém as bordas de material no lugar certo na UV e na pintura.

## Criatura inteira: simplifique o próprio high

A malha da criatura fechada desce direto do high aceito, sem passar por uma grade e sem fechar aberturas. Os passos:

1. **Leve os nomes junto.** As faces carregam a região e a parte física a que pertencem (perna, tentáculo, placa).
2. **Simplifique até o orçamento.** Reduza o high inteiro de uma vez, com os vértices do low assentados na superfície dele.
3. **Conte.** Compare as seções nas 14 alturas.
4. **Proteja e repita.** Onde uma seção sumiu ou duas se juntaram, marque os vértices do high naquele ponto como protegidos e simplifique de novo.
5. **Meça a distância** entre as duas malhas, nas duas direções.

No quadrúpede com tentáculos, o low ficou com 120.000 triângulos. A primeira passada falhou em 2 das 14 alturas; com peso extra em 2.006 vértices do high, a segunda não falhou em nenhuma. A distância do high ao low ficou em 0,49 mm para 95% das amostras e 1,49 mm no máximo.

As aberturas atrás dos tendões dos tentáculos foram mantidas, porque são anatomia. Elas complicam a UV, e o Capítulo 9 mostra como tratá-las. Não feche um buraco verdadeiro para facilitar a etapa seguinte.

Uma montaria seguiu o mesmo caminho: simplificação do high com os vértices projetados de volta na superfície dele, em 80 mil triângulos.

## Orgânico com ruído: reconstrução volumétrica

Quando o high traz pregas e espetos que não existem na referência, a simplificação direta os preserva. Num corpo de esqueleto, esse ruído fazia o desdobramento da UV dobrar sobre si mesmo. A rota nesse caso tem quatro passos:

1. **Reconstrução volumétrica:** refaz a superfície numa grade 3D e apaga o ruído menor que a célula.
2. **Suavização:** elimina as irregularidades restantes.
3. **Redução de faces:** diminui a geometria.
4. **Reprojeção:** aproxima o low da superfície do high.

Aquele corpo usou células de 1,2 mm e ficou com 22 mil triângulos; um livro usou 1,5 mm. São valores comprovados nesses casos, não parâmetros obrigatórios.

O risco é o inverso do ruído: a grade funde espaços menores que a célula. Dentes, juntas dos dedos, camadas finas e tecido sofrem primeiro. Num capuz com folhas de 2 mm, a reconstrução cruzou as bordas e soltou fragmentos das franjas. Inspecione essas regiões em close e não chame de geometria escondida um erro que aparece.

## Peças rígidas e construídas

A redução de faces serve à peça rígida simples quando a forma sobrevive. Confira o contorno, as bordas, os suportes, os furos e as superfícies internas. A limpeza corrige defeito real; não apague partes difíceis só para chegar à contagem.

**Regra:** cinto, fivela, tiras e peças parecidas se medem no high e se reconstroem; não se reduz o sólido fundido. **Por quê:** a redução transforma uma fivela coerente em fragmentos triangulados e não recupera a separação das partes.

Num cinto de couro, a ferramenta mediu a faixa, os furos, a ponta sobreposta, o passador e a fivela como partes distintas, e o resultado ficou com 2.652 triângulos. O que conferir numa peça assim:

- os furos atravessam de verdade;
- a fivela acompanha a inclinação medida no high;
- a ponta da tira inclui a face de baixo, elevada;
- as bordas foram medidas por seção, não deduzidas do contorno externo.

**Simetria.** Quando a geração produz uma metade boa e outra torta, corte no plano de simetria e espelhe a metade boa. O plano deve ficar onde a superfície é tangente a ele; fora desse ponto, a emenda forma quina. Confira a emenda em close.

## Roupa em camadas: a superfície inteira, densa o bastante

**Regra:** em roupa gerada, simplifique a superfície inteira do high, sem cortar o que não aparece e com densidade suficiente para as camadas não se cruzarem. **Por quê:** o tecido em camadas mostra o interior por fendas e aberturas, e onde a redução cruza camadas o bake projeta o detalhe errado.

1. **Low:** simplificação da superfície inteira. Sem reconstrução volumétrica, sem passes de desembaraçar, sem corte de camada escondida.
2. **Densidade:** um robe em camadas ficou com 60 mil triângulos para 7,8 m² de superfície. Com 22 mil, as camadas se cruzaram em 1.219 pares.
3. **Materiais:** um por camada do ID do high.

Os 60 mil triângulos do robe passam do teto de um conjunto de equipamento na tabela acima. Num equipamento de jogador, esse conflito entre camadas e orçamento precisa ser registrado e decidido antes da UV.

Cortar camadas escondidas parece economia, mas abre frestas. Uma face que só aparece por uma fenda conta como escondida e some. No robe, isso deixou rasgos escuros na túnica, nas lapelas e nas mangas.

O contrário também falha. Uma casca radial única de 8.139 triângulos passou nas verificações de UV de uma túnica, mas tinha perdido a lapela, o forro, o babado e a abertura. A reconstrução com a superfície completa, em 11 mil triângulos, passou na comparação com o high.

Duas observações sobre roupa:

- Exibir as duas faces de uma superfície não cria espessura nem forro. Inspecione o interior e as bordas.
- Fidelidade parada e deformação são provas distintas. A roupa que se move ainda precisa das poses de amplitude do Capítulo 13.

### Roupa de parede dupla

Uma peça gerada sem camadas de verdade, só com duas paredes a poucos milímetros uma da outra, pode se cruzar ao ser reduzida. Um teste extraiu a casca visível antes da redução:

1. Pré-reduza uma cópia para cerca de 300 mil faces.
2. Mantenha as faces vistas de fora, testando raios em 96 direções, e o interior visível pelas aberturas.
3. Remova fragmentos menores que 50 cm² e reduza ao orçamento.
4. Oriente os componentes para fora do corpo.

As falhas de oclusão no bake caíram de cerca de 40% para 0,03% a 0,1%. A técnica não virou procedimento aprovado e não serve para roupa em camadas, pelo motivo das frestas.

## Verifique antes da UV

Olhe o low em material neutro ao lado do high: frente, costas, lados e três quartos, mais closes e a distância de jogo. Um enquadramento de corpo inteiro não basta para julgar uma fivela. Confira também as auto-interseções, isto é, triângulos do próprio low que se atravessam.

Depois meça a distância entre as superfícies e registre:

- **p50:** a distância abaixo da qual fica metade das amostras.
- **p95 e p99:** as distâncias abaixo das quais ficam 95% e 99% das amostras.
- **Máximo:** a maior distância observada.

Meça nas duas direções. Do low ao high, você vê se a superfície reduzida está no lugar. Do high ao low, você descobre o que sumiu: um low pode ficar perto do high e mesmo assim omitir um suporte inteiro. Na criatura fechada, o portão reprova um p95 acima de 5 mm em qualquer direção. Esse limite é folgado, e uma boa redução fica muito abaixo: num chapéu de feltro, o p50 foi de 0,18 mm, o p99 de 0,69 mm e o máximo de 2,0 mm.

A melhora da mediana não compensa a piora do p99, do máximo ou de uma região. E a medida só prova fidelidade ao high; se o high mudou, compare a região com a referência também.

Numa peça com construção delicada, use ainda a checagem de preservação. Ela lê um arquivo que declara fontes, características obrigatórias e tolerâncias, e roda sem alterar a geometria.

**Regra:** as tolerâncias ficam congeladas durante a avaliação, e uma falha medida bloqueia o avanço. **Por quê:** ajustar o limite para acomodar um defeito invalida a comparação.

Resultado ausente ou com erro também não é aprovação.

## Verifique de novo depois do bake

O bake (Capítulo 10) transfere o relevo do high para o low. Compare então o low com normal map contra o high, em material neutro, com a mesma câmera e a mesma luz, em todas as vistas. Uma camada, um volume ou uma abertura ausente reprova o low, não o bake. Corrija a causa e repita a comparação antes de pintar.

Uma mudança no low depois da UV invalida a UV, o bake e as máscaras.

## Armadilhas

- **UV limpa sobre um low que perdeu construção.** A UV não valida forma. Confira camadas, aberturas e contagens antes de abrir cortes.
- **Fivela que virou caco.** Um sólido fundido foi reduzido. Meça o high e reconstrua as partes.
- **Dedos em mitene no low.** A redução colou o que era separado no high. Proteja os vértices entre os dedos e simplifique de novo; não tente resolver no normal map.
- **Distância ótima e um suporte faltando.** A medida foi só do low ao high. Meça as duas direções e veja p99, máximo e as regiões vizinhas.
- **Parâmetro copiado de outra peça.** Tamanho de célula e contagem dependem da escala e da espessura. Aproveite o método e verifique o número de novo.

Checklist desta etapa: [Apêndice B, item B.8](B-checklists.md).

Onde está o código: [`Pipeline/archive/blender/retopology/region_low_uv_stage.py`](../../Pipeline/archive/blender/retopology/region_low_uv_stage.py) · [`Pipeline/archive/blender/retopology/retopo_voxel_low.py`](../../Pipeline/archive/blender/retopology/retopo_voxel_low.py) · [`Pipeline/archive/blender/retopology/part_low_uv_blender.py`](../../Pipeline/archive/blender/retopology/part_low_uv_blender.py) · [`Pipeline/creature/simplify.py`](../../Pipeline/creature/simplify.py) · [`Pipeline/creature/check_low.py`](../../Pipeline/creature/check_low.py) · [`Pipeline/archive/blender/retopology/belt_low_parametric.py`](../../Pipeline/archive/blender/retopology/belt_low_parametric.py) · [`Pipeline/retopology/strap_band_builder.py`](../../Pipeline/retopology/strap_band_builder.py) · [`Pipeline/archive/blender/qa/construction_counts_blender.py`](../../Pipeline/archive/blender/qa/construction_counts_blender.py) · [`Pipeline/archive/blender/qa/gate_preservation.py`](../../Pipeline/archive/blender/qa/gate_preservation.py)
