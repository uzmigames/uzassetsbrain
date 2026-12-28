# Capítulo 6 — Materiais por região: o ID no high

O ID é o mapa que diz de que material é cada parte da superfície, com uma cor chapada por material. Ele nasce no high (o modelo denso que serve de fonte de detalhe), passa pelo bake (a transferência do detalhe para as texturas do modelo leve) e vira as máscaras da pintura. Uma borda de material que sai errada daqui chega igual até a engine.

| Ficha da etapa | |
|---|---|
| Entra | O high aprovado no G1, o portão visual do high (Capítulo 5), e as referências (Capítulo 3) |
| Sai | O high rotulado, com um material por face, a legenda de cores e o mapa de regiões, para o low (Capítulo 8), a UV (Capítulo 9), o bake (Capítulo 10) e a pintura (Capítulo 11) |
| Rota C (criatura fechada) | Um rotulado só, do personagem inteiro |
| Rota P (equipamento) | Igual, sobre o high da roupa; a divisão por slot de jogo também sai destas regiões |
| Verificação | Olhar de quem produz no ID iluminado, contra a referência, e os portões R1 e R2 |
| Tempo | 20 min |

## Por que o ID nasce no high

O high tem o relevo real. O friso, o rebite e a tira terminam numa dobra da malha, e a borda do material pode seguir essa dobra. Os outros lugares onde alguém tentaria rotular não têm essa informação:

- **No low.** A redução da malha funde camadas, e um mesmo triângulo pode cruzar tecido, couro e metal. Num cavaleiro estilizado, 6.926 dos 42.712 triângulos do low (16,2%) caem sobre mais de um rótulo do high.
- **Na folha de UV.** A folha só vê pixels. Ela não sabe onde o friso termina em 3D.
- **Na imagem de referência.** Uma projeção frontal erra laterais, espessuras e cavidades.

**Regra:** a pintura separa os materiais pelo ID do high; a referência e a textura gerada dão só valores de cor. **Por quê:** uma imagem projetada não acompanha a construção, e a borda do material passa a seguir o erro da imagem.

## Escreva o contrato de features

Feature é cada elemento de construção que a referência mostra. Antes de rotular, escreva a lista: frisos, tiras, rebites, punhos, golas, fivelas, solas, grafismos do rosto e pares esquerdo/direito. Para cada item, registre:

1. o material;
2. as faces do high que o sustentam;
3. o veredito "geometria ausente" ou "geometria oculta", quando o high não tem aquele elemento.

O contrato muda a revisão. Em vez de perguntar se o ID parece certo, você confere item por item. Ele também mostra cedo o que o high não tem, antes que alguém tente resolver a falta com tinta.

## Pinte as vistas de ID

Renderize o high em clay, um material cinza neutro, de frente, costas, esquerda, direita e três quartos. Sobre cada render, gere a vista de ID: a mesma silhueta, fundo preto e cada material numa cor chapada. Uma legenda diz qual cor é qual material.

Uma legenda típica, para uma roupa de corpo em camadas:

| Cor | Camada |
|---|---|
| Vermelho | Manto externo: ombros, mangas, corpo e barra |
| Azul | Túnica interna |
| Amarelo | Camisa no pescoço e na frente |
| Verde | Cinto de couro |
| Laranja | Fivela de metal |
| Magenta | Gola de metal |
| Ciano | Pingente e seu cordão |

Uma criatura usa a mesma lógica com outros materiais, por exemplo carapaça, pele, músculo e osso. O cabelo só entra na legenda quando é esculpido e fixo; cards e groom são feitos depois (Capítulo 12).

**Regra:** a vista de ID mantém a silhueta exata da vista de origem, sai de uma geração com no máximo uma correção, e a legenda é gravada junto. **Por quê:** se a silhueta muda, as cores caem sobre a geometria errada.

A vista pintada sobre o render do próprio high projeta exatamente. Uma vista editada a partir da imagem de referência precisa antes ser alinhada à silhueta do high, só com escala uniforme e deslocamento.

## Divida o high pelas dobras

Região é um trecho contínuo da superfície cercado por dobras. O rotulador, a ferramenta desta etapa, junta faces vizinhas com normais parecidas (a normal é a direção para onde a face aponta) e para nos sulcos. A receita atual aceita até 25° de desvio dentro da região e trata como sulco a face cujas dobras côncavas somam mais de 60°. No high do mesmo cavaleiro, isso deu 27.917 regiões sobre 1.075.894 faces.

Confira a divisão antes de dar materiais. Pinte cada região com uma cor aleatória e veja se o friso, a placa e o rebite ficaram separados.

**Regra:** a dobra é uma barreira, e nenhuma atualização de rótulo a atravessa. Isso vale para suavização, preenchimento de faces sem cor e limpeza de pontinhos. **Por quê:** é assim que os contornos se perdem: numa peça, a ferramenta montou as regiões pelas dobras e depois suavizou os rótulos pelos vizinhos, desfazendo as barreiras.

A medição daquele caso serve de diagnóstico para qualquer peça. Havia 33.868 arestas de fronteira entre materiais, e 18,6% do comprimento delas passava por arestas quase planas, com menos de 5° entre as faces. Fronteira em área plana é sinal de borda sem construção por baixo. Depois da correção, a fração caiu para 7,7%.

## A construção decide, o voto só propõe

Cada face do high recebe a cor que as vistas mostram nela. A região inteira recebe então o material da maioria. Esse voto absorve a imprecisão das vistas: elas ajudam a dizer qual é o material, nunca onde fica a borda.

O voto é uma proposta. Compare cada região com o contrato de features e com a referência:

- **Material errado na região inteira.** Corrija a vista de ID e rode o rotulador de novo.
- **Dois materiais na mesma região.** A divisão falhou ali. Separe as faces com uma lista explícita, como na seção seguinte.
- **Material que a referência não mostra.** Prevalece a construção confirmada na referência, não a cor da vista.

### Rotular sem vista confiável

Tecido sobre couro, tiras e estruturas metálicas às vezes não se separam nas vistas. Nesses casos, rotule pela geometria do high: lance um raio contra a normal até a próxima superfície, meça a espessura em faixas, combine com a limpeza entre vértices vizinhos e grave o rótulo no próprio high.

Numa lanterna, classificar por caixas de posição no low falhou, porque um mesmo triângulo atravessava tecido, amarração e poste. Medir a espessura no high resolveu. Os valores de corte daquela peça não são regra universal, e uma mudança de forma exige nova medição: faixas herdadas de uma versão anterior já fizeram a madeira receber ferro.

## Trate feições finas com listas de faces

Feição fina é a que tem menos de 8 px de largura na textura de 4K (4096 pixels de lado): friso, rebite, fivela, contorno do olho. Voto, suavização e limpeza por tamanho apagam ou partem essas peças. Elas são rotuladas à mão, por uma lista de faces.

Para cada feição ou defeito:

1. Selecione as faces no high, numa vista próxima.
2. Confira de um segundo ângulo que a seleção não pegou faces de trás ou de lado.
3. Salve a lista com o rótulo antigo e o novo. Uma lista por defeito, sem crescimento automático de região.
4. Aplique e prove que nenhuma face fora da lista mudou.

Uma correção dessas pode ser mínima: numa peça, foram dez faces de um bracelete, de aço para ouro.

### Peça fina na frente de outra superfície

Costelas, garras finas e tiras soltas trazem um risco a mais. Os raios do bake saem das faces da peça fina e podem acertar o que está atrás dela no high. Num quadrúpede de tronco vazado, as costelas ficam na frente de outros materiais, e o ID bakeado trouxe faixas desses materiais ao longo delas (lição 17).

Dê a essas peças um rótulo explícito, por lista de faces ou por espessura. Naquele caso, o critério foi: barra com menos de 3,5 cm, cuja vizinhança de 2 cm é quase toda osso, é osso. Depois confira o ID bakeado nessas peças, uma a uma. O critério foi testado sobre a geometria do low, numa correção que ainda não é rota: os portões pedem o rótulo certo no high.

## Confira antes de seguir

Olhe os rótulos iluminados, em cor, de frente, de costas e em três quartos, ao lado da referência. Depois:

- Percorra o contrato item por item.
- Procure pedaços soltos, como uma mancha rotulada de olho longe do olho.
- Compare os lados. Em toda feição simétrica, conte a área de cada rótulo à esquerda e à direita. Numa criatura, o fundo de uma cavidade tinha 274.309 texels (pixels de textura) do material certo de um lado e 144.282 do outro: metade dela estava rotulada como pele (lição 18).
- Exporte o high rotulado com nome novo a cada versão. Assim nenhum programa reaproveita o rótulo antigo de um cache por nome.

Dois dos seis portões da pintura são cumpridos aqui. Os outros quatro estão no Capítulo 11.

| Portão | Passa quando |
|---|---|
| R1: a construção é dona dos rótulos | Todo item do contrato tem material e faces no high, ou um veredito de geometria ausente ou oculta. Cada região física tem um rótulo só. Nenhuma atualização cruza uma dobra, nenhuma face muda fora das listas aprovadas e nenhum pedaço solto fica fora da lista de exceções |
| R2: feições finas e contornos protegidos | Feição com menos de 8 px em 4K vem de lista de faces. O contorno de cada feição nomeada fica a até 2 texels do contorno revisado em 95% dos pontos, e a até 4 no pior ponto. Nenhum friso partido, nenhuma peça de metal perdida, nenhuma ponta a mais |

Quem produz confere os portões, porque nem toda checagem tem ferramenta. O que não foi medido fica como "pendente", nunca como "passou".

## Borda errada na pintura se corrige aqui

Friso serrilhado, rebite partido em forma de C, ouro vazando para o couro: quase sempre o defeito está no rótulo, não na tinta. O caminho de volta é curto:

1. Localize o defeito no BaseColor sem luz, a cor lida sem iluminação.
2. Olhe o rótulo do high no mesmo ponto.
3. Corrija com uma lista de faces.
4. Refaça só o bake do ID: o mesmo plano, com `"maps": ["ID"]` (Capítulo 10).
5. Troque o ID do projeto pelo novo, com o passo `id-map` da pintura, e confirme que todas as máscaras apontam para ele (Capítulo 11).

A pilha de pintura se atualiza sem repintar nada. A UV também não muda quando a correção só troca materiais.

Mancha pequena é difícil de achar a olho. O UzPainter lista as do ID já assado, medidas sobre a superfície e através das costuras, com uma imagem:

```powershell
Tools/uzpainter/zig-out/bin/UzPainter.exe id-map uv/Criatura_Low.fbx --id bake/Criatura_ID.png --smallest 1 --out manchas
```

`--smallest` é a área em cm² abaixo da qual uma mancha entra na lista. O mesmo comando sabe gravar uma cópia consertada do ID, mas ela ainda não foi comparada com um ID corrigido à mão. Use a lista para achar o defeito e corrija o rótulo no high.

**Regra:** borda de material errada se corrige no rótulo do high, com um novo bake só do ID; nunca pintando por cima nem na folha de UV. **Por quê:** o bake copia o rótulo e as máscaras seguem o ID, então o erro volta enquanto o rótulo não mudar.

A auditoria de uma pintura que voltou três vezes mediu essa cadeia:

| Onde | O que foi medido | Leitura |
|---|---|---|
| Rótulos do high | Fronteiras fora das dobras em 18,6% do comprimento | Origem do dano |
| Bake do ID | 0 discordâncias com os rótulos em 793.471 amostras do miolo de cada material | O bake copia o erro, não cria |
| Remendos na folha de UV (recorte, troca de manchas, preenchimento pelo vizinho) | 79.527 rótulos trocados; o índice de serrilhado foi de 1,632 para 1,666 | A borda mudou de lugar e continuou serrilhada |

A correção rerrotulou uma cópia do high pela construção: 178.930 faces mudaram de material, nenhuma fora das listas aprovadas, e os 127 pedaços soltos confirmados caíram para zero.

Há uma exceção. Às vezes as faces do high não conseguem seguir uma borda confirmada na referência. Só nesse resto entra uma máscara local na pilha de pintura, com nome e limite (Capítulo 11). Um ajuste automático e global do ID pela geometria foi rejeitado.

## Armadilhas

- **Contorno remendado na folha de UV.** Trocar rótulos por vizinhança ou por tamanho de mancha não melhora a borda (lição 16). Corrija o rótulo no high.
- **ID igual depois de mudar o rótulo.** O bake usou o high antigo. Exporte com nome novo e confira se as frações das máscaras mudaram.
- **Material escorrendo para a peça vizinha.** A vista de ID pintou além da peça, e o voto obedeceu. Corrija a vista, rode de novo e prove que só aquela área mudou.
- **Rótulo por caixa de posição.** Em peças sobrepostas, a caixa corta tecido, couro e metal juntos. Use regiões, espessura ou lista de faces.
- **ID aprovado só de frente.** Laterais, costas e cavidades guardam os erros. Use as três vistas iluminadas e a contagem dos dois lados.

Checklist desta etapa: [Apêndice B, item B.6](B-checklists.md).

Onde está o código: [`Pipeline/archive/blender/generation/part_views_blender.py`](../../Pipeline/archive/blender/generation/part_views_blender.py) · [`Pipeline/archive/blender/generation/part_id_labels_blender.py`](../../Pipeline/archive/blender/generation/part_id_labels_blender.py) · [`Pipeline/archive/blender/painting/high_part_labels.py`](../../Pipeline/archive/blender/painting/high_part_labels.py) · [`Pipeline/archive/blender/painting/high_depth_labels.py`](../../Pipeline/archive/blender/painting/high_depth_labels.py)
