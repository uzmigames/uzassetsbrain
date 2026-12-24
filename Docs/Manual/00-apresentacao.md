# Manual da Pipeline de Criaturas 3D

## Do conceito à engine, com agentes de IA

Uzmi Games · edição aberta, dezembro de 2026

---

## Para quem é este livro

Este manual é para quem produz criaturas, personagens e cenários para jogos e quer entender como fazer isso com agentes de IA. Ele foi escrito para quem conhece Blender, ZBrush, Unreal e algum programa de pintura PBR, mas nunca viu esta pipeline nem trabalhou com agentes na produção.

É um manual de processo: o que cada etapa recebe e entrega, como ela é feita, como se verifica o resultado e quais erros já custaram tempo. Quem lê deve conseguir reproduzir a abordagem, com as mesmas ferramentas ou com outras.

Você não precisa ler tudo para começar. O [Guia de Instalação](Guia-de-Instalacao.md) prepara o computador, e o agente que trabalha com você lê as regras do repositório sozinho. O livro serve para você saber o que pedir, o que esperar de cada etapa e como julgar o que chega.

## De onde vem o conteúdo

A pipeline nasceu de um processo manual que já funcionava, com criaturas aprovadas na Fab e na Unity Asset Store. Sobre ele entraram agentes de IA, e cada criatura produzida assim corrigiu uma parte do método.

O livro descreve o método como ele é hoje. O que deu errado no caminho está na Parte IV, como lição. Onde algo ainda não foi provado, o texto diz isso. Onde o livro e as regras do repositório divergirem, valem as regras: [`Docs/Production-Spec.md`](../Production-Spec.md) e [`AGENTS.override.md`](../../AGENTS.override.md).

## Como o livro está organizado

| Parte | Capítulos | Leia quando |
|---|---|---|
| I. Entender | 1 e 2 | For a primeira vez: o que é entregue, as duas rotas, as etapas e os portões. |
| II. As etapas | 3 a 15 | For executar uma etapa. A ordem dos capítulos é a ordem da produção. |
| III. Conduzir | 16 a 21 | Quiser saber quem decide, como o trabalho avança e onde os arquivos ficam. |
| IV. Lições | 23 | Quiser ver o que já deu errado e como foi resolvido. O número 22 não é usado. |
| V. Cenários | 24 e 25 | For montar um level com blocos ou produzir os objetos dele. |
| Apêndices | A, B e C | Precisar de um termo, de um checklist ou do nome de uma ferramenta. |

Todo capítulo de etapa, das Partes II e V, tem o mesmo formato. Ele abre com uma ficha (o que entra, o que sai, o que muda em cada rota, como se verifica), segue na ordem em que o trabalho é feito e fecha com as armadilhas. O checklist de cada etapa fica no Apêndice B, com o mesmo número do capítulo.

**Se você só tem meia hora,** leia o Capítulo 2 e a ficha de cada capítulo da Parte II.

## Os exemplos

As medidas citadas vieram de peças que passaram por esta pipeline. O texto as chama pelo tipo, porque é o tipo que ensina: um esqueleto com manto feito em 17 peças, uma montaria quadrúpede, um humanoide sobre a base MetaHuman, um cavaleiro estilizado, um quadrúpede com tentáculos. Leia cada número como a ordem de grandeza a esperar numa peça parecida, não como meta.

## Convenções

- Termos consagrados ficam em inglês (high poly, low poly, bake, UV, normal map, rig, retarget, socket, texel, PBR), explicados na primeira vez e no glossário.
- **Regra:** marca uma decisão fixa do processo, sempre com o motivo.
- Medidas em unidades do SI, com vírgula decimal (1,5 mm; 1,80 m).
- O corpo do texto quase não cita nomes de arquivos. Cada capítulo de etapa termina com a linha "Onde está o código", com links para os arquivos deste repositório ([`uzmigames/uzassetsbrain`](https://github.com/uzmigames/uzassetsbrain)). Dois programas têm repositório próprio, também de código aberto: o [UzPainter](https://github.com/uzmigames/uzpainter), que pinta (Capítulo 11), e a [UzToolbox](https://github.com/uzmigames/uztoolbox), que mede e processa malhas (Capítulo 20).
- **Dono** é um papel: a pessoa que encomenda o trabalho e aprova o resultado. Se você produz sozinho, o dono é você. Os papéis dos agentes estão no Capítulo 16.

## Sumário

**Parte I — Entender**

1. [Introdução: o que esta pipeline entrega](01-introducao.md)
2. [Visão geral: duas rotas, dez etapas, dois portões](02-visao-geral.md)

**Parte II — As etapas, na ordem de produção**

3. [Conceito e referências](03-conceito-e-referencias.md)
4. [Base rigada e pose de descanso](04-base-rigada-e-pose-de-descanso.md)
5. [Geração do high](05-geracao-do-high.md)
6. [Materiais por região: o ID no high](06-id-por-regiao.md)
7. [Montagem e encaixe das peças](07-montagem-e-encaixe.md)
8. [Low poly: retopologia e orçamento](08-low-poly.md)
9. [UV profissional](09-uv.md)
10. [Bake: do high para as texturas do low](10-bake.md)
11. [Pintura PBR no UzPainter](11-pintura-pbr.md)
12. [Cabelo: cards e groom](12-cabelo.md)
13. [Rig, pesos e poses](13-rig-pesos-e-poses.md)
14. [Animação: o conjunto de montaria](14-animacao.md)
15. [Engine e entrega (Unreal 5.9)](15-engine-e-entrega.md)

**Parte III — Como a produção é conduzida**

16. [Pessoas e agentes: papéis, decisões e coordenação](16-pessoas-e-agentes.md)
17. [O controlador de produção](17-controlador-de-producao.md)
18. [Render de revisão e comparação com a referência](18-render-e-revisao.md)
19. [Portões, versões e manifestos](19-portoes-e-versoes.md)
20. [Ferramentas, ambiente e arquivos](20-ferramentas-e-ambiente.md)
21. [Como colaborar: sessões, painel e documentação](21-como-colaborar.md)

**Parte IV — Lições**

- 23\. [Lições: erros que já custaram tempo](23-licoes.md)

**Parte V — Cenários**

- 24\. [Cenários modulares: do conceito a um lugar onde se anda](24-cenarios-modulares.md)
- 25\. [Props: os objetos que contam a sala](25-props-de-cenario.md)

**Apêndices**

- A. [Glossário](A-glossario.md)
- B. [Checklists por etapa](B-checklists.md)
- C. [Índice de ferramentas](C-ferramentas.md)
