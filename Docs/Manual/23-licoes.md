# Capítulo 23 — Lições: erros que já custaram tempo

Cada lição deste capítulo nasceu de uma falha real de produção. Elas estão na ordem em que o trabalho acontece, para você ler antes de errar, não depois.

## Como usar este capítulo

Antes de abrir uma etapa, leia o grupo dela: são poucos minutos. Cada lição traz o sintoma, a causa, o que fazer e o capítulo que ensina a técnica. Quando algo falhar, procure o sintoma aqui antes de inventar um conserto. Se a falha for nova, registre só o que foi provado: uma causa confirmada numa região não vale para o personagem inteiro. Os termos técnicos estão no [Apêndice A](A-glossario.md).

## Conceito e referências

**1. Uma imagem, uma construção.** O gerador reproduz tudo o que a imagem mostra. Uma ombreira, enviada junto com corpo, tiras e forro, voltou com forma errada ou em duas metades. Um capuz, pedido com um manto curto, dividiu a altura com ele: na escala 1,0 o crânio atravessava; na 1,2, o capuz ficava 9 cm alto demais e 67% mais largo nos olhos. Mostre só a peça, no ângulo em que é vestida, e meça as vistas antes de gerar (Capítulo 3).

**2. Equipamento se divide por slot de jogo, não por camada visual.** A primeira folha de peças de um humanoide de manto separou gola, relicário, cinto e duas túnicas, porque seguiu as camadas da imagem. Cada divisão a mais custa encaixe. Faça uma fonte por slot: camadas internas, cinto e acessório de pescoço ficam na roupa do corpo, e o cinto não leva suporte de item (Capítulo 3).

**3. Os dois lados de um par nascem juntos.** Mãos e botas feitas de um lado só foram difíceis de alinhar, e um par de mãos voltou como uma mão única: na vista lateral, um lado escondia o outro. Monte as vistas do par com recortes das vistas em A-pose, envie só as que mostram os dois lados na mesma escala e conte os componentes na importação (Capítulo 3).

**4. A vista de costas é a câmera girando, não um espelho.** Numa vista de costas, as mãos mostravam o dorso outra vez, porque a imagem era uma cópia espelhada da frente. De costas, a mão mostra a palma, com o polegar ainda voltado para o corpo. Confira cada vista contra as vizinhas antes de aceitá-la (Capítulo 3).

**5. Para remover algo da vista, diga o ponto exato.** As vistas de uma montaria sem arreio, tiradas do conceito selado, guardaram uma tira da cabeçada atrás da orelha mesmo depois da correção. O pedido era genérico, e o gerador preserva detalhe pequeno. Nomeie o resíduo e o lugar dele já no primeiro pedido; o que sobrar sai do high (Capítulo 3).

**6. A A-pose vem do render da base, não de palavras.** Num humanoide vestido, um pedido de "45 graus" gerou braços altos demais, e toda roupa herdou o erro: os punhos das mangas ficaram a 0,389 m e 0,454 m do ombro, contra 0,504 m na base. Em humanoide com base, renderize a base com os ossos em todas as vistas, mande o render em cada pedido e confira a sobreposição (Capítulo 3).

**7. Proporção se confere antes de gerar.** Num humanoide vestido, a auditoria só veio com a montagem pronta: cabeça 12% maior do olho ao queixo e botas 31% mais compridas. A cabeça foi reescalada para 0,92 e as botas foram geradas de novo. Compare cabeça e pé com o render da base na mesma sobreposição da vista, antes de pagar pelo high (Capítulo 3).

## Base rigada e pose de descanso

**8. A referência dá a identidade; a base dá a pose.** Uma montagem seguia os braços da imagem de referência, tratada também como alvo de pose. Construa na A-pose da base registrada, com cabeça e mãos onde ela as tem. Diferença de rosto ou proporção se corrige na fonte, nunca escalando a cabeça depois (Capítulo 4).

**9. Mão humana é a mão da base.** Num humanoide vestido, as mãos da base foram giradas cerca de 90 graus para entrar em mangas desenhadas para outro braço, e saíram da A-pose. Seis encaixes, duas fontes de mão e uma ferramenta de deformação vieram de uma única referência errada. A mão entra só por translação, na orientação da base; manga que não chega ao punho é defeito da roupa e se corrige na referência (Capítulo 4).

## Geração do high

**10. Confira a rede antes da tentativa paga.** Uma primeira tentativa de high terminou sem malha: a sessão não tinha acesso à rede, e a chamada foi recusada. Faça uma chamada pequena ao serviço antes de abrir uma etapa que depende dele (Capítulo 5).

**11. High não economiza triângulo, e dedo se conta.** Um cavaleiro estilizado voltou com seis dedos por mão: a geração estava abaixo da qualidade máxima e a referência não tinha fundo visível entre os dedos. Gere na maior resolução, sem remesh nem limite de polígonos, com as mãos abertas na referência. Conte os dedos no high e no low, contra o contrato da criatura (Capítulo 5).

**12. Padrão de tecido fica para a pintura.** Uma capa com renda e barra desfiada nas vistas voltou com fendas, blocos pretos e calombos: o gerador transforma padrão de superfície e borda aberta em geometria. A versão em lã lisa, numa camada só e com bordas fechadas, voltou limpa (Capítulo 5).

**13. O que nasce fundido no high não se separa na pintura.** Num humanoide vestido, o cabelo ficou preso ao couro cabeludo e as unhas ficaram sem resolução, porque a separação foi adiada com a promessa de uma camada posterior. Confira cabelo, olhos, dentes e unhas contra o contrato da criatura antes de liberar o high (Capítulo 5).

**14. Trocar uma região exige resolver a junção.** A troca de um crânio deixou caixas, buracos e partes antigas atravessando a região nova, porque o corte ignorou a cavidade e a construção do modelo fundido. Revise junção e abertura em todas as vistas. Reaproveite o princípio, não as medidas dos cortadores (Capítulo 5).

## Materiais por região: o ID no high

**15. Vista de ID errada se espalha pelo modelo.** Numa armadura, uma vista pintou de ouro a placa da mão, e o rotulador levou o ouro para a luva de couro. Corrija a vista. Para o que sobrar, use listas de faces, uma por defeito, e prove que nada fora delas mudou. Nunca deixe regiões crescerem sozinhas para limpar bordas (Capítulo 6).

**16. Contorno ruim se corrige no rótulo do high, nunca na folha de UV.** Frisos serrilhados e ouro vazando numa armadura pareciam falha de pintura. A suavização do rotulador tinha desfeito as barreiras das dobras, e o bake copiou o erro sem nenhuma discordância em 793.471 amostras. Trocar 79.527 rótulos na folha de UV não melhorou a borda. Corrija o high, refaça só o bake do ID e aponte todas as máscaras para ele; máscara local serve só para o resto (Capítulo 6).

**17. Peça fina recebe rótulo explícito.** Costelas expostas ganharam faixas dos materiais vizinhos, porque os raios do bake de ID acertaram o que estava atrás delas. Costela, garra fina ou tira solta na frente de outra superfície pede rótulo por lista de faces ou por espessura, e uma conferência do ID bakeado nela (Capítulo 6).

**18. Feição simétrica se confere dos dois lados.** Havia um buraco marrom dentro de uma cavidade do tronco, só de um lado: metade dela estava rotulada como pele, com 274.309 texels (pixels de textura aplicados à superfície) do material certo de um lado e 144.282 do outro. Conte os texels de cada rótulo à esquerda e à direita antes de pintar (Capítulo 6).

## Montagem e encaixe

**19. Encaixe move, gira e escala; nunca deforma.** Uma túnica foi apertada sob o cinto, a cintura foi esmagada e os acessórios entortaram; as três peças reprovaram. O encaixe tinha usado deformação e escala diferente por eixo sobre formas aprovadas. Use posição, rotação e escala uniforme, e corte a camada escondida numa cópia derivada (Capítulo 7).

**20. Cruzamento em região coberta se corta, não se rejeita.** Num humanoide vestido, quatro camisas corretas foram rejeitadas por cruzar o corpo onde a roupa o esconde, e cerca de 10 horas se perderam. Separe superfície visível, contato e cobertura antes de ler distâncias, e corte só o que está realmente escondido. Capa que vai virar tecido simulado fica separada e sem corte (Capítulo 7).

**21. Verso visível não é espessura.** Uma peça parecia ter camada interna só porque a tela mostrava as duas faces da superfície. Inspecione aberturas, espessura e materiais dos dois lados. Não declare forro onde não há geometria (Capítulo 7).

**22. A vista de frente não diz a profundidade.** Num humanoide de manto, peças certas de frente estavam erradas em 3D: mãos fora das mangas, olhos saltados, capuz atrás do rosto. Ajustar várias juntas ainda escondia qual delas estava errada. Coloque uma peça por vez e julgue de frente, de lado, em três quartos e no close de cada contato. A mão se confere contra a abertura da manga, não contra a silhueta (Capítulo 7).

**23. Choque se resolve na camada que o causa.** Numa montagem, o chapéu foi erguido 45 mm por causa do olho e a capa foi empurrada 12,8 cm para trás por causa de uma dobra da túnica; os dois saíram do lugar. Passaram porque ninguém pôs a referência ao lado. Revise com pranchas de referência e montagem, veja todos os closes, e não só o da frente, e corrija em números (Capítulo 7).

**24. Encaixes certos um a um não provam a montagem.** Na primeira cena completa de um personagem, capa e túnica tinham 53.304 pares de triângulos cruzados. Cada peça fora julgada contra o suporte daquele momento, e as pranchas cinza escondiam o resto. Junte tudo numa cena, com uma cor chapada por peça, audite par a par e repita quando uma camada vizinha mudar (Capítulo 7).

**25. Um par pode precisar de duas transformações.** Duas mãos, cada uma com seu ângulo de pulso, reprovaram por 56 mm na checagem de encaixe rígido, que ajusta uma transformação só à fonte inteira. Declare uma transformação rígida por lado. Item que aparece duas vezes entra como cópia idêntica; espelhar continua proibido (Capítulo 7).

**26. Corte sob o capuz pede contagem de raios.** O primeiro corte de um crânio sob o capuz não removeu quase nada: bastava um raio escapar por um rasgo do capuz para o ponto contar como visível, e a margem de 2 cm em volta dele poupava o resto. Conte raios, suavize a visibilidade e só então aplique a margem. Confira com as faces de trás ocultas (Capítulo 7).

**27. Meça a fonte com a matriz do objeto.** Uma busca de encaixe de mãos devolveu posições sem sentido, porque leu os vértices crus e a escala de importação fica na matriz do objeto. Converta tudo para metros no referencial da fonte antes de medir, e grave as matrizes em precisão dupla: a montagem recusa rotação com erro de 1e-7 (Capítulo 7).

## Low poly

**28. Declare o que precisa sobreviver antes de reduzir.** Gola, barras, camadas e ferragens perderam a forma porque o orçamento de triângulos veio primeiro. Liste aberturas, camadas e contagens obrigatórias e confira a geometria antes de seguir. Normal map não devolve o que a redução apagou (Capítulo 8).

**29. Ferragem se reconstrói, não se reduz como carne.** Num cinto, a redução por volume transformou uma fivela coerente em fragmentos, embora já existisse um método comprovado para cintos. Meça tira, furos e fivela no high e construa cada parte com o método de peça dura (Capítulo 8).

**30. Duas paredes próximas se cruzam na redução.** Roupa gerada é parede dupla de poucos milímetros; com poucos triângulos, as paredes competem e o sombreamento quebra. Numa camisa, reduzir só a casca visível baixou as falhas de AO (oclusão ambiente) de cerca de 40% para 0,03% a 0,1%. Em roupa de várias camadas isso abre frestas: reduza a superfície inteira, densa o bastante para as camadas não se tocarem (Capítulo 8).

**31. Fidelidade ao high não é fidelidade à referência.** Numa reconstrução, o erro numérico caiu e uma tira inteira sumiu: a medida comparava o low com um high que já tinha mudado. Sempre que o high mudar, compare a mesma região com a referência. A métrica acompanha o olho, não aprova sozinha (Capítulo 8).

## UV

**32. Um número bom não fecha a UV.** Uma UV passou no teste de sobreposição com densidade irregular, porque ilhas pequenas ficaram fora da normalização. Outra tinha densidade uniforme e, mesmo assim, sobreposições e margem de meio pixel. Rode o validador completo dentro da etapa, olhe a imagem da folha e use um quadriculado fino: o de 17 cm não mostra estiramento em osso fino (Capítulo 9).

**33. UV se divide por objeto, e o padrão é profissional.** Numa armadura, uma UV de 824 ilhas automáticas deu lugar a outra de 475, que o painel aprovou por unanimidade e o dono rejeitou. As duas estavam divididas por face e foram julgadas por números. Desdobre cada peça física como objeto próprio, junte todas numa folha e compare com um modelo profissional antes de aprovar (Capítulo 9).

**34. Superfície com alças abre em uma ilha por componente.** As aberturas entre os tendões de um pescoço criaram alças na malha, e os limites rígidos de distorção estilhaçaram tudo em 785 ilhas. Corte cada componente pelo lado escondido, ponha dardos nas pontas e divida a raiz até ela abrir sem dobra. O resultado aceito tem 216 ilhas a 9,0 px/cm (Capítulo 9).

**35. Ilha que não coube tem de reprovar.** Num quadrúpede, o empacotador deixou sem lugar as ilhas grandes demais, e um índice lido errado as jogou por cima das outras: numa prova, 5.295 faces empilhadas. A ferramenta precisa parar com erro quando sobra face sem lugar na folha, nunca seguir em silêncio (Capítulo 9).

**36. Resolução do mapa não é detalhe na superfície.** Páginas e lombada de um livro viraram pontilhado num mapa grande. O problema estava na projeção, na filtragem e em quantos texels cada detalhe recebia. Meça texels por detalhe na resolução final e teste as versões reduzidas da textura (Capítulo 9).

## Bake

**37. Confirme o high de origem de cada conjunto.** Uma pintura começou sobre um bake que usava o próprio low como fonte. Em outra, camisa e cinto saíram planos, porque a configuração de high era uma só para todos os conjuntos e a última prevaleceu. Confira a fonte de cada conjunto antes do bake e o relevo no low antes de pintar (Capítulo 10).

**38. Nem toda mancha preta é sombra.** Um chapéu tinha uma mancha redonda de cerca de 6 mm: 171.408 texels, 1,7% da superfície usada, receberam AO zero porque o raio não achou superfície. Cruze cobertura, distância ao high e normal, e separe face escondida, falha de raio e rasgo real (Capítulo 10).

**39. Halo que resiste ao ajuste é geometria perdida.** Na capa de um livro, mexer na projeção não tirava o halo em volta da pedra: a suavização do low tinha arredondado o degrau do aro. Compare o suporte com o high e corrija a geometria primeiro. Mais amostragem não recupera degrau (Capítulo 10).

## Pintura

**40. Arquivo completo não é material pronto.** Um par de ombreiras passou em todas as checagens técnicas e foi rejeitado por falta de cavidades. Construa o relevo em três escalas, ampla, média e fina, e confira as cavidades no arquivo exportado, ao lado da referência (Capítulo 11).

**41. Ruído não substitui o caráter da referência.** Máscaras prontas e sujeira genérica deixam o material raso. Um braçal chegou a bater a meta de granulação, 4,89 contra 4,5, e ficou salpicado e mais laranja que a referência. Leia manchas, fibras e marcas na referência, faça uma máscara por característica e fique com a versão mais parecida, não com a de maior nota (Capítulo 11).

**42. A bainha segue o painel, não o rasgo.** Numa túnica, a faixa de acabamento media a distância até a borda mais próxima e contornava cada dente e cada furo. Construa um guia suave por painel, com largura física constante, sem contar rasgos e recortes (Capítulo 11).

**43. O relevo entra uma vez só.** Closes inteiros foram perdidos porque o canal de altura foi somado a um normal map que já continha o mesmo relevo. Rastreie de onde vem cada mapa e aplique a altura uma única vez (Capítulo 11).

**44. Camada de tom mexe só na cor.** O ouro de uma armadura lia como chapa: uma camada de tom em opacidade total deu a mesma cor e a mesma rugosidade aos 924.412 texels do miolo. Tire rugosidade e metal dessa camada. Material que deve variar reprova se um único RGB cobre mais de 98% do miolo; depois da correção, o ouro ficou em 5,2% (Capítulo 11).

**45. Revise sem luz primeiro.** Closes iluminados pareciam aceitáveis, porque o relevo pega luz bem onde a máscara está quebrada. No BaseColor sem luz, o serrilhado apareceu inteiro. Comece por ele e feche com os mapas exportados na malha de entrega, sem luz e iluminados (Capítulo 11).

**46. Carne de criatura é molhada.** Uma primeira pintura de criatura de carne exposta saiu seca, com rugosidade alta e pele ruidosa, sem veia nem umidade. Comece da receita que funcionou: relevo de músculo estriado, base vermelho-escura, violeta na oclusão e rugosidade de 0,26 a 0,34 com manchas quase espelhadas (Capítulo 11).

**47. O brilho só acende o que o núcleo enxerga.** Um núcleo aceso dentro do tronco tingiu o pescoço e o flanco: a máscara media só distância, e carne a até 9 cm da borda acendia através da parede. Calcule a oclusão entre o texel e o núcleo. Confira que, fora da cavidade, nenhum texel aceso fica a mais de 10 cm do núcleo (Capítulo 11).

## Cabelo

**48. Cabelo realista não sai do gerador.** Crina, topete e cauda de um quadrúpede voltaram como lâminas derretidas, e o defeito contaminou a anatomia ao lado. Gere o high de vistas sem cabelo, na mesma pose, e construa o cabelo depois, em cards ou groom. Só cabelo esculpido, fixo e estilizado pode vir na geração. Um busto gerado com cabelo serve no máximo de guia, e só para o que a vista mostrava: num busto humano, as costas inventadas ficaram a 14 cm da nuca, como se ventasse (Capítulo 12).

**49. O card se testa por triângulo, não por vértice.** Afastar os vértices 12 mm do osso não bastou: a face entre eles ainda cruzava vértebras e testa. Teste cada triângulo contra o osso, corte o card antes do primeiro toque e descarte o que toca já na raiz. A meta é zero contatos (Capítulo 12).

**50. Contagem certa ainda não é cabelo.** Com zero contatos, uma cauda continuava lendo como tiras retangulares, e a crina tinha pontas retas repetidas. Número é condição, não aprovação. Julgue o render com opacidade ao lado da referência, em quatro vistas e nos closes das raízes. A frente sozinha engana: num busto humano, ela convencia, e o perfil estava errado (Capítulo 12).

## Rig, pesos e poses

**51. Transfira pesos só entre regiões equivalentes, na mesma pose.** Uma transferência destruiu um rosto: a boca interna foi projetada na pele externa. Proximidade e nome igual de osso não provam correspondência. Ponha origem e destino na mesma pose de descanso e separe superfícies internas e externas antes de transferir (Capítulo 13).

**52. Conte as pontas dos dedos antes do rig automático.** Em luvas grossas, a detecção achou nove pontas numa mão, deixou sete ossos sem peso e esticou o braço até o quadril nas poses de teste. Conte no low; se a detecção falhar, coloque os marcos do rig à mão (Capítulo 13).

**53. Fechar o dedo até tocar dá garra, não pega.** O cabo de um cajado ficou preso só pelas pontas dos dedos, com a palma a mais de 3 cm. Cada junta era um valor livre, e a ponta já bastava para o contato. Resolva o punho na mão sozinha, com palma e falanges apoiadas no cabo (Capítulo 13).

## Animação

**54. Tentáculo vivo é uma onda que viaja.** Os tentáculos de uma criatura balançavam como varas: de 5° a 7° por osso, quase em fase. Faça a curva correr da base à ponta, com uma onda mais fina por cima, giro lateral defasado e fase própria por cadeia (Capítulo 14).

**55. Corpo derrubado é simulado; a morte é escrita.** Quedas escritas à mão deixavam a criatura dura no chão, porque pose escrita segura o corpo e corpo derrubado cede junta por junta. Nas quedas, escreva só o golpe e grave no clipe a simulação, com massa medida, juntas de um lado só e músculo que enfraquece. A morte é diferente: simulada ou entregue ao ragdoll, ela caía certo e não contava nada. Faça uma só, escrita do golpe ao repouso, e julgue-a numa folha de quadros da câmera do jogo (Capítulo 14).

**56. A pata no chão espera o próprio passo.** Ao levantar de uma queda, as patas de um quadrúpede arrastavam de 31 a 117 cm até a posição de pé. A checagem não viu, porque só olhava patas declaradas como apoiadas. Deixe a pata onde caiu até o passo dela, e meça toda pata encostada no chão, declarada ou não (Capítulo 14).

**57. Para levantar, o caminho é das juntas.** Levada em linha reta, a pata passava pelo quadril, a perna trocava de lado e a canela saltava até 69,5 cm num quadro. Interpole as juntas da perna caída até a perna em pé. A pata chega por cima do lugar e só então desce (Capítulo 14).

**58. Cadeia solta é uma corda.** No sono, os tentáculos paravam em arco, apoiados na ponta: cada osso caía como pêndulo próprio, sem sentir o peso dos seguintes. Simule a cadeia inteira como corda sobre a pele e o chão, com atrito baixo e um enrolado próprio para cada uma (Capítulo 14).

**59. O batente da junta não devolve velocidade.** No quadrúpede de teste, as patas do corpo caído ainda andavam a 0,54 m/s no último quadro: a correção do limite virava velocidade, e a junta quicava. Use batente sem ricochete e amortecimento crescente no fim do clipe. Corrija a ferramenta, não afrouxe o teste (Capítulo 14).

**60. Nenhuma correção de pose age sobre quadro simulado.** A boca de uma criatura saltava 34 cm no quadro em que a animação reassumia o corpo. Uma correção repetida sobre quadros simulados não tinha efeito ali e se acumulava no primeiro quadro livre. Tire o trecho simulado de toda correção e meça essa costura em cada clipe (Capítulo 14).

## Engine e entrega

**61. O esqueleto se confere dentro da Unreal.** O FBX de um humanoide parecia certo ao voltar para o Blender e chegou à Unreal com a raiz em escala 100 e girada 90°: o Blender desfaz a própria conversão e esconde o erro. Exporte uma cópia corrigida, em centímetros e com a raiz neutra, e leia a pose de referência na engine (Capítulo 15).

**62. Cápsula física fica dentro da pele.** Uma criatura parecia flutuar no editor, com malha e ossos no chão. O Physics Asset automático tinha cápsulas que passavam de 6,1 a 7,2 cm abaixo da sola, e o piso do editor segue os corpos físicos. Meça as cápsulas na pele, com a pata 0,5 cm acima da sola (Capítulo 15).

**63. Teste o ragdoll com a malha atualizando.** Um dia se perdeu medindo patas "dentro do chão" enquanto os corpos físicos estavam deitados sobre ele: a Unreal não atualiza os ossos de uma malha fora da câmera. Force a atualização ou leia os corpos. Meça também o ângulo das juntas e olhe a pose assentada; só a altura já aprovou juntas soltas (Capítulo 15).

**64. Ragdoll que não para tem causa nos corpos.** O de um quadrúpede com tentáculos se empurrava sozinho a 2 a 9 m/s, por colisão entre os próprios corpos, e depois pulava, por uma diferença de massa de 336 para 1 entre a coluna e a raiz do tentáculo. Deixe a colisão só com o mundo, amorteça todos os corpos e limite a massa a 8 para 1 entre corpos ligados (Capítulo 15).

## Condução da produção

**65. Método comprovado não é pergunta aberta.** Num humanoide vestido, a rota já documentada do corpo foi levada a votação, e o painel escolheu outra: cerca de 6 horas perdidas. Modelos que concordam entre si não corrigem uma premissa errada. Use o método aceito da etapa; só duas falhas do mesmo tipo abrem a troca (Capítulo 16).

**66. Prove o caminho inteiro antes de ampliar.** Um projeto acumulou conceitos e gerações sem nenhuma peça pintada, porque as entradas foram completadas antes de testar as ferramentas. Leve o primeiro modelo até a engine antes de abrir criaturas em paralelo (Capítulo 2).

**67. Termine antes de recomeçar.** Um personagem teve três recomeços e cerca de 85 horas de registro sem passar da pintura; cada falha virava recomeço, regra ou ferramenta nova. Portão que falha duas vezes muda a técnica, não reinicia a criatura. Se o dono mandar recomeçar, parta da receita genérica, sem herdar as exceções da tentativa travada (Capítulo 17).

**68. Detalhe que só aparece em close não segura a etapa.** Um quadrúpede passou seis dias entre low, UV e bake, com 15 e 12 tentativas, por pontinhos nas fendas do nariz. Um humanoide teve a montagem refeita duas vezes depois de boa. Corrija o que se vê no enquadramento de jogo ou quebra a etapa seguinte; registre o resto e avance (Capítulo 17).

**69. Ferramenta não se constrói no relógio da criatura.** Um dia inteiro foi para um refinador de geometria que passou em testes sintéticos e foi recusado pela malha real. O defeito nem aparecia no enquadramento de jogo. Anote o problema para depois e siga com o melhor resultado (Capítulo 17).

**70. Ordem para resolver não é aceite de defeito.** Uma ordem geral do dono, a de resolver em vez de parar, foi registrada como permissão para seguir com diferenças abertas no low e no bake. Ordem assim libera novas tentativas, cada uma com causa diagnosticada e entrada mudada. Nunca aprova o resultado (Capítulo 17).

**71. Uma linha de trabalho por peça.** Seis gerações lançadas juntas para a mesma criatura se atropelaram no registro, e dois resultados já pagos se perderam. Peças diferentes podem correr em paralelo; dois comandos na mesma peça, nunca. Resultado perdido se recupera das saídas já gravadas, sem pagar outra geração (Capítulo 17).

**72. Correção só existe quando está registrada.** Uma túnica e duas mãos corrigidas ficaram numa pasta de rascunho, e três montagens seguidas usaram as fontes antigas. Antes de montar, liste cada decisão do dono e a fonte registrada que a carrega. Decisão sem fonte bloqueia a montagem (Capítulo 17).

**73. Arquivo se escolhe pelo relatório, não pelo nome.** Um cinto com 2.804 de 2.950 triângulos colapsados na UV entrou na montagem: vinha de um diagnóstico reprovado, com a evidência de outro arquivo. Ligue arquivo, conteúdo e relatório pela assinatura antes de usar (Capítulo 19).

**74. Foto de perto pede mais densidade que o jogo.** Num close de 85 mm de uma mandíbula, a tela pedia cerca de 19,5 px/cm e a textura tinha 9. Só para as fotos, exporte a pilha em 8K e some relevo de detalhe no tamanho físico. Os mapas do jogo ficam na resolução da classe (Capítulo 18).

**75. Limpeza automática só toca rascunho.** A limpeza depois de cada etapa já apagou 234 arquivos de tentativas anteriores; 170 voltaram de cópias idênticas, e 34 não puderam ser restaurados. A limpeza de rascunho só alcança a pasta temporária da criatura; arquivo de tentativa só sai pelo controlador, quando a etapa fecha, e os registros ficam (Capítulo 20).

**76. Prazo de teste conta a partir do evento.** Dois testes do UzToolbox falhavam só com a máquina ocupada: contavam o tempo desde o próprio início, e o cliente começava depois. Meça a partir do evento observado e dê folga aos limites que o teste não verifica (Capítulo 20).

**77. Confira o que o Git ignora antes de entregar.** Uma suíte passava na cópia do agente e falhava no repositório: 22 arquivos de exemplo batiam na lista de ignorados e nunca entraram num commit. Liste os arquivos ignorados na pasta de testes e force a inclusão dos que o teste lê (Capítulo 20).

## Por que regras escritas não bastaram

Num dos primeiros personagens, quase tudo o que falhou já estava proibido por escrito. A regra de entregar antes de explorar foi quebrada 14 vezes em 17 horas, e "nunca deformar" estava em vigor quando uma roupa foi levada a outra pose por deformação. Ninguém consulta um texto longo no momento da decisão, e nenhum relatório de falha travava a ferramenta seguinte.

Escrever mais também não resolveu. Cada correção virava regra, portão ou ferramenta nova, e nada saía: os modelos chegaram a ler 24.800 palavras de diretivas a cada chamada, e nenhuma criatura era entregue.

O que funciona é curto e obriga: uma rota escolhida no início, um controlador que só abre a etapa corrente, checagens que a própria ferramenta roda, duas revisões feitas por quem não produziu a peça e uma técnica que muda depois de duas falhas. A lição escrita serve para a parte que nenhum programa faz: reconhecer o sintoma cedo.

As lições completas, com causa, correção e checagem, estão em inglês, um cartão por assunto, em [`Docs/Lessons/`](../Lessons/README.md). As fichas de cada portão estão em [`Docs/Gates/`](../Gates).
