"""Draw the manual's diagrams as SVG (orange, Georgia headings), one file per diagram in images/ beside this script.

  python Docs/Manual/diagrams.py
"""
import html
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'images'
ORANGE, INK, GREY, LIGHT, PAPER = '#E05828', '#1a1a1a', '#6b6460', '#d9d4ce', '#faf8f6'
FONT = "Georgia, 'Times New Roman', serif"
TEXT = "Cambria, Georgia, serif"


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.parts = w, h, []

    def box(self, x, y, w, h, title, sub='', fill='white', stroke=ORANGE, title_fill=INK, r=8, sub_lines=None, title_size=23):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        cy = y + 32 if (sub or sub_lines) else y + h / 2 + 8
        self.parts.append(f'<text x="{x + w / 2}" y="{cy}" text-anchor="middle" font-family="{FONT}" font-weight="bold" font-size="{title_size}" fill="{title_fill}">{html.escape(title)}</text>')
        lines = sub_lines or ([sub] if sub else [])
        for i, line in enumerate(lines):
            self.parts.append(f'<text x="{x + w / 2}" y="{y + 58 + i * 22}" text-anchor="middle" font-family="{TEXT}" font-size="17" fill="{GREY}">{html.escape(line)}</text>')

    def arrow(self, x1, y1, x2, y2, color=INK, dashed=False):
        dash = ' stroke-dasharray="6 5"' if dashed else ''
        self.parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2" marker-end="url(#arrow)"{dash}/>')

    def text(self, x, y, s, size=18, color=INK, anchor='start', bold=False, family=None):
        fw = ' font-weight="bold"' if bold else ''
        self.parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{family or TEXT}" font-size="{size}" fill="{color}"{fw}>{html.escape(s)}</text>')

    def gate(self, x, y, label):
        self.parts.append(f'<polygon points="{x},{y - 18} {x + 18},{y} {x},{y + 18} {x - 18},{y}" fill="{ORANGE}"/>')
        self.text(x, y + 38, label, size=16, color=ORANGE, anchor='middle', bold=True, family=FONT)

    def save(self, name):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">'
                f'<defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto" markerUnits="strokeWidth">'
                f'<path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker></defs>'
                f'<rect width="{self.w}" height="{self.h}" fill="{PAPER}"/>')
        (OUT / name).write_text(head + ''.join(self.parts) + '</svg>', encoding='utf-8', newline='\n')
        print(name)


def pipeline_flow():
    s = Svg(1120, 760)
    s.text(30, 40, 'A rota C: do conceito à pasta Final, com dois portões visuais', size=24, bold=True, family=FONT)
    stages = [('Referências', 'Capítulo 3'), ('High', 'Capítulo 5'), ('ID por região', 'Capítulo 6'), ('Low e LODs', 'Capítulo 8'), ('UV', 'Capítulo 9'),
              ('Bake', 'Capítulo 10'), ('Pintura', 'Capítulo 11'), ('Rig', 'Capítulo 13'), ('Animação e engine', 'Capítulos 14 e 15'), ('Pasta Final', 'Capítulo 15')]
    gates = {1: 'G1: o high', 8: 'G2: na engine'}
    checks = {0: 'um revisor', 2: 'olhar o ID iluminado', 6: 'um revisor', 7: 'poses de amplitude', 9: 'lista de arquivos'}
    w, h, gap, x0 = 196, 92, 22, 30
    for i, (a, b) in enumerate(stages):
        row, j = divmod(i, 5)
        x, y = x0 + j * (w + gap), 72 + row * 210
        s.box(x, y, w, h, a, sub=b, title_size=19)
        if j < 4:
            s.arrow(x + w, y + h / 2, x + w + gap - 2, y + h / 2)
        if i in gates:
            s.gate(x + w / 2, y + h + 32, gates[i])
        else:
            s.text(x + w / 2, y + h + 32, checks.get(i, 'checagem numérica'), size=15, color=GREY, anchor='middle')
    xr = x0 + 4 * (w + gap) + w
    s.parts.append(f'<path d="M {xr} {72 + h / 2} L {xr + 14} {72 + h / 2} L {xr + 14} {282 - 26} L {x0 + w / 2} {282 - 26} L {x0 + w / 2} {282 - 2}" fill="none" stroke="{INK}" stroke-width="2" marker-end="url(#arrow)"/>')
    s.text(30, 482, 'Uma falha nunca segue adiante: ela volta para a etapa que a causou e reabre as verificações seguintes.', size=17, color=GREY)
    s.box(30, 510, 1060, 110, 'O que a rota P acrescenta', fill='white', stroke=ORANGE,
          sub_lines=['o corpo-base rigado antes das referências (Capítulo 4); a divisão da roupa por slot de jogo depois do ID;',
                     'o encaixe das peças antes do low (Capítulo 7); os pesos transferidos da base (Capítulo 13).'])
    s.box(30, 636, 1060, 104, 'Sempre separado, em qualquer rota', fill='white', stroke=LIGHT,
          sub_lines=['itens de mão, selas e arreios (Capítulo 7); cabelo em cards ou groom (Capítulo 12).',
                     'A pergunta que escolhe a rota é feita ao dono antes das referências.'])
    s.save('diag-fluxo-pipeline.svg')


def two_products():
    s = Svg(1100, 400)
    s.text(30, 36, 'Dois produtos saem do mesmo trabalho', size=24, bold=True, family=FONT)
    s.box(30, 80, 300, 120, 'Rig de autoria', sub_lines=['montagem peça por peça,', 'pesos por peça, um esqueleto padrão'])
    s.box(500, 60, 560, 110, 'Criatura (mob)', sub_lines=['um modelo, poucos materiais, geometria escondida removida,', 'itens rígidos fundidos (peso 100 % num osso)'])
    s.box(500, 220, 560, 110, 'Equipamento para players', sub_lines=['cada peça separada e trocável, só o núcleo do esqueleto,', 'itens estáticos presos em sockets'])
    s.arrow(330, 130, 498, 115)
    s.arrow(330, 150, 498, 275)
    s.text(30, 360, 'A criatura é uma etapa de fusão e otimização sobre o rig de autoria, não um rig diferente.', size=17, color=GREY)
    s.save('diag-dois-produtos.svg')


def roles():
    s = Svg(1200, 470)
    s.text(30, 36, 'Quem faz o quê', size=24, bold=True, family=FONT)
    s.box(380, 66, 440, 100, 'Dono', sub_lines=['aprova as imagens e os gastos,', 'dá a direção de arte e julga o resultado'], stroke=INK)
    s.box(30, 230, 360, 130, 'Trabalhadores', sub_lines=['uma tarefa cada, com pasta,', 'entradas, saídas, checagem', 'e prazo definidos antes'])
    s.box(420, 230, 360, 130, 'Quem produz', sub_lines=['uma sessão, de qualquer agente:', 'conduz a criatura até a entrega,', 'decide e resolve os bloqueios'])
    s.box(810, 230, 360, 130, 'Segundo olhar', sub_lines=['um modelo que não produziu a peça:', 'uma rodada no high', 'e uma no modelo pintado'])
    s.arrow(600, 166, 600, 228)
    s.arrow(420, 295, 392, 295)
    s.arrow(780, 295, 808, 295)
    s.text(30, 410, 'Quem produz inspeciona o próprio trabalho; outro modelo confirma no high e na pintura.', size=17, color=GREY)
    s.text(30, 438, 'O painel, com dois modelos ou mais, só entra quando a mesma etapa falhou duas vezes.', size=17, color=GREY)
    s.save('diag-papeis.svg')


def folders():
    s = Svg(1100, 608)
    s.text(30, 36, 'Onde cada coisa mora no repositório', size=24, bold=True, family=FONT)
    rows = [('Creatures/<Família>/<Criatura>/', ['Concept/ (referências), Project/ (produção), Docs/, Temp/ e Final/']),
            ('Environments/<Nome>/', ['um cenário: conceito, produção e Props/<Objeto>/']),
            ('SmartMaterials/<Tema>/<Material>/', ['a biblioteca de materiais que as pinturas aprovadas deixam']),
            ('Docs/', ['manual, guias, lições', 'e checagens por etapa']),
            ('Pipeline/<etapa>/', ['as ferramentas, uma pasta por etapa (geração, montagem,', 'retopologia, UV, pintura, render, rig, QA, engine)']),
            ('Unreal/Brain.uproject', ['o projeto Unreal único; uma pasta por criatura dentro dele']),
            ('Toolbox/ e Tools/', ['os programas que o instalador traz']),
            ('_tmp/', ['rascunho; vence em 24 horas, e nada da produção depende dele'])]
    y = 70
    for name, lines in rows:
        s.box(30, y, 400, 52, name, stroke=ORANGE, r=6, title_size=18)
        for i, desc in enumerate(lines):
            s.text(450, y + (32 if len(lines) == 1 else 22 + i * 21), desc, size=17)
        y += 64
    s.text(30, 594, 'No git vai só texto (regras, docs, scripts, relatórios). Modelos, texturas e imagens ficam no disco.', size=16, color=GREY)
    s.save('diag-pastas.svg')


def rest_pose():
    s = Svg(1100, 280)
    s.text(30, 36, 'Tudo é construído na pose de descanso; a pose do conceito vem pelo rig', size=24, bold=True, family=FONT)
    s.box(30, 80, 320, 120, 'Base rigada (A-pose)', sub_lines=['rig, topologia e pesos prontos,', 'no esqueleto da Unreal'])
    s.box(390, 80, 320, 120, 'High, roupas, partes', sub_lines=['todos feitos nessa mesma pose,', 'sobre a base'])
    s.box(750, 80, 320, 120, 'Pose do conceito', sub_lines=['só através do rig,', 'depois do skinning'])
    s.arrow(350, 140, 388, 140)
    s.arrow(710, 140, 748, 140)
    s.text(30, 250, 'Proibido: gerar o high já na pose do conceito, ou levar uma roupa pronta a outra pose por deformação (binding, wrap, re-simulação).', size=17, color=GREY)
    s.save('diag-pose-de-descanso.svg')


def gates_decisions():
    s = Svg(1200, 430)
    s.text(30, 36, 'Três decisões separadas em cada ponto de verificação', size=24, bold=True, family=FONT)
    s.box(30, 80, 360, 130, 'Checagem técnica', sub_lines=['ferramentas medem o que é medível:', 'UV, preservação, bake, encaixe, amplitude', 'de movimento; passa ou falha com veredito'])
    s.box(420, 80, 360, 130, 'Revisão visual', sub_lines=['um revisor compara o resultado salvo', 'com a referência, na vista inteira,', 'no high e no modelo pintado'])
    s.box(810, 80, 360, 130, 'Aceite do dono', sub_lines=['a palavra dele, registrada,', 'sobre o que ele viu;', 'nunca herdado dos anteriores'])
    s.text(30, 260, 'Nenhuma herda a outra. Bloqueia o defeito visível na vista inteira ou o que quebra a etapa seguinte.', size=17, color=GREY)
    s.box(30, 290, 1140, 110, 'O que reabre o quê', fill='white', stroke=LIGHT,
          sub_lines=['Mudou forma, triangulação ou UV: reabre geometria, bake, pintura e exportação.  Mudou material: reabre pintura e exportação.',
                     'Mudou o suporte, a pose ou a colocação: reabre encaixe e cobertura.  A aprovação anterior fica no histórico; a correção nasce como versão nova.'])
    s.save('diag-tres-decisoes.svg')


def runner_loop():
    s = Svg(1330, 290)
    s.text(30, 36, 'O ciclo do controlador de produção', size=24, bold=True, family=FONT)
    steps = [('init', ['antes de gerar', 'qualquer coisa']), ('status', ['a etapa atual e o', 'único comando', 'permitido']),
             ('next', ['abre a etapa: roda a', 'ferramenta ou entrega', 'a etapa interativa']), ('submit', ['registra as saídas', 'e roda as checagens']),
             ('review', ['no high e na pintura:', 'um revisor confere', 'a lista fixa']), ('accept', ['fecha a etapa e', 'registra quem', 'decidiu'])]
    x, y, w, h, gap = 30, 70, 192, 116, 23
    for i, (a, b) in enumerate(steps):
        s.box(x + i * (w + gap), y, w, h, a, sub_lines=b, stroke=ORANGE)
        if i < len(steps) - 1:
            s.arrow(x + i * (w + gap) + w, y + h / 2, x + (i + 1) * (w + gap) - 2, y + h / 2)
    s.text(30, 230, 'O controlador escreve um registro encadeado por hash que ninguém edita à mão. Um arquivo registrado que muda reabre a sua etapa e as seguintes.', size=17, color=GREY)
    s.text(30, 260, 'Duas falhas do mesmo tipo mudam a técnica. A etapa aprovada vira entrada da próxima.', size=17, color=GREY)
    s.save('diag-ciclo-runner.svg')


def collab():
    s = Svg(1200, 360)
    s.text(30, 36, 'O que as sessões têm em comum', size=24, bold=True, family=FONT)
    s.box(30, 80, 340, 110, 'Registros em arquivos', sub_lines=['produção, ocorrências e regras do dono:', 'o que ficou só na conversa não existe'])
    s.box(430, 80, 340, 110, 'Uma vez por programa', sub_lines=['Blender aberto, placa de vídeo e Unreal:', 'uma sessão usa, a outra espera'])
    s.box(830, 80, 340, 110, 'Um pedido completo', sub_lines=['tarefa, entradas, pasta de escrita,', 'checagem e prazo, num texto só'])
    s.box(30, 230, 1140, 100, 'Documentação como parte da entrega', fill='white', stroke=LIGHT,
          sub_lines=['Cada erro que serve a outros modelos vira um cartão de lição no mesmo trabalho; o que é da peça fica nos documentos dela.',
                     'Só entra no registro o número que foi calculado naquela sessão; o resto se escreve como não calculado.'])
    s.save('diag-colaboracao.svg')


def package():
    s = Svg(1100, 300)
    s.text(30, 36, 'O pacote de jogo: o que toda criatura leva para a Unreal', size=24, bold=True, family=FONT)
    items = [('Malha esquelética', 'uma só, com níveis de detalhe'), ('Materiais e texturas', 'um material base e as instâncias'), ('Physics Asset', 'corpos físicos medidos na pele'),
             ('Control Rig', 'para animar dentro da Unreal'), ('Conjunto de clipes', 'os do Capítulo 14, com os sons'), ('Animation Blueprint', 'escolhe e mistura os clipes')]
    for i, (it, sub) in enumerate(items):
        x = 30 + (i % 3) * 350
        y = 70 + (i // 3) * 92
        s.box(x, y, 330, 76, it, sub=sub, stroke=ORANGE, r=6)
    s.text(30, 280, 'Para a loja entram ainda variantes de cor, root motion, Blueprint do personagem, cena de exemplo e imagens de apresentação.', size=16, color=GREY)
    s.save('diag-pacote-pronto.svg')


def texel():
    s = Svg(1100, 320)
    s.text(30, 36, 'Densidade de texels: quantos pixels cobrem 1 cm da peça', size=24, bold=True, family=FONT)
    for x0, n, title, sub in ((60, 12, 'Uma lanterna na folha', '1,17 texel/mm'), (320, 28, 'A mesma área na referência', '2,8 pixels/mm')):
        y0, size = 90, 180
        s.text(x0 + size / 2, y0 - 14, title, size=15, anchor='middle', bold=True)
        s.parts.append(f'<rect x="{x0}" y="{y0}" width="{size}" height="{size}" fill="white" stroke="{INK}" stroke-width="2"/>')
        for i in range(1, n):
            d = i * size / n
            s.parts.append(f'<line x1="{x0 + d:.1f}" y1="{y0}" x2="{x0 + d:.1f}" y2="{y0 + size}" stroke="{GREY}" stroke-width="0.8"/>')
            s.parts.append(f'<line x1="{x0}" y1="{y0 + d:.1f}" x2="{x0 + size}" y2="{y0 + d:.1f}" stroke="{GREY}" stroke-width="0.8"/>')
        s.text(x0 + size / 2, y0 + size + 24, f'1 cm = {n} × {n} ({sub})', size=13, anchor='middle', color=GREY)
    s.text(550, 120, 'A folha tem menos pixels do que a referência mostra:', size=18)
    s.text(550, 146, 'o detalhe não cabe e o metal sai borrado.', size=18)
    s.text(550, 190, 'O que se faz: registrar a diferença antes da pintura e', size=18)
    s.text(550, 216, 'ocupar melhor a folha. Não se abre um segundo set.', size=18)
    s.text(550, 260, 'A entrega em 2K ou 1K é uma redução na exportação;', size=18, color=GREY)
    s.text(550, 284, 'UV, bake e pintura ficam em 4K.', size=18, color=GREY)
    s.save('diag-densidade-texels.svg')


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    for fn in (pipeline_flow, two_products, roles, folders, rest_pose, gates_decisions, runner_loop, collab, package, texel):
        fn()
