# -*- coding: utf-8 -*-

"""Tests of the Math panel (formulas/panel.py): inserting the tiles, the
settings of the element at the cursor, the search."""

import re
from ..formulas import tiles
from ..formulas.commands import insert_latex, select
from ..formulas.latex import formula
from ..formulas.settings import settings_at, path_at, change
from ..formulas.texels import MathGroup, Kern
from ..textmodel.texeltree import Group, Text, NL
from .guitest import close, press, pick, choose, enter
from .test_code import frame_with
from .test_formula import formulas_in, path_names, rows_shown


def editor_at(latex, place):
    """(frame, editor) of a text with the formula latex, the cursor
    after the characters place in it."""
    frame = frame_with(Group([Text('a '), formula(latex), NL]))
    editor = frame.editor
    text = frame.document.textmodel.get_text()
    editor.set_index(text.index(place) + len(place))
    return frame, editor


def test_00():
    "every tile: inserted in the text, in a formula and with a selection, "
    "which stays if there is a place for it; one undo step"
    frame = frame_with(Group([Text('a '), MathGroup(Text('pq')), NL]))
    try:
        editor, model = frame.editor, frame.document.textmodel
        j = model.get_text().index('pq')
        for _, _, entries in tiles.SECTIONS:
            for latex, _, _ in entries:
                for j1, j2 in ((1, 1), (j + 1, j + 1), (j + 1, j + 2)):
                    editor.selection = None
                    select(editor, j1, j2)
                    insert_latex(editor, latex)
                    frame.math_panel.update()
                    found = formulas_in(model)
                    assert found != ['pq'], latex
                    if re.search(r'\{\}|\\right|&', latex):
                        assert j1 == j2 or 'q' in ''.join(found), latex
                    editor.undo()
                    assert formulas_in(model) == ['pq'], latex
    finally:
        close(frame)


def test_01():
    "where the selection and the cursor go: the selection into the first "
    "empty place (a root: the radicand), the cursor into the next"
    for latex, result in (
            (r'\frac{}{}', r'\frac{q}{1}'), (r'\sqrt{}', r'\sqrt{q1}'),
            (r'\sqrt[{}]{}', r'\sqrt[1]{q}'), (r'x_{}^{}', r'_{q}^{1}'),
            (r'\overset{}{x}', r'\overset{q1}{p}'),
            (r'\xrightarrow{}', r'\xrightarrow{q1}'),
            (r'\begin{pmatrix}&\\&\end{pmatrix}',
             r'\begin{pmatrix}q & 1 \\  & \end{pmatrix}'),
            (r'\mathbb{}', r'\mathbb{q1}'), (r'\pmod{}', r'\pmod{q1}'),
            (r'\left({}\middle|{}\right)',
             r'\left({q}\middle|{1}\right)'), (r'\sin', r'\sin1')):
        frame, editor = editor_at('pq', 'pq')
        try:
            select(editor, editor.index - 1, editor.index)
            insert_latex(editor, latex)
            editor.insert_text('1')
            found, = formulas_in(frame.document.textmodel)
            if not result.startswith('\\overset'):
                result = 'p' + result
            assert found == result, (latex, found)
        finally:
            close(frame)


def test_02():
    "change: the element at the cursor becomes the tile's, its content, "
    "limits and the cursor stay; one undo step"
    for source, place, name, changes in (
            ('\\sum_{k}^{n}x', 'k', 'Sum', (
                ('\\prod_{}^{}', '\\prod_{k}^{n}x'),
                ('\\iint_{}^{}', '\\iint_{k}^{n}x'))),
            ('\\xrightarrow{f}', 'f', 'Arrow right', (
                ('\\xmapsto{}', '\\xmapsto{f}'),)),
            ('\\sin x', 'sin', 'Function', (('\\lim', '\\lim x'),)),
            ('a\\,b', ' ', 'Space', (
                ('\\quad', 'a\\quad b'), ('\\!', 'a\\!b'))),
            ('\\frac{u}{v}', 'u', 'Fraction', (
                ('\\dfrac{}{}', '\\dfrac{u}{v}'),
                ('\\binom{}{}', '\\binom{u}{v}'),
                ('{\\atop}', '{u\\atop v}'))),
            ('\\binom{u}{v}', 'v', 'Fraction', (
                ('\\tfrac{}{}', '\\tfrac{u}{v}'),
                ('\\frac{}{}', '\\frac{u}{v}'))),
            ('\\vec{u}', 'u', 'Accent', (
                ('\\overline{}', '\\overline{u}'),)),
            ('\\phantom{u}', 'u', 'Phantom', (
                ('\\smash[t]{}', '\\smash[t]{u}'),)),
            ('\\left(u\\right)', 'u', 'Brackets', (
                ('\\left\\{\\right.', '\\left\\{u\\right.'),)),
            ('\\begin{matrix}u & v\\end{matrix}', 'v', 'Matrix', (
                ('\\left[\\right]', '\\begin{bmatrix}u & v\\end{bmatrix}'),)),
            ('\\begin{pmatrix}u & v\\end{pmatrix}', 'v', 'Matrix', (
                ('\\left[\\right]', '\\begin{bmatrix}u & v\\end{bmatrix}'),
                ('none', '\\begin{matrix}u & v\\end{matrix}'))),
            ('x^{u}', 'u', 'Superscript', (
                ('\\mathfrak{}', 'x^{\\mathfrak{u}}'),))):
        frame, editor = editor_at(source, place)
        try:
            model = frame.document.textmodel
            before = formulas_in(model)
            char = model.get_text(editor.index - 1, editor.index)
            for latex, result in changes:
                found = settings_at(editor)
                assert path_at(editor, found)[-1][2] == name, source
                change(editor, found, latex)
                assert formulas_in(model) == [result]
                _, _, _, now = settings_at(editor)
                assert now == latex, (source, latex, now)
                if name not in ('Function', 'Space'):  # (replaced)
                    assert model.get_text(editor.index - 1,
                                          editor.index) == char
                editor.undo()
                assert formulas_in(model) == before
                editor.redo()
                assert formulas_in(model) == [result]
                editor.undo()
                editor.selection = None
                editor.set_index(model.get_text().index(place) + len(place))
        finally:
            close(frame)


def test_03():
    "the panel: Symbols and More open their tiles below the buttons; the "
    "search shows what it found instead, Enter inserts the first"
    frame, editor = editor_at('p', 'p')
    try:
        panel, model = frame.math_panel, frame.document.textmodel
        panel.update()
        assert panel.buttons.IsShown() and not panel.tiles.IsShown()
        pick(panel.buttons, 'symbols')
        pick(panel.tabs, 'Relations')
        pick(panel.tiles, '\\leq')
        assert formulas_in(model) == ['p≤']
        pick(panel.buttons, 'symbols')  # (closed)
        assert not panel.tiles.IsShown() and not panel.tabs.IsShown()
        pick(panel.buttons, 'more')
        pick(panel.tiles, '\\,')
        pick(panel.change, '\\quad')  # (the space before the cursor)
        assert formulas_in(model) == ['p≤\\quad']
        panel.find.SetValue('arrow')
        assert not panel.buttons.IsShown() and not panel.tabs.IsShown()
        assert [kind for _, _, kind in panel.tiles.cells].count('row') == 6
        panel.find.SetValue('nonsense')
        assert panel.insert_note.GetLabelText() == 'Nothing found'
        enter(panel.find, 'vec')
        assert formulas_in(model) == ['p≤\\quad\\vec{}']
        assert panel.find.GetValue() == '' and panel.buttons.IsShown()
    finally:
        close(frame)


def test_04():
    "the panel: the width of a space, the lines of a matrix, a bracket as "
    "high as those around it"
    frame, editor = editor_at('p\\hspace{1em}', 'p')
    try:
        panel, model = frame.math_panel, frame.document.textmodel
        editor.set_index(editor.index + 1)
        panel.update()
        assert path_names(panel) == ['Formula', 'Space']
        assert rows_shown(panel) == ['width']
        assert isinstance(panel.found[1], Kern)
        for value, back in (('2pt', '2pt'), ('3mu', '2pt'), ('x', '2pt')):
            enter(panel.space, value)
            assert formulas_in(model) == ['p\\hspace{%s}' % back]
            assert panel.space.GetValue() == back
    finally:
        close(frame)
    frame, editor = editor_at('\\begin{matrix}u & v\\end{matrix}', 'u')
    try:
        panel, model = frame.math_panel, frame.document.textmodel
        panel.update()
        lines = panel.segments['matrix_lines']
        press(lines, 'right')
        press(lines, 'bottom')
        assert formulas_in(model) == [
            '\\begin{array}{c|c}u & v \\\\ \\hline\\end{array}']
        assert lines.chosen == ['right', 'bottom']
        press(lines, 'right')
        press(lines, 'bottom')
        assert formulas_in(model) == ['\\begin{matrix}u & v\\end{matrix}']
        choose(panel.choices['matrix_kind'], 'Small')
        assert formulas_in(model) == [
            '\\begin{smallmatrix}u & v\\end{smallmatrix}']
    finally:
        close(frame)
    frame, editor = editor_at('\\left(u\\big/v\\right)', 'u')
    try:
        panel, model = frame.math_panel, frame.document.textmodel
        panel.update()
        choose(panel.choices['delimiter_size'], 'As around it')
        assert formulas_in(model) == ['\\left(u\\middle/v\\right)']
    finally:
        close(frame)


def test_05():
    "the panel in the limits of a sum: the sum, its tiles and the limit's "
    "position; the limit's content selected: the limit itself"
    frame, editor = editor_at('\\sum_{k}', 'k')
    try:
        panel = frame.math_panel
        panel.update()
        assert path_names(panel) == ['Formula', 'Sum']
        assert rows_shown(panel) == ['position']
        assert panel.segments['position'].chosen == ['sub']
        select(editor, editor.index - 1, editor.index)
        panel.update()
        assert path_names(panel) == ['Formula', 'Subscript']
        assert 'kind' in rows_shown(panel)
        panel.dpi_changed()  # (built anew)
        panel.update()
        assert path_names(panel) == ['Formula', 'Subscript']
    finally:
        close(frame)


def test_06():
    "the TeX button converts the formula to LaTeX and back, in the text it "
    "inserts an empty Raw TeX; the card says if the LaTeX can be converted"
    from ..mdelements.code import Code
    from ..mdelements.raw import Raw
    frame = frame_with(Group([Text('t '), formula('a'), Text(' u'), NL,
                              Code.from_text('cc'), NL]))
    try:
        editor, model = frame.editor, frame.document.textmodel
        panel = frame.math_panel

        def state():
            panel.update()
            return (panel.tex.chosen, panel.tex.disabled,
                    len(panel.new.disabled), panel.title.GetLabel())

        editor.set_index(model.get_text().index('t ') + 4)
        assert state() == ([], [], 0, 'Edit formula')
        press(panel.tex, 'tex')
        assert '$a$' in model.get_text()
        assert state() == (['tex'], [], 2, 'Edit LaTeX')
        assert 'converts' in panel.hint.GetLabel()
        editor.insert_text('\\frac{')
        state()
        assert "can't" in panel.hint.GetLabel()
        press(panel.tex, 'tex')  # (stays)
        assert state()[0] == ['tex']
        editor.insert_text('b}{c}')
        press(panel.tex, 'tex')
        assert formulas_in(model) == ['a\\frac{b}{c}']
        editor.set_index(model.get_text().index(' u') + 1)
        assert state() == ([], [], 0, 'No formula here')
        press(panel.tex, 'tex')
        assert state()[0] == ['tex'] and '$$' in model.get_text()
        editor.set_index(model.get_text().index('cc') + 1)
        assert state()[:3] == ([], ['tex'], 2)
        panel.on_tile('\\alpha')
        assert 'cc' in model.get_text()  # (nothing in code)
    finally:
        close(frame)


def test_07():
    "in a Raw TeX a tile inserts its LaTeX as text, the selection into its "
    "first place, the cursor (|) into the next one; one undo step"
    from ..mdelements.raw import Raw
    for latex, selected, expected in (
            ('\\frac{}{}', False, '$a\\frac{|}{}b$'),
            ('\\frac{}{}', True, '$\\frac{ab}{|}$'),
            ('\\sqrt{}', True, '$\\sqrt{ab|}$'),
            ('x^{}', False, '$a^{|}b$'),
            ('\\left(\\right)', True, '$\\left(ab|\\right)$'),
            ('\\begin{matrix}&\\\\&\\end{matrix}', False,
             '$a\\begin{matrix}|&\\\\&\\end{matrix}b$'),
            ('\\alpha', False, '$a\\alpha |b$'),
            ('\\alpha', True, '$\\alpha |$')):
        frame = frame_with(Group([Text('t '), Raw.from_text('$ab$', 'tex'),
                                  NL]))
        try:
            editor, model = frame.editor, frame.document.textmodel
            i = model.get_text().index('$')
            editor.set_index(i + 2)
            if selected:
                select(editor, i + 1, i + 3)
            frame.math_panel.on_tile(latex)
            assert model.get_text()[i:].startswith(
                expected.replace('|', '') + '\n'), latex
            assert editor.index == i + expected.index('|'), latex
            assert not editor.has_selection()
            editor.undo()
            assert '$ab$' in model.get_text()
        finally:
            close(frame)


def test_08():
    "the card's title: what is edited, also for names that don't fit there"
    for latex, title in (('\\begin{matrix}a\\end{matrix}', 'Edit matrix'),
                         ('b\\limits_{a}', 'Edit limit below'),
                         ('\\sqrt{a}', 'Edit root')):
        frame = frame_with(Group([Text('t '), formula(latex), NL]))
        try:
            text = frame.document.textmodel.get_text()
            frame.editor.set_index(text.rindex('a') + 1)
            frame.math_panel.update()
            assert frame.math_panel.title.GetLabelText() == title
        finally:
            close(frame)
