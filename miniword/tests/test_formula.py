# -*- coding: utf-8 -*-

"""
Tests for formulas, step 0 (develnotes/math_plan.md): an inline formula
container whose characters are set as math atoms. IDs M-n.

Run with: python runtests.py miniword/tests/test_formula.py
"""

import wx
from ..formulas.texels import MathGroup, POSITIONS
from ..formulas.chars import classes, gap, math_font
from ..formulas.boxes import FormulaBox, AtomBox, DisplayBox
from ..formulas.latex import group_tex
from ..textmodel.texeltree import Group, Text, NL, length, Style
from .test_rowfactory import doc, par, generate, flat


def formulas_in(model):
    """The math elements (LaTeX) in model's text - formulas and others
    standing alone -, at any depth of the tree."""
    from ..formulas.texels import elements, MATH
    from ..formulas.latex import element_tex
    return [element_tex(t) for t in elements(model.texel)
            if isinstance(t, MATH)]


def formula_box(text, width=300):
    return formula_box_of(MathGroup.from_text(text), width)


def test_M_1():
    "M-1: a formula is a container [NL, content, NL]; the file format "
    "keeps it"
    from ..io.texeltreeformat import serialize, parse
    formula = MathGroup.from_text('a+b')
    assert length(formula) == 5 and group_tex(formula) == 'a+b'
    root, _, _ = parse(serialize(Group([Text('x '), formula, NL])))
    found = [t for t in root.childs if isinstance(t, MathGroup)]
    assert [group_tex(f) for f in found] == ['a+b']


def test_M_2():
    "M-2: each character an atom of a class; spaces between them as in "
    "TeX (med around bin, thick around rel)"
    assert classes('a+b=c') == ['ord', 'bin', 'ord', 'rel', 'ord']
    assert classes('x\u2208A\u222aB') == ['ord', 'rel', 'ord', 'bin', 'ord']
    assert [gap(*pair) for pair in (('ord', 'bin'), ('bin', 'ord'),
                                    ('ord', 'rel'), ('rel', 'ord'),
                                    ('ord', 'ord'), ('punct', 'ord'))] \
        == [4, 4, 5, 5, 0, 3]
    box, _ = formula_box('a+b=c')
    a, plus, b, eq, c = all_atoms(box)
    x = {atom: xy[0] for atom, xy in positions(box).items()}
    mu = a.size / 18
    assert abs(x[plus] - x[a] - a.width - 4 * mu) < 1e-6
    assert abs(x[eq] - x[b] - b.width - 5 * mu) < 1e-6


def test_M_3():
    "M-3: letters italic (math italic glyphs), digits upright; h is "
    "U+210E, a hyphen the minus sign"
    font = math_font()
    box, _ = formula_box('x1h')
    x, one, h = all_atoms(box)
    assert x.gid == font.get_nominal_glyph(0x1D465)
    assert one.gid == font.get_nominal_glyph(ord('1'))
    assert h.gid == font.get_nominal_glyph(0x210E)
    minus, = all_atoms(formula_box('-')[0])
    assert minus.gid == font.get_nominal_glyph(0x2212)


def test_M_4():
    "M-4: a bin at the start or after a rel is an ord: -x, =-x"
    assert classes('-x') == ['ord', 'ord']
    assert classes('a=-x') == ['ord', 'rel', 'ord', 'ord']
    assert classes('a+') == ['ord', 'ord']  # at the end too


def test_M_5():
    "M-5: in a paragraph the formula is one box on the baseline (not "
    "broken, see M-93); an empty one shows a placeholder"
    box, records = formula_box('a+b')
    assert box.height > 0 and box.depth >= 0
    assert len(box) == length(MathGroup.from_text('a+b'))
    empty, _ = formula_box('')
    assert empty.width > 0  # the placeholder


def test_M_6():
    "M-6: the cursor: an index per position, left to right; the outer "
    "positions at the formula's edges"
    box, _ = formula_box('ab')
    xs = [box.get_rect(i, 0, 0).x1 for i in range(len(box) + 1)]
    assert xs == sorted(xs) and xs[0] == 0
    assert abs(xs[-1] - box.width) < 1e-6
    for i in range(len(box) + 1):
        assert box.get_index(xs[i] + 0.01, 1) in (i, i + 1)


def test_M_7():
    "M-7: typing into a formula changes its content (undo); deleting a "
    "separator deletes the formula"
    from .test_code import frame_with
    from .guitest import close
    frame = frame_with(MathGroup.from_text('x'))
    try:
        editor, model = frame.editor, frame.document.textmodel
        i = model.get_text().index('x')
        editor.set_index(i + 1)
        editor.insert_text('+1')


        assert formulas_in(model) == ['x+1']
        editor.undo()
        assert formulas_in(model) == ['x']
        editor.selection = (i - 1, i)  # the leading separator
        editor.remove()
        assert formulas_in(model) == []
    finally:
        close(frame)


def test_M_8():
    "M-8: Markdown export: $...$, no loss reported"
    from ..io.mdfilter import _load_mistune, _doc_to_md, _check_md
    document = _load_mistune('')
    document.textmodel.texel = Group([Text('a '), MathGroup.from_text('x+1'),
                                      NL])
    assert _doc_to_md(document) == 'a $x+1$\n'
    assert _check_md(document) == []


def test_M_9():
    "M-9: drawing on a Cairo surface (the glyph outlines) works"
    import cairo
    from .guitest import app
    from ..layout.cairodevice import CairoDevice
    from ..layout.rowfactory import RowFactory, State
    from ..core.stylesheet import testsheet
    app()
    device = CairoDevice()
    factory = RowFactory(State(300), testsheet, device)
    texel = doc(par('a ', MathGroup.from_text('x+1'), ' b'))
    rows = [record[0] for p in factory.generate(texel, 0) for record in p]
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 300, 50)
    ctx = cairo.Context(surface)
    rows[0].draw(0, 0, ctx)
    data = surface.get_data()
    assert any(data)  # something drawn


# ---------------------------------------------------------------------
# Step 1: the index (develnotes/math_index_concept.md)
# ---------------------------------------------------------------------

def index_content(*items):
    """A texel of items: strings (text) and (pos, text or list of
    items) (indices)."""
    from ..textmodel.texeltree import grouped
    texels = []
    for item in items:
        if isinstance(item, str):
            texels.append(Text(item))
            continue
        pos, content = item
        if isinstance(content, str):
            content = [content] if content else []
        texels.append(MathGroup(index_content(*content) if content else None,
                              pos))
    return grouped(texels) if texels else None


def index_formula(*items):
    """A MathGroup of items (see index_content)."""
    return MathGroup(index_content(*items))


def test_M_10():
    "M-10: an index is a container with a pos (sup, sub); the file "
    "format keeps it; LaTeX: _{...}/^{...}, nested in an index's content; "
    "a second superscript after one: {}^{...}"
    from ..io.texeltreeformat import serialize, parse
    formula = index_formula('x', ('sub', 'i'), ('sup', '2'))
    root, _, _ = parse(serialize(Group([formula, NL])))
    found, = [t for t in root.childs if isinstance(t, MathGroup)]
    assert group_tex(found) == 'x_{i}^{2}'
    assert group_tex(index_formula('x', ('sup', ['a', ('sup', 'b')]))) \
        == 'x^{a^{b}}'
    assert group_tex(index_formula('x', ('sup', ['a', ('sub', 'b')]))) \
        == 'x^{a_{b}}'
    assert group_tex(index_formula('x', ('sup', 'a'), ('sup', 'b'))) \
        == 'x^{a}{}^{b}'
    assert group_tex(index_formula('x', ('sub', 'i'), ('sup', '2'),
                                   ('sub', 'j'))) \
        == 'x_{i}^{2}{}_{j}'


def positions(box):
    """{box: (x, y)} of all boxes in box (y: top)."""
    result = {}

    def walk(b, x, y):
        result[b] = (x, y)
        for _, _, cx, cy, child in b.iter_boxes(0, x, y):
            walk(child, cx, cy)
    walk(box, 0, 0)
    return result


def test_M_11():
    "M-11: a superscript is raised and smaller, a subscript lowered; "
    "both after one base stacked at the same x; an index in an index "
    "above it"
    box, _ = formula_box_of(index_formula('x', ('sup', '2')))
    x, two = all_atoms(box)
    pos = positions(box)
    base_line = lambda a: pos[a][1] + a.height  # its baseline
    assert two.size < x.size and base_line(two) < base_line(x)
    box, _ = formula_box_of(index_formula('x', ('sub', 'i'), ('sup', '2')))
    x, i, two = all_atoms(box)
    pos = positions(box)
    assert base_line(i) > base_line(x) > base_line(two)
    assert abs(pos[i][0] - pos[two][0]) < 1  # stacked (italic corr.)
    gap = (pos[i][1]) - (pos[two][1] + two.height + two.depth)
    assert gap >= 150 / 1000 * x.size - 1e-6  # SUB_SUPERSCRIPT_GAP_MIN
    box, _ = formula_box_of(index_formula('x', ('sup', ['a', ('sup', 'b')])))
    x, a, b = all_atoms(box)
    pos = positions(box)
    assert base_line(b) < base_line(a) < base_line(x)
    assert b.size <= a.size


def all_atoms(box):
    """The atoms in box, also in indices, in order."""
    found = []

    def walk(b):
        if isinstance(b, AtomBox):
            found.append(b)
        for _, _, child in b.iter_childs():
            walk(child)
    walk(box)
    return found


def formula_box_of(formula, width=300):
    records = flat(generate(doc(par('a ', formula, ' b')), width=width)[0])
    found = [box for row, *_ in records for box in row.childs
             if isinstance(box, FormulaBox)]
    return found[0], records


def test_M_12():
    "M-12: up and down on a selection: wrap it into a group (level 1), "
    "then change that group's level; at level 0 the group stays, its "
    "content selected, so the next down lowers it"
    from ..formulas.commands import step_index
    from .test_code import frame_with
    from .guitest import close
    frame = frame_with(MathGroup.from_text('x2'))
    try:
        editor, model = frame.editor, frame.document.textmodel


        i = model.get_text().index('x2') + 1  # the '2'
        editor.set_index(i)
        editor.set_index(i + 1, extend=True)
        step_index(editor, 1)
        assert formulas_in(model) == ['x^{2}']
        step_index(editor, -1)  # level 0: a group, '2' selected
        assert formulas_in(model) == ['x{2}']
        assert sorted(editor.selection) == [i + 1, i + 2]
        step_index(editor, -1)
        assert formulas_in(model) == ['x_{2}']
        editor.undo()
        assert formulas_in(model) == ['x{2}']
    finally:
        close(frame)


def test_M_13():
    "M-13: without a selection the index around the cursor changes - up "
    "on a superscript does nothing (only +1, -1); outside one an empty "
    "index is inserted, the cursor in it; part of an index's content "
    "selected: wrapped into an index in the index"
    from ..formulas.commands import step_index
    from .test_code import frame_with
    from .guitest import close
    frame = frame_with(index_formula('x', ('sup', 'ab')))
    try:
        editor, model = frame.editor, frame.document.textmodel
        j = model.get_text().index('ab')
        editor.set_index(j)  # in the index
        step_index(editor, 1)
        assert formulas_in(model) == ['x^{ab}']
        editor.set_index(j + 1)
        editor.set_index(j + 2, extend=True)  # b
        step_index(editor, 1)
        assert formulas_in(model) == ['x^{a^{b}}']
        editor.set_index(model.get_text().index('x') + 1)
        step_index(editor, -1)
        editor.insert_text('i')
        assert formulas_in(model) == ['x_{i}^{a^{b}}']
    finally:
        close(frame)


def path_names(panel):
    """The names in the Math panel's path: the links, the element of the
    title."""
    from ..formulas.settings import path_at
    names = [name for *_, name in path_at(panel.editor, panel.found)]
    assert names[:-1] == [button.label for _, button in panel.crumbs
                          if button.IsShown()]
    return names


def rows_shown(panel):
    return [key for key, (_, control) in panel.rows.items()
            if control.IsShown()]


def pressed(panel):
    """The Position buttons pressed."""
    return [key for key in panel.segments['position'].chosen if key]


def test_M_14():
    "M-14: the Math panel: insert a formula; the path and the rows of the "
    "innermost element, none outside math; Position sets the group's "
    "pos, released: the baseline; ^ typed is a character"
    from .test_code import frame_with
    from .guitest import close, press
    frame = frame_with(Group([Text('a '), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('a '))
        panel.update()
        assert path_names(panel) == [] and rows_shown(panel) == []
        assert panel.hint.IsShown()
        press(panel.new, 'formula')
        editor.insert_text('x')
        panel.update()
        assert path_names(panel) == ['Formula']
        assert rows_shown(panel) == ['mathstyle']
        assert panel.change.chosen == 'default'  # (the letters)
        editor.controller.handle_action('move_par_up', False)  # (new)
        editor.insert_text('2')
        assert formulas_in(model) == ['x^{2}']
        panel.update()
        assert path_names(panel) == ['Formula', 'Superscript']
        assert pressed(panel) == ['sup']
        press(panel.segments['position'], 'sup')  # released
        assert formulas_in(model) == ['x{2}']  # a group
        assert pressed(panel) == []
        editor.insert_text('^')
        assert formulas_in(model) == ['x{2^}']  # (after the selection)
        press(panel.segments['position'], 'sub')
        assert formulas_in(model) == ['x_{2^}']
    finally:
        close(frame)


# ---------------------------------------------------------------------
# Format: the kind (develnotes/math_properties_concept.md)
# ---------------------------------------------------------------------

def kind_formula(*items):
    """A MathGroup of items: strings (variables), (kind, text) (a group
    of that kind) and (pos, text) (indices)."""
    from ..textmodel.texeltree import grouped
    texels = []
    for item in items:
        if isinstance(item, str):
            texels.append(Text(item))
        elif item[0] in POSITIONS:
            texels.append(MathGroup(Text(item[1]), item[0]))
        else:
            texels.append(MathGroup(Text(item[1]), kind=item[0]))
    return MathGroup(grouped(texels))


def test_M_15():
    "M-15: LaTeX of the kinds: known names as commands, others "
    "\\operatorname; text \\text"
    assert group_tex(kind_formula(('name', 'sin'), 'x')) == '\\sin x'
    assert group_tex(kind_formula(('name', 'sin'), ('sup', '2'), 'x')) \
        == '\\sin^{2}x'
    assert group_tex(kind_formula(('name', 'foo'), '(x)')) \
        == '\\operatorname{foo}(x)'
    assert group_tex(kind_formula('x', ('text', ' for all '))) \
        == 'x\\text{ for all }'
    # one name across texels
    name = MathGroup(Group([Text('s'), Text('in')]), kind='name')
    assert group_tex(MathGroup(Group([name]))) == '\\sin'


def test_M_16():
    "M-16: a name: upright, one unit (no spaces in it), a thin space "
    "to a variable after it, none before a parenthesis"
    font = math_font()
    box, _ = formula_box_of(kind_formula(('name', 'sin'), 'x'))
    s, i, n, x = all_atoms(box)
    assert s.gid == font.get_nominal_glyph(ord('s'))  # upright
    pos = positions(box)
    assert abs(pos[i][0] - pos[s][0] - s.width) < 1e-6
    mu = s.size / 18
    assert abs(pos[x][0] - pos[n][0] - n.width - 3 * mu) < 1e-6
    box, _ = formula_box_of(kind_formula(('name', 'sin'), '(x)'))
    s, i, n, paren = all_atoms(box)[:4]
    pos = positions(box)
    assert abs(pos[paren][0] - pos[n][0] - n.width) < 1e-6


def test_M_17():
    "M-17: text: the text font, spaces kept; the indices still add up"
    from ..layout.boxes import TextBox
    formula = kind_formula('x', ('text', ' for all '), 'y')
    box, _ = formula_box_of(formula)
    found = []

    def walk(b):
        if isinstance(b, TextBox):
            found.append(b)
        for _, _, child in b.iter_childs():
            walk(child)
    walk(box)
    assert [b.text for b in found] == [' for all ']
    assert found[0].width > 0
    assert len(box) == length(formula)


def test_M_18():
    "M-18: the Math panel: Kind on a selection makes it a group of that "
    "kind (undo); the panel shows the kind of the box at the cursor; "
    "Markdown export without a reported loss"
    from .test_code import frame_with
    from .guitest import close, choose
    from ..io.mdfilter import _check_md
    frame = frame_with(MathGroup.from_text('sinx'))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        j = model.get_text().index('sinx')
        editor.set_index(j)
        editor.set_index(j + 3, extend=True)
        panel.update()
        assert panel.choices['kind'].GetStringSelection() == 'Variable'
        choose(panel.choices['kind'], 'Name')
        assert formulas_in(model) == ['\\sin x']
        assert panel.choices['kind'].GetStringSelection() == 'Name'
        editor.set_index(model.get_text().index('x'))
        panel.update()
        assert panel.choices['kind'].GetStringSelection() == 'Variable'
        assert _check_md(frame.document) == []
        editor.undo()
        assert formulas_in(model) == ['sinx']
    finally:
        close(frame)


# ---------------------------------------------------------------------
# Format: the variant
# ---------------------------------------------------------------------

def test_M_19():
    "M-19: the characters of the variants (Unicode math alphanumerics, "
    "with the holes in Letterlike Symbols); auto: Latin and Greek small "
    "italic, Greek capitals upright"
    from ..formulas.chars import math_char
    cases = [('x', 'auto', 0x1D465), ('h', 'auto', 0x210E),
             ('α', 'auto', 0x1D6FC), ('Γ', 'auto', 0x0393),
             ('1', 'auto', ord('1')), ('x', 'normal', ord('x')),
             ('x', 'bold', 0x1D431), ('α', 'bold', 0x1D6C2),
             ('1', 'bold', 0x1D7CF), ('R', 'double-struck', 0x211D),
             ('A', 'double-struck', 0x1D538),
             ('1', 'double-struck', 0x1D7D9), ('e', 'script', 0x212F),
             ('A', 'script', 0x1D49C), ('C', 'fraktur', 0x212D),
             ('g', 'fraktur', 0x1D524), ('x', 'sans-serif', 0x1D5D1),
             ('x', 'monospace', 0x1D6A1), ('x', 'bold-italic', 0x1D499),
             ('+', 'bold', ord('+'))]
    for char, variant, code in cases:
        assert math_char(char, variant) == code, (char, variant)


def variant_formula(*items):
    """A MathGroup of (variant, text) (a group in that variant) and
    strings (auto)."""
    from ..textmodel.texeltree import grouped
    texels = [Text(item) if isinstance(item, str)
              else MathGroup(Text(item[1]), variant=item[0])
              for item in items]
    return MathGroup(grouped(texels))


def test_M_20():
    "M-20: LaTeX of the variants, also across texels"
    assert group_tex(variant_formula(('bold', 'v'), '+w')) == '\\mathbf{v}+w'
    assert group_tex(variant_formula('x', ('double-struck', 'R'))) \
        == 'x\\mathbb{R}'
    assert group_tex(variant_formula(('normal', 'd'), 'x')) == '\\mathrm{d}x'
    gh = MathGroup(Group([Text('g'), Text('h')]), variant='fraktur')
    assert group_tex(MathGroup(Group([gh]))) == '\\mathfrak{gh}'


def test_M_21():
    "M-21: a variant in the layout: its glyph"
    font = math_font()
    box, _ = formula_box_of(variant_formula(('bold', 'v'), 'x'))
    v, x = all_atoms(box)
    assert v.gid == font.get_nominal_glyph(0x1D42F)
    assert x.gid == font.get_nominal_glyph(0x1D465)


def test_M_22():
    "M-22: the Math panel: Variant on the selection makes it a group in "
    "that variant; Markdown export without a reported loss"
    from .test_code import frame_with
    from .guitest import close, pick
    from ..io.mdfilter import _check_md
    frame = frame_with(MathGroup.from_text('xR'))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        j = model.get_text().index('xR')
        editor.set_index(j + 1)
        editor.set_index(j + 2, extend=True)
        panel.update()
        assert panel.change.chosen == 'default'
        pick(panel.change, r'\mathbb{}')
        assert formulas_in(model) == ['x\\mathbb{R}']
        assert _check_md(frame.document) == []
    finally:
        close(frame)


def test_M_23():
    "M-23: the Math panel with a selection across container borders "
    "(into a formula, from the base into an index): no error"
    from .test_code import frame_with
    from .guitest import close
    frame = frame_with(Group([Text('a '), index_formula('x', ('sup', '2')),
                              Text(' b'), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        text = model.get_text()
        x, two = text.index('x'), text.index('2')
        for j1, j2 in ((text.index('a '), x + 1), (x, two + 1)):
            editor.set_index(j1)
            editor.set_index(j2, extend=True)
            panel.update()
        assert panel.choices['kind'].GetStringSelection() == 'Variable'
    finally:
        close(frame)


# ---------------------------------------------------------------------
# Step 2: large operators (integral ...) with indices
# ---------------------------------------------------------------------

def op_formula(op, *rest):
    """A MathGroup: the operator op, then rest: strings and (pos, text)
    (indices)."""
    from ..textmodel.texeltree import grouped
    texels = [Text(op)]
    for item in rest:
        if isinstance(item, str):
            texels.append(Text(item))
        else:
            texels.append(MathGroup(Text(item[1]), item[0]))
    return MathGroup(grouped(texels))


def test_M_24():
    "M-24: large operators: class op, LaTeX commands; limits (pos over, "
    "under): \\limits after an operator, else \\overset/\\underset"
    assert classes('∫x') == ['op', 'ord']
    assert classes('∑+x') == ['op', 'ord', 'ord']  # (-x after op)
    assert group_tex(op_formula('∫', ('sub', '0'), ('sup', '1'), 'f')) \
        == '\\int_{0}^{1}f'
    assert group_tex(op_formula('∑', ('under', 'k'), ('over', 'n'))) \
        == '\\sum\\limits_{k}^{n}'
    assert group_tex(op_formula('∑', 'x', ('under', 'k'))) \
        == '\\sum \\underset{k}{x}'
    assert group_tex(index_formula('a', 'b', ('over', '1'), ('under', '2'))) \
        == 'a\\underset{2}{\\overset{1}{b}}'


def test_M_25():
    "M-25: an operator centered on the math axis; its indices beside - "
    "the upper one at its end, the lower one by the italic correction to "
    "the left (OpenType MATH, MathML Core) - or over and under it "
    "(over, under), centered; so too over and under any base"
    from ..formulas.chars import C
    font = math_font()
    box, _ = formula_box_of(op_formula('∫', ('sub', '0'), ('sup', '1')))
    op, zero, one = all_atoms(box)
    pos = positions(box)
    base_line = lambda a: pos[a][1] + a.height
    s = op.size / font.face.upem
    middle = base_line(op) - (op.height - op.depth) / 2
    axis = base_line(op) - font.get_math_constant(C.AXIS_HEIGHT) * s
    assert abs(middle - axis) < 1e-6
    ic = font.get_math_glyph_italics_correction(op.gid) * s
    assert abs(pos[one][0] - pos[zero][0] - ic) < 1e-6
    assert abs(pos[one][0] - (pos[op][0] + op.width)) < 1e-6
    for base in ('∑', 'x'):
        box, _ = formula_box_of(op_formula(base, ('under', 'k'),
                                           ('over', 'n')))
        op, k, n = all_atoms(box)
        pos = positions(box)
        assert pos[n][1] + n.height + n.depth < pos[op][1]  # above
        assert pos[k][1] > pos[op][1] + op.height + op.depth  # under
        center = pos[op][0] + op.width / 2
        assert abs(pos[n][0] + n.width / 2 - center) < 1e-6


def test_M_26():
    "M-26: in a displayed formula an operator in its display variant "
    "(taller)"
    from ..formulas.texels import DisplayFormula
    normal = all_atoms(formula_box_of(op_formula('∫'))[0])[0]
    large, = [box for box in elements_box(DisplayFormula(Text('∫')))
              if isinstance(box, DisplayBox)]
    large = all_atoms(large)[0]
    assert large.gid != normal.gid
    assert large.height + large.depth > 1.5 * (normal.height + normal.depth)


def test_M_27():
    "M-27: the Math panel: Integral inserts an integral with empty "
    "limits (outside a formula: in a new one), the cursor in the lower "
    "one"
    from .test_code import frame_with
    from .guitest import close, pick
    frame = frame_with(Group([Text('a '), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('a ') + 2)
        pick(panel.buttons, r'\int_{}^{}')
        editor.insert_text('0')
        assert formulas_in(model) == ['\\int_{0}^{}']
    finally:
        close(frame)


def test_M_28():
    "M-28: in an index no medium and thick spaces (TeX's script style): "
    "k=1 without spaces around ="
    box, _ = formula_box_of(op_formula('∑', ('sub', 'k=1')))
    op, k, eq, one = all_atoms(box)
    pos = positions(box)
    assert abs(pos[eq][0] - pos[k][0] - k.width) < 1e-6


# ---------------------------------------------------------------------
# Step 3: the fraction
# ---------------------------------------------------------------------

def fraction_formula(*items):
    """A MathGroup of strings and (numerator, denominator) (fractions)."""
    from ..formulas.texels import Fraction
    from ..textmodel.texeltree import grouped
    texels = [Text(item) if isinstance(item, str)
              else Fraction(Text(item[0]) if item[0] else None,
                            Text(item[1]) if item[1] else None)
              for item in items]
    return MathGroup(grouped(texels))


def test_M_29():
    "M-29: a fraction is a container [NL, numerator, NL, denominator, "
    "NL]; the file format keeps it; LaTeX \\frac"
    from ..io.texeltreeformat import serialize, parse
    from ..formulas.texels import Fraction
    formula = fraction_formula('x+', ('1', '2'))
    assert length(Fraction(Text('1'), Text('2'))) == 5
    assert group_tex(formula) == 'x+\\frac{1}{2}'
    root, _, _ = parse(serialize(Group([formula, NL])))
    found, = [t for t in root.childs if isinstance(t, MathGroup)]
    assert group_tex(found) == 'x+\\frac{1}{2}'
    assert group_tex(index_formula('x', ('sup', ''))) == 'x^{}'


def test_M_30():
    "M-30: numerator above the rule, denominator below, both centered "
    "and one level smaller (text style); the rule on the math axis"
    from ..formulas.chars import C
    from ..formulas.boxes import ElementBox
    font = math_font()
    box, _ = formula_box_of(fraction_formula('x', ('1', '22')))
    x, one, two, two2 = all_atoms(box)
    pos = positions(box)
    fraction = [b for b in pos if isinstance(b, ElementBox)][0]
    assert abs(one.size - 0.7 * x.size) < 1e-6
    base_line = pos[x][1] + x.height
    s = x.size / font.face.upem
    axis = base_line - font.get_math_constant(C.AXIS_HEIGHT) * s
    rule = font.get_math_constant(C.FRACTION_RULE_THICKNESS) * s
    assert pos[one][1] + one.height + one.depth <= axis - rule / 2
    assert pos[two][1] >= axis + rule / 2
    center = (pos[one][0] + one.width / 2)
    right = pos[two2][0] + two2.width
    assert abs(center - (pos[two][0] + right) / 2) < 1e-6
    bar = fraction.marks[0][0]
    assert abs(pos[bar][1] - (axis - rule / 2)) < 1e-6
    assert abs(bar.height - rule) < 1e-6


def test_M_31():
    "M-31: the cursor in a fraction: positions in the numerator above "
    "the rule, in the denominator below; a click above the rule goes "
    "into the numerator, below into the denominator"
    from ..formulas.boxes import ElementBox
    box, _ = formula_box_of(fraction_formula(('a', 'b')))
    pos = positions(box)
    fraction = [b for b in pos if isinstance(b, ElementBox)][0]
    x0, y0 = pos[fraction]
    top = pos[fraction.marks[0][0]][1] - y0
    upper = fraction.get_rect(1, 0, 0)  # numerator start
    lower = fraction.get_rect(3, 0, 0)  # denominator start
    assert upper.y2 <= top < lower.y1
    assert fraction.get_index(fraction.width / 2, 0) in (1, 2)
    assert fraction.get_index(fraction.width / 2, fraction.height
                              + fraction.depth) in (3, 4)


def test_M_32():
    "M-32: spacing: a fraction is an inner atom (thin space to an ord, "
    "medium to a bin)"
    from ..formulas.boxes import ElementBox
    box, _ = formula_box_of(fraction_formula('x', ('1', '2'), '+y'))
    x, one, two, plus, y = all_atoms(box)
    pos = positions(box)
    fraction = [b for b in pos if isinstance(b, ElementBox)][0]
    mu = x.size / 18
    assert abs(pos[fraction][0] - pos[x][0] - x.width - 3 * mu) < 1e-6
    assert abs(pos[plus][0] - pos[fraction][0] - fraction.width
               - 4 * mu) < 1e-6


def test_M_33():
    "M-33: the Math panel: Fraction - the selection becomes the "
    "numerator, the cursor goes into the denominator; without one the "
    "cursor goes into the numerator; outside math: alone in the text"
    from .test_code import frame_with
    from .guitest import close, pick
    frame = frame_with(Group([Text('a '), MathGroup.from_text('xy'), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        j = model.get_text().index('xy')
        editor.set_index(j + 1)
        editor.set_index(j + 2, extend=True)  # y
        pick(panel.buttons, r'\frac{}{}')
        editor.insert_text('2')
        assert formulas_in(model) == ['x\\frac{y}{2}']
        editor.set_index(model.get_text().index('a ') + 1)
        pick(panel.buttons, r'\frac{}{}')
        editor.insert_text('1')
        assert formulas_in(model) == ['\\frac{1}{}', 'x\\frac{y}{2}']
        from ..formulas.texels import Fraction, elements
        assert any(isinstance(t, Fraction)  # alone, no formula around
                   for t in elements(model.texel))
        panel.update()
        assert path_names(panel) == ['Fraction']
        assert rows_shown(panel) == []
        assert panel.change.chosen == r'\frac{}{}'
    finally:
        close(frame)


def test_M_34():
    "M-34: commands on a selection across container borders do nothing "
    "(no error)"
    from ..formulas.commands import step_index
    from .test_code import frame_with
    from .guitest import close, pick
    frame = frame_with(index_formula('x', ('sup', '2')))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        text = model.get_text()
        editor.set_index(text.index('x'))
        editor.set_index(text.index('2') + 1, extend=True)
        step_index(editor, 1)
        pick(panel.buttons, r'\frac{}{}')
        assert formulas_in(model) == ['x^{2}']
    finally:
        close(frame)


# ---------------------------------------------------------------------
# Step 4: the root
# ---------------------------------------------------------------------

def root_formula(radicand, degree=None, before=''):
    """A MathGroup: before, then a root of radicand (a texel or text) with
    the degree (text)."""
    from ..formulas.texels import Root
    from ..textmodel.texeltree import grouped
    if isinstance(radicand, str):
        radicand = Text(radicand)
    root = Root(radicand, Text(degree) if degree else None)
    texels = [Text(before)] if before else []
    return MathGroup(grouped(texels + [root]))


def root_box_of(formula):
    from ..formulas.boxes import ElementBox
    box, _ = formula_box_of(formula)
    pos = positions(box)
    root = [b for b in pos if isinstance(b, ElementBox)][0]
    return box, root, pos


def test_M_35():
    "M-35: a root: [NL, radicand, NL] or with a degree [NL, degree, NL, "
    "radicand, NL]; LaTeX \\sqrt; the file format keeps both"
    from ..io.texeltreeformat import serialize, parse
    from ..formulas.texels import Root
    assert length(Root(Text('x'))) == 3
    assert length(Root(Text('x'), Text('3'))) == 5
    for formula, tex in ((root_formula('x'), '\\sqrt{x}'),
                         (root_formula('x', '3'), '\\sqrt[3]{x}')):
        assert group_tex(formula) == tex
        root, _, _ = parse(serialize(Group([formula, NL])))
        found, = [t for t in root.childs if isinstance(t, MathGroup)]
        assert group_tex(found) == tex


def test_M_36():
    "M-36: the radical sign as tall as the radicand (a taller variant "
    "for a fraction); the rule over the radicand with the gap"
    from ..formulas.texels import Fraction
    from ..formulas.chars import C
    font = math_font()
    box, root, pos = root_box_of(root_formula('x'))
    x, = all_atoms(box)
    s = x.size / font.face.upem
    gap = font.get_math_constant(C.RADICAL_VERTICAL_GAP) * s
    sign, rule = [box for box, _, _ in root.marks]
    assert pos[x][1] - (pos[rule][1] + rule.height) >= gap - 1e-6
    assert pos[x][0] > pos[root][0] + sign.width / 2  # after it
    _, tall, _ = root_box_of(root_formula(Fraction(Text('1'), Text('2'))))
    tall = tall.marks[0][0]
    assert tall.glyphs != sign.glyphs
    assert tall.height + tall.depth > sign.height + sign.depth


def test_M_37():
    "M-37: the degree one level smaller, left of the radicand and raised: "
    "its baseline at 0.6 of the sign's height (plain TeX), clear of the "
    "sign's hook"
    from ..formulas.boxes import SignBox
    from ..formulas.layout import scale
    box, root, pos = root_box_of(root_formula('x', '3'))
    three, x = all_atoms(box)
    assert abs(three.size - x.size * scale(1)) < 1e-6
    sign = [b for b, _, _ in root.marks if isinstance(b, SignBox)][0]
    line = pos[x][1] + x.height  # (the baseline)
    assert abs(line - (pos[three][1] + three.height) - 0.6 * (
        line - pos[sign][1])) < 1e-6
    assert pos[three][0] < pos[x][0]
    assert pos[three][1] + three.height < pos[x][1] + x.height


def test_M_38():
    "M-38: a click on the degree goes into the degree, on the radicand "
    "into the radicand"
    box, root, pos = root_box_of(root_formula('x', '3'))
    three, x = all_atoms(box)
    x0, y0 = pos[root]
    i = root.get_index(pos[three][0] - x0 + 0.1, pos[three][1] - y0 + 0.1)
    assert i in (1, 2)
    i = root.get_index(pos[x][0] - x0 + 0.1, pos[x][1] - y0 + 0.1)
    assert i in (3, 4)


def test_M_39():
    "M-39: spacing: a root is an ord atom"
    box, root, pos = root_box_of(root_formula('y', None, 'x'))
    x, y = all_atoms(box)
    assert abs(pos[root][0] - pos[x][0] - x.width) < 1e-6


def test_M_40():
    "M-40: the Math panel: Root - the selection becomes the radicand; "
    "the switch Degree adds the degree (the cursor in it) and removes "
    "it with its content (undo brings it back)"
    from .test_code import frame_with
    from .guitest import close, click, pick
    frame = frame_with(MathGroup.from_text('2x'))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        j = model.get_text().index('2x')
        editor.set_index(j + 1)
        editor.set_index(j + 2, extend=True)  # x
        pick(panel.buttons, r'\sqrt{}')
        assert formulas_in(model) == ['2\\sqrt{x}']
        panel.update()
        assert path_names(panel) == ['Formula', 'Root']
        assert rows_shown(panel) == ['degree']
        assert not panel.degree.GetValue()
        click(panel.degree, True)
        editor.insert_text('3')
        assert formulas_in(model) == ['2\\sqrt[3]{x}']
        panel.update()
        click(panel.degree, False)
        assert formulas_in(model) == ['2\\sqrt{x}']
        editor.undo()
        assert formulas_in(model) == ['2\\sqrt[3]{x}']
        editor.set_index(j)
        panel.update()
        assert not panel.degree.IsShown()
    finally:
        close(frame)


# ---------------------------------------------------------------------
# The cursor's place framed; Alt+Up/Down
# ---------------------------------------------------------------------

def test_M_41():
    "M-41: the active place: the innermost slot holding the cursor (the "
    "formula's content, an index, a numerator ...)"
    from ..formulas.boxes import place_at, MathList
    formula = index_formula('x', ('sup', '2'))
    box, _ = formula_box_of(formula)
    content = box.childs[1]
    index = [b for b in positions(box) if b is not content
             and type(b) is MathList][0]
    # positions: 0 | 1 x 2 [NL 3 '2' 4 NL] 5 | 6
    assert place_at(box, 2, 0, 0)[2] is content  # after x
    assert place_at(box, 3, 0, 0)[2] is index
    assert place_at(box, 4, 0, 0)[2] is index  # end of the index
    assert place_at(box, 5, 0, 0)[2] is content  # after the index
    x, y, found = place_at(box, 3, 10, 20)
    pos = positions(box)
    assert (x, y) == (pos[index][0] + 10, pos[index][1] + 20)
    box, _ = formula_box_of(fraction_formula(('a', 'b')))
    numerator, denominator = [b for b in positions(box)
                              if type(b) is MathList][1:]
    assert place_at(box, 3, 0, 0)[2] is numerator  # after a
    assert place_at(box, 4, 0, 0)[2] is denominator


def test_M_42():
    "M-42: in a formula Alt+Up/Down (move_par_up/down) raise and lower "
    "like the arrows; outside one they move paragraphs as before"
    from ..formulas.controller import FormulaController
    from .test_code import frame_with
    from .guitest import close
    frame = frame_with(MathGroup.from_text('x2'))
    try:
        editor, model = frame.editor, frame.document.textmodel
        j = model.get_text().index('x2')
        editor.set_index(j + 1)
        editor.set_index(j + 2, extend=True)
        assert isinstance(editor.controller, FormulaController)
        editor.controller.handle_action('move_par_up', False)
        assert formulas_in(model) == ['x^{2}']
        editor.controller.handle_action('move_par_down', False)
        assert formulas_in(model) == ['x{2}']
        editor.set_index(0)
        assert not isinstance(editor.controller, FormulaController)
    finally:
        close(frame)


def test_M_43():
    "M-43: a radical sign taller than the font's variants: assembled "
    "from its parts (hook, vertical bar repeated, top), exactly as tall "
    "as needed"
    from ..formulas.texels import Fraction
    from ..formulas.boxes import SignBox
    upem = math_font().face.upem  # (the size: 1 font unit a point)
    sign = SignBox('\u221a', 1000, upem, 'black', None)
    assert len(sign.glyphs) == 1 and sign.height + sign.depth >= 1000
    sign = SignBox('\u221a', 6000, upem, 'black', None)
    assert len(sign.glyphs) > 3  # hook, bars, top
    assert abs(sign.height + sign.depth - 6000) < 10
    tall = Text('x')
    for _ in range(6):
        tall = Fraction(tall, Text('y'))
    box, root, pos = root_box_of(root_formula(tall))
    content = all_atoms(box)
    need = max(pos[a][1] + a.height + a.depth for a in content) \
        - min(pos[a][1] for a in content)
    sign = [b for b, _, _ in root.marks if isinstance(b, SignBox)][0]
    assert len(sign.glyphs) > 1
    assert sign.height + sign.depth > need


# ---------------------------------------------------------------------
# Foreign content in a formula (paste, Enter)
# ---------------------------------------------------------------------

def test_M_44():
    "M-44: the layout survives foreign content in a formula: a formula "
    "in it is a group (LaTeX {...}), others (a paragraph break) a "
    "placeholder; the indices still add up; check_md reports it"
    from ..textmodel.texeltree import grouped
    from ..io.mdfilter import _load_mistune, _check_md
    inner = root_formula('x')
    formula = MathGroup(grouped([Text('a+'), inner, NL, Text('b')]))
    box, _ = formula_box_of(formula)
    assert len(box) == length(formula)
    assert group_tex(formula) == 'a+{\\sqrt{x}}b'
    document = _load_mistune('')
    document.textmodel.texel = Group([formula, NL])
    assert _check_md(document) == ["foreign content in formulas"]
    group = MathGroup(grouped([Text('a+'), root_formula('x')]))
    document.textmodel.texel = Group([group, NL])
    assert _check_md(document) == []  # a group is no loss


def test_M_46():
    "M-46: in math Enter does nothing; pasting is not changed (a formula "
    "pasted into one is a group)"
    from .test_code import frame_with
    from .guitest import close
    frame = frame_with(Group([Text('a '), root_formula('x'), NL]))
    try:
        editor, model = frame.editor, frame.document.textmodel
        before = model.get_text()
        editor.set_index(before.index('x') + 1)
        editor.controller.handle_action('insert_newline', False)
        assert model.get_text() == before
        # 'a ' and the formula
        clipboard = model.copy(before.index('a '), before.index('x') + 3)
        frame.canvas.read_clipboard = lambda: (clipboard, {})
        editor.controller.handle_action('paste', False)
        assert formulas_in(model) == ['\\sqrt{xa {\\sqrt{x}}}']
    finally:
        close(frame)


def test_M_47():
    "M-47: Position shows the level of the innermost group: superscript, "
    "subscript, neither (baseline)"
    from .test_code import frame_with
    from .guitest import close
    frame = frame_with(index_formula('x', ('sup', '2'), '+y', ('sub', 'k')))
    try:
        panel, editor = frame.math_panel, frame.editor
        text = frame.document.textmodel.get_text()
        expected = ((text.index('2'), ['sup']),
                    (text.index('k'), ['sub']),
                    (text.index('x'), []))
        for j, keys in expected:
            editor.set_index(j)
            panel.update()
            assert pressed(panel) == keys
    finally:
        close(frame)
def test_M_48():
    "M-48: a file with an unknown pos (edited by hand): none when read; "
    "layout and LaTeX agree"
    from ..io.texeltreeformat import serialize, parse
    out = serialize(Group([index_formula('x', ('sup', 'i')), NL]))
    root, _, _ = parse(out.replace('"sup"', '"up"'))
    formula, = [t for t in root.childs if isinstance(t, MathGroup)]
    assert group_tex(formula) == 'x{i}'
    box, _ = formula_box_of(formula)
    x, i = all_atoms(box)
    pos = positions(box)
    assert pos[i][1] + i.height == pos[x][1] + x.height


# ---------------------------------------------------------------------
# Math elements standing alone in the text
# ---------------------------------------------------------------------

def elements_box(*texels, width=300):
    """The row's boxes of a paragraph of texels."""
    records = flat(generate(doc(par(*texels)), width=width)[0])
    return [box for row, *_ in records for box in row.childs]


def test_M_49():
    "M-49: a root, a fraction, an index alone in the text: set (their "
    "places in math); the index like super-/subscript text (its size and "
    "shift), its content in math; an integral sign is a plain character"
    from ..formulas.texels import Root, Fraction
    from ..formulas.boxes import ElementBox, ScriptBox
    from ..core.styles import VPOS_SCALE, VPOS_RAISE, VPOS_LOWER
    font = math_font()
    boxes = elements_box('a ', Root(Text('x')), ' b ',
                         Fraction(Text('1'), Text('2')), ' c',
                         MathGroup(Text('n'), 'sup'), ' \u222b',
                         MathGroup(Text('0'), 'sub'))
    found = [b for b in boxes if isinstance(b, (ElementBox, ScriptBox))]
    root, fraction, up, down = found
    x, = all_atoms(root)
    assert x.gid == font.get_nominal_glyph(0x1D465)  # math italic
    n, = all_atoms(up)
    zero, = all_atoms(down)
    assert n.gid == font.get_nominal_glyph(0x1D45B)
    assert abs(n.size - x.size * VPOS_SCALE) < 1e-6
    pos_up, pos_down = positions(up), positions(down)
    raised = up.height - (pos_up[n][1] + n.height)  # its baseline
    lowered = pos_down[zero][1] + zero.height - down.height
    assert abs(raised - VPOS_RAISE * n.size) < 1e-6
    assert abs(lowered - VPOS_LOWER * zero.size) < 1e-6
    for box in found:
        assert not box.can_leftappend()


def test_M_50():
    "M-50: Markdown export of elements alone in the text: $...$, an index "
    "after the text it belongs to"
    from ..io.mdfilter import _load_mistune, _doc_to_md, _check_md
    from ..formulas.texels import Root
    document = _load_mistune('')
    document.textmodel.texel = Group([Text('a '), Root(Text('x')),
                                      Text(' and x'),
                                      MathGroup(Text('2'), 'sup'), NL])
    assert _doc_to_md(document) == 'a $\\sqrt{x}$ and x$^{2}$\n'
    assert _check_md(document) == []


def test_M_51():
    "M-51: the Math panel and the controller in a root alone in the "
    "text: the root's rows, Alt+Up wraps; "
    "Integral outside math gets a formula, Root none"
    from ..formulas.texels import Root
    from ..formulas.controller import FormulaController
    from .test_code import frame_with
    from .guitest import close, pick
    frame = frame_with(Group([Text('a '), Root(Text('xy')), Text(' b'),
                              NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        j = model.get_text().index('xy')
        editor.set_index(j + 1)
        editor.set_index(j + 2, extend=True)  # y
        panel.update()
        assert path_names(panel) == ['Root']
        assert rows_shown(panel) == ['degree', 'group']
        assert isinstance(editor.controller, FormulaController)
        editor.controller.handle_action('move_par_up', False)
        assert formulas_in(model) == ['\\sqrt{x^{y}}']
        editor.set_index(model.get_text().index(' b') + 2)
        pick(panel.buttons, r'\int_{}^{}')
        pick(panel.buttons, r'\sqrt{}')  # in the formula
        editor.set_index(0)
        pick(panel.buttons, r'\sqrt{}')  # alone
        assert formulas_in(model) == ['\\sqrt{}', '\\sqrt{x^{y}}',
                                      '\\int_{\\sqrt{}}^{}']
    finally:
        close(frame)


def test_M_52():
    "M-52: the frame: the cursor's place also in an element alone in the "
    "text (found in the row)"
    from ..formulas.texels import Root
    from ..formulas.boxes import MathList, place_at
    boxes = elements_box('a ', Root(Text('x')))
    root = boxes[1]
    radicand = [b for b in positions(root) if type(b) is MathList][0]
    assert place_at(root, 1, 0, 0)[2] is radicand


# ---------------------------------------------------------------------
# Groups (develnotes/math_group_concept.md), step 1: a formula's pos
# ---------------------------------------------------------------------

def test_M_53():
    "M-53: a formula has a pos (None: a group, unknown values: None): in "
    "math raised like an index (the same layout, LaTeX ^{...}), alone in "
    "the text like superscript text; the file format keeps it"
    from ..io.texeltreeformat import serialize, parse
    from ..formulas.boxes import ScriptBox
    from ..textmodel.texeltree import grouped
    assert [MathGroup(None, pos).pos for pos in (None, 'sup', 'up')] \
        == [None, 'sup', None]
    as_index = index_formula('x', ('sup', '2'))
    as_formula = MathGroup(grouped([Text('x'), MathGroup(Text('2'), 'sup')]))
    assert group_tex(as_formula) == group_tex(as_index) == 'x^{2}'
    box1, _ = formula_box_of(as_index)
    box2, _ = formula_box_of(as_formula)
    xy1 = [positions(box1)[a] for a in all_atoms(box1)]
    xy2 = [positions(box2)[a] for a in all_atoms(box2)]
    assert xy1 == xy2
    assert group_tex(MathGroup(grouped([Text('x'), MathGroup(Text('2'))]))) \
        == 'x{2}'
    boxes = elements_box('mc', MathGroup(Text('2'), 'sup'))
    assert isinstance(boxes[1], ScriptBox)
    from ..formulas.latex import element_tex
    assert element_tex(MathGroup(Text('2'), 'sup')) == '^{2}'  # (x$^{2}$)
    for pos in (None,) + POSITIONS:
        formula = MathGroup(Text('y'), pos)
        root, _, _ = parse(serialize(Group([formula, NL])))
        found, = [t for t in root.childs if isinstance(t, MathGroup)]
        assert found.pos == pos
    assert 'pos' not in serialize(Group([MathGroup(Text('y')), NL]))



# ---------------------------------------------------------------------
# Groups, step 2: up/down on groups, ungrouping, the panel
# ---------------------------------------------------------------------

def test_M_54():
    "M-54: down on a superscript: a group (level 0) - another down: a "
    "subscript; up in a group of level 0 without a selection inserts an "
    "empty superscript (the group is not raised)"
    from ..formulas.commands import step_index
    from .test_code import frame_with
    from .guitest import close
    frame = frame_with(index_formula('x', ('sup', '2')))
    try:
        editor, model = frame.editor, frame.document.textmodel
        editor.set_index(model.get_text().index('2'))
        step_index(editor, -1)
        assert formulas_in(model) == ['x{2}']
        step_index(editor, -1)
        assert formulas_in(model) == ['x_{2}']
        editor.set_index(model.get_text().index('x') + 1)
        step_index(editor, 1)
        editor.insert_text('n')
        assert formulas_in(model) == ['x^{n}_{2}']
    finally:
        close(frame)


def test_M_55():
    "M-55: ungrouping: the button Ungroup (the group's content selected), "
    "Backspace at a group's start, Delete at its end - its content stays; "
    "an empty group is deleted; a formula in the text ungrouped: its "
    "content becomes text"
    from ..textmodel.texeltree import grouped
    from .test_code import frame_with
    from .guitest import close, press
    formula = MathGroup(grouped([Text('x+'), MathGroup(Text('ab')),
                               MathGroup(None, 'sup')]))
    frame = frame_with(Group([Text('a '), formula, NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        j = model.get_text().index('ab')
        editor.set_index(j)
        editor.set_index(j + 2, extend=True)
        panel.update()
        press(panel.segments['group'], 'ungroup')
        assert formulas_in(model) == ['x+ab^{}']
        editor.undo()
        editor.set_index(j)  # at the group's start
        editor.controller.handle_action('del_left', False)
        assert formulas_in(model) == ['x+ab^{}']
        editor.undo()
        editor.set_index(j + 2)  # at its end
        editor.controller.handle_action('delete', False)
        assert formulas_in(model) == ['x+ab^{}']
        k = model.get_text().index('ab') + 3  # in the empty superscript
        editor.set_index(k)
        editor.controller.handle_action('del_left', False)
        assert formulas_in(model) == ['x+ab']
        editor.set_index(model.get_text().index('x'))  # the formula
        editor.controller.handle_action('del_left', False)
        assert formulas_in(model) == []
        assert 'a x+ab' in model.get_text()
    finally:
        close(frame)


def test_M_56():
    "M-56: the path names the math elements around the cursor: groups by "
    "where they are - Formula (in the text), Group (in math), "
    "Superscript/Subscript -, Root ...; the rows of the innermost one; "
    "Ungroup disabled without a selection (M-72)"
    from ..textmodel.texeltree import grouped
    from ..formulas.texels import Root
    from .test_code import frame_with
    from .guitest import close
    formula = MathGroup(grouped([Text('x'), MathGroup(Text('ab')),
                               MathGroup(Text('c'), 'sup'), Root(Text('r'))]))
    frame = frame_with(Group([Text('a '), formula, NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        text = frame.document.textmodel.get_text()
        expected = ((text.index('x'), ['Formula']),
                    (text.index('ab'), ['Formula', 'Group']),
                    (text.index('c'), ['Formula', 'Superscript']),
                    (text.index('r'), ['Formula', 'Root']),
                    (text.index('a '), []))
        for j, names in expected:
            editor.set_index(j)
            panel.update()
            assert path_names(panel) == names
            assert ('degree' in rows_shown(panel)) == (names[-1:] == ['Root'])
            assert 'ungroup' in panel.segments['group'].disabled
    finally:
        close(frame)


# ---------------------------------------------------------------------
# Groups, step 5: a group of one atom has its class
# ---------------------------------------------------------------------

def group_formula(*items):
    """A MathGroup of strings: each a group (level 0)."""
    from ..textmodel.texeltree import grouped
    return MathGroup(grouped([MathGroup(Text(item)) for item in items]))


def test_M_57():
    "M-57: a group of exactly one atom has its class (Word): a + b = c "
    "typed as groups is spaced like a+b=c; a group of more is an ord "
    "(TeX); a bin group at the start is an ord (-x)"
    from ..formulas.layout import item_class
    plain, _ = formula_box_of(MathGroup.from_text('a+b=c'))
    groups, _ = formula_box_of(group_formula('a', '+', 'b', '=', 'c'))
    pos1, pos2 = positions(plain), positions(groups)
    xs1 = [pos1[a][0] for a in all_atoms(plain)]
    xs2 = [pos2[a][0] for a in all_atoms(groups)]
    assert len(xs1) == len(xs2) == 5
    assert all(abs(x1 - x2) < 1e-6 for x1, x2 in zip(xs1, xs2))
    assert [item_class(MathGroup(Text(t))) for t in ('+', '=', 'x', 'a+b')] \
        == ['bin', 'rel', 'ord', 'ord']
    assert item_class(MathGroup(None)) == 'ord'
    box, _ = formula_box_of(group_formula('-', 'x'))
    m, x = all_atoms(box)
    pos = positions(box)
    assert abs(pos[x][0] - pos[m][0] - m.width) < 1e-6  # no bin space


# ---------------------------------------------------------------------
# Groups, step 6: Space leaves a group (a new one after it)
# ---------------------------------------------------------------------

def press(editor, code, shift=False):
    """Press the key code: the controller's answer (True: handled)."""
    from types import SimpleNamespace
    event = SimpleNamespace(GetKeyCode=lambda: code,
                            GetUnicodeKey=lambda: code,
                            ControlDown=lambda: False,
                            ShiftDown=lambda: shift)
    return editor.controller.on_key(code, event)


def space(editor):
    return press(editor, ord(' '))


def test_M_58():
    "M-58: Space in an inner group (an index, a group in math): a new "
    "empty group after it, the cursor in it; in an empty group, directly "
    "in a formula or in a fraction's place: nothing (as in LaTeX); in a "
    "text run: a plain space"
    from ..textmodel.texeltree import grouped
    from ..formulas.texels import Fraction
    from .test_code import frame_with
    from .guitest import close
    formula = MathGroup(grouped([
        Text('x'), MathGroup(Text('n+1'), 'sup'), Text('a'),
        Fraction(Text('p'), Text('q')), MathGroup(None),
        MathGroup(Text(' for all '), kind='text')]))
    frame = frame_with(Group([Text('t '), formula, NL]))
    try:
        editor, model = frame.editor, frame.document.textmodel
        text = model.get_text()
        before = formulas_in(model)
        for j in (text.index('a', text.index('n+1')), text.index('p') + 1,
                  text.index('q') + 3):  # formula, numerator, empty group
            editor.set_index(j)
            assert space(editor)  # handled: nothing
            assert formulas_in(model) == before
        editor.set_index(text.index('all'))
        assert not space(editor)  # a plain space (typed by the canvas)
        editor.set_index(text.index('n+1') + 3)  # end of the superscript
        assert space(editor)
        editor.insert_text('y')
        assert formulas_in(model)[0].startswith('x^{n+1}{y}a')
    finally:
        close(frame)


# ---------------------------------------------------------------------
# Groups, step 7a: Tab completes \name, Shift-Tab replaces it
# ---------------------------------------------------------------------

def tab(word, shift=False, times=1, **attributes):
    """Type word after x in a formula (with the attributes), then Tab
    (Shift-Tab) times: (handled, the formula's text, the LaTeX, the text
    after one undo)."""
    from .test_code import frame_with
    from .guitest import close
    formula = MathGroup(Text('x'), **attributes)
    frame = frame_with(Group([Text('t '), formula, NL]))
    try:
        editor, model = frame.editor, frame.document.textmodel
        editor.set_index(model.get_text().index('x') + 1)
        editor.insert_text(word)
        for i in range(times):
            handled = press(editor, wx.WXK_TAB, shift)
        content = model.get_text().split('t ', 1)[1].split('\n')[1]
        latex = formulas_in(model)
        editor.undo()
        undone = model.get_text().split('t ', 1)[1].split('\n')[1]
        return handled, content, latex, undone
    finally:
        close(frame)


def test_M_59():
    "M-59: Tab completes \\name strictly as in Bash: one command - its "
    "name, several - their common start, none or no \\name - nothing; "
    "it never replaces; in a text run it is not handled"
    assert tab('\\alp')[:2] == (True, 'x\\alpha')
    assert tab('\\alp', times=2)[1] == 'x\\alpha'  # (one: no list)
    assert tab('\\sub')[1] == 'x\\subset'
    assert tab('\\in')[1] == 'x\\in'  # in, inf, infty, int
    assert tab('\\nosuch')[1] == 'x\\nosuch'
    assert tab('')[:2] == (True, 'x')  # no tab character in math
    assert not tab('\\alp', kind='text')[0]


def test_M_60():
    "M-60: Shift-Tab replaces \\name: a whole command or the start of "
    "only one, in one undo step, in the style of the name; a name gets "
    "the kind name, \\frac and \\sqrt insert a fraction and a root"
    handled, text, latex, undone = tab('\\in', shift=True)
    assert handled and text == 'x\u2208' and undone == 'x\\in'
    assert tab('\\alp', shift=True)[1] == 'x\u03b1'
    assert tab('\\i', shift=True)[1] == 'x\\i'  # ambiguous
    assert tab('\\sin', shift=True)[2] == ['x\\sin']
    assert tab('\\beta', shift=True, variant='bold')[2] \
        == ['\\mathbf{x\u03b2}']
    assert tab('\\frac', shift=True)[2][0] == 'x\\frac{}{}'
    assert tab('\\sqrt', shift=True)[2][0] == 'x\\sqrt{}'


def test_M_61():
    "M-61: the commands' characters: one each (\\qquad two), with their "
    "atom class; "
    "the Greek symbol variants (phi, epsilon ...) italic as the letters; "
    "LaTeX's short forms (le, ne ...) and other names (lvert ...)"
    from ..formulas.symbols import SYMBOLS
    from ..formulas.chars import char_class, math_char
    assert all(len(char) == 1 for name, char in SYMBOLS.items()
               if name != 'qquad')
    assert SYMBOLS['qquad'] == 2 * SYMBOLS['quad']
    assert char_class(SYMBOLS['setminus']) == 'bin'
    assert char_class(SYMBOLS['mapsto']) == 'rel'
    assert char_class(SYMBOLS['sum']) == 'op'
    assert math_char(SYMBOLS['phi']) == 0x1D719  # italic phi symbol
    assert math_char(SYMBOLS['varphi']) == 0x1D711  # italic phi
    for short, name in (('le', 'leq'), ('ge', 'geq'), ('ne', 'neq'),
                        ('gets', 'leftarrow'), ('land', 'wedge'),
                        ('lor', 'vee'), ('lnot', 'neg'),
                        ('varnothing', 'emptyset'), ('lvert', 'vert'),
                        ('rvert', 'vert'), ('lVert', 'Vert'),
                        ('rVert', 'Vert')):
        assert SYMBOLS[short] == SYMBOLS[name]  # LaTeX's short forms


# ---------------------------------------------------------------------
# Groups, step 7b: the list of matching commands
# ---------------------------------------------------------------------

def test_M_62():
    "M-62: a Tab that completes nothing with several matching commands "
    "shows them in a list, for display only; any key, a click or "
    "scrolling in the text closes it"
    from .test_code import frame_with
    from .guitest import close
    from ..formulas.commands import completions
    from ..formulas.popup import CommandList
    frame = frame_with(Group([Text('t '), MathGroup(Text('x')), NL]))
    try:
        editor, model = frame.editor, frame.document.textmodel
        editor.set_index(model.get_text().index('x') + 1)
        editor.insert_text('\\in')
        names = completions(editor)
        assert names == ['in', 'inf', 'infty', 'int']
        for event in (wx.KeyEvent(wx.wxEVT_KEY_DOWN),
                      wx.MouseEvent(wx.wxEVT_LEFT_DOWN),  # (moves the cursor)
                      wx.MouseEvent(wx.wxEVT_MOUSEWHEEL)):
            popup = CommandList(frame.canvas, names)
            assert popup.text.GetLabel().split('\n')[3] == 'int  \u222b'
            frame.canvas.GetEventHandler().ProcessEvent(event)
            assert popup.closed
        editor.set_index(model.get_text().index('\\in') + 3)
        editor.insert_text('a')
        assert completions(editor) == []  # (none matching)
    finally:
        close(frame)


# ---------------------------------------------------------------------
# Brackets (develnotes/math_fence_concept.md), step 1: model, file, LaTeX
# ---------------------------------------------------------------------

def test_M_63():
    "M-63: brackets: a container [NL, content, NL] with the attributes "
    "left, right and size (copies by set_*); LaTeX \\left( \\right), "
    "without a bracket \\left., fixed sizes \\bigl( \\bigr); the file "
    "format keeps them, the defaults not written"
    from ..io.texeltreeformat import serialize, parse
    from ..formulas.texels import Fence
    fence = Fence(Text('a'))
    assert length(fence) == 3 and length(Fence()) == 2
    assert (fence.left, fence.right, fence.size) == ('(', ')', 'auto')
    other = fence.set_left('[').set_size('Big')
    assert (other.left, other.size, fence.left) == ('[', 'Big', '(')
    cases = ((fence, '\\left(a\\right)'),
             (fence.set_left('').set_right('|'), '\\left.a\\right|'),
             (fence.set_left('{').set_right('}'), '\\left\\{a\\right\\}'),
             (fence.set_left('⟨').set_right('⟩'),
              '\\left\\langle a\\right\\rangle'),
             (fence.set_size('normal'), '(a)'),
             (fence.set_left('').set_size('normal'), 'a)'),
             (fence.set_left('[').set_size('big'), '\\bigl[a\\bigr)'),
             (fence.set_left('').set_size('Bigg'), '\\Biggl.a\\Biggr)'))
    for elem, tex in cases:
        formula = MathGroup(Group([Text('x'), elem, Text('+y')]))
        assert group_tex(formula) == 'x' + tex + '+y', \
            (group_tex(formula), tex)
        root, _, _ = parse(serialize(Group([formula, NL])))
        found, = [t for t in root.childs if isinstance(t, MathGroup)]
        assert group_tex(found) == group_tex(formula)
    assert 'left' not in serialize(Group([MathGroup(Group([fence])), NL]))
    from ..io.mdfilter import _formula_runs
    assert None not in _formula_runs(Group([fence]))  # (not foreign)


# ---------------------------------------------------------------------
# Brackets, step 2: layout
# ---------------------------------------------------------------------

def fence_box_of(content, **attributes):
    """The formula box of x and a fence of content (a texel or text),
    its ElementBox, the positions."""
    from ..formulas.texels import Fence
    from ..formulas.boxes import ElementBox
    if isinstance(content, str):
        content = Text(content)
    fence = Fence(content)
    for key, value in attributes.items():
        fence = getattr(fence, 'set_' + key)(value)
    box, _ = formula_box_of(MathGroup(Group([Text('x'), fence])))
    pos = positions(box)
    found = [b for b in pos if isinstance(b, ElementBox)][0]
    return box, found, pos


def test_M_64():
    "M-64: brackets around the content: auto - centred on the math axis, "
    "as tall as the content (TeX's tolerance), a taller variant for a "
    "fraction; fixed sizes big < Big < bigg < Bigg, at least 0.85, 1.15, "
    "1.45, 1.75 em; normal: the plain glyph; none: a small gap"
    from ..formulas.texels import Fraction
    from ..formulas.chars import C
    from ..formulas.boxes import ElementBox
    font = math_font()
    box, fence, pos = fence_box_of('a')
    x, a = all_atoms(box)
    size = a.size
    s = size / font.face.upem
    axis = font.get_math_constant(C.AXIS_HEIGHT) * s
    line = pos[a][1] + a.height  # the baseline
    left, right = [box for box, _, _ in fence.marks]
    for sign in (left, right):
        top = line - pos[sign][1]  # its top above the baseline
        middle = top - (sign.height + sign.depth) / 2
        assert abs(middle - axis) < 0.5, (middle, axis)
    assert pos[left][0] + left.width <= pos[a][0]
    assert pos[right][0] >= pos[a][0] + a.width
    _, tall, _ = fence_box_of(Fraction(Text('1'), Text('2')))
    content = [b for b in positions(tall)  # (the fraction)
               if isinstance(b, ElementBox) and b is not tall][0]
    delta = max(content.height - axis, content.depth + axis)
    need = max(2 * delta * 0.901, 2 * delta - 0.5 * size)
    sign = tall.marks[0][0]
    total = sign.height + sign.depth
    assert total >= need - 1e-6
    assert total > left.height + left.depth
    totals = []
    for name, em in (('big', 0.85), ('Big', 1.15), ('bigg', 1.45),
                     ('Bigg', 1.75)):
        _, fixed, _ = fence_box_of('a', size=name)
        sign = fixed.marks[0][0]
        totals.append(sign.height + sign.depth)
        assert totals[-1] >= em * size - 1e-6
    assert totals == sorted(set(totals))  # (each taller)
    _, normal, _ = fence_box_of('a', size='normal')
    paren = font.get_nominal_glyph(ord('('))
    assert normal.marks[0][0].glyphs == [(paren, 0, 0)]
    _, none, _ = fence_box_of('a', left='')
    gap = none.marks[0][0]
    assert gap.glyphs == [] and abs(gap.width - 0.12 * size) < 1e-6


def test_M_65():
    "M-65: brackets alone in the text: set; to the left like an opening "
    "bracket, to the right like a closing one (as Word and MathML, not "
    "TeX's inner): f(x) without a space, a bin after them a bin"
    from ..formulas.texels import Fence
    from ..formulas.boxes import ElementBox
    from ..formulas.layout import item_class
    boxes = elements_box('a ', Fence(Text('x')), ' b')
    assert [b for b in boxes if isinstance(b, ElementBox)]
    assert item_class(Fence(Text('x'))) == 'fence'
    box, fence, pos = fence_box_of('a')
    x = all_atoms(box)[0]
    assert abs(pos[fence][0] - (pos[x][0] + x.width)) < 1e-6  # f(x)
    box, _ = formula_box_of(MathGroup(Group([Fence(Text('a')),
                                             Text('+b')])))
    pos = positions(box)
    fence = [b for b in pos if isinstance(b, ElementBox)][0]
    plus = all_atoms(box)[1]
    gap = pos[plus][0] - (pos[fence][0] + fence.width)
    assert abs(gap - 4 * plus.size / 18) < 1e-6  # medium: a bin


# ---------------------------------------------------------------------
# Brackets, step 3: inserting, the panel, removing
# ---------------------------------------------------------------------

def test_M_66():
    "M-66: the palette's Brackets: the selection becomes the content, "
    "the cursor after it; outside math alone in the text. The panel: "
    "Element: Brackets with Left, Right, Height (only there), changing "
    "the brackets in one undo step, the cursor kept; any bracket on "
    "either side, another character: no choice"
    from ..formulas.commands import set_attributes
    from .test_code import frame_with
    from .guitest import close, choose, pick
    from ..formulas.texels import Fence, elements
    frame = frame_with(Group([Text('a '), MathGroup(Text('2x+1')), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        j = model.get_text().index('x+1')
        editor.set_index(j)
        editor.set_index(j + 3, extend=True)
        pick(panel.buttons, r'\left(\right)')
        assert formulas_in(model) == ['2\\left(x+1\\right)']
        editor.insert_text('y')
        assert formulas_in(model) == ['2\\left(x+1y\\right)']
        panel.update()
        assert path_names(panel) == ['Formula', 'Brackets']
        assert rows_shown(panel) == ['left', 'right', 'size']
        for key, value in (('left', '['), ('right', 'None'), ('size', 'Big')):
            choose(panel.choices[key], value)
        assert formulas_in(model) == ['2\\Bigl[x+1y\\Bigr.']
        editor.insert_text('z')  # (the cursor kept in the content)
        assert formulas_in(model) == ['2\\Bigl[x+1yz\\Bigr.']
        editor.undo()  # z
        editor.undo()  # the height
        assert formulas_in(model) == ['2\\left[x+1y\\right.']
        editor.set_index(model.get_text().index('x+1y'))
        choice = panel.choices['right']
        choose(choice, '[')  # (an opening one on the right)
        assert formulas_in(model) == ['2\\left[x+1y\\right[']
        set_attributes(editor, Fence, right='/')
        panel.update()
        assert choice.GetSelection() == wx.NOT_FOUND
        editor.set_index(model.get_text().index('a '))
        panel.update()
        assert rows_shown(panel) == []
        pick(panel.buttons, r'\left(\right)')  # alone in the text
        editor.insert_text('t')
        assert any(isinstance(t, Fence) for t in elements(model.texel))
        assert formulas_in(model)[0] == '\\left(t\\right)'
    finally:
        close(frame)


def test_M_67():
    "M-67: Backspace at the start or Delete at the end of the brackets' "
    "content removes the brackets, the content stays (selected); empty "
    "brackets disappear"
    from .test_code import frame_with
    from .guitest import close
    from ..formulas.texels import Fence
    formula = MathGroup(Group([Text('x'), Fence(Text('ab')),
                               Fence(None)]))
    frame = frame_with(Group([Text('t '), formula, NL]))
    try:
        editor, model = frame.editor, frame.document.textmodel
        j = model.get_text().index('ab')
        editor.set_index(j)
        editor.controller.handle_action('del_left', False)
        assert formulas_in(model) == ['xab\\left(\\right)']
        assert sorted(editor.selection) == [j - 1, j + 1]
        editor.undo()
        editor.set_index(j + 2)
        editor.controller.handle_action('delete', False)
        assert formulas_in(model) == ['xab\\left(\\right)']
        j = model.get_text().index('ab') + 2  # in the empty brackets
        editor.set_index(j + 1)
        editor.controller.handle_action('del_left', False)
        assert formulas_in(model) == ['xab']
    finally:
        close(frame)


# ---------------------------------------------------------------------
# Box properties (develnotes/math_box_concept.md): kind and variant
# are attributes of groups
# ---------------------------------------------------------------------

def test_M_68():
    "M-68: kind and variant attributes of a group, inherited by inner "
    "groups (and elements); LaTeX by the group; the file format keeps "
    "them; character styles mathkind/mathvariant have no effect"
    from ..io.texeltreeformat import serialize, parse
    from ..formulas.texels import Fraction
    from ..formulas.layout import item_class
    font = math_font()
    inner = MathGroup(Text('b'), variant='normal')
    formula = MathGroup(Group([Text('a'), inner,
                               Fraction(Text('c'), Text('d'))]),
                        variant='bold')
    assert (formula.kind, formula.variant, inner.variant) \
        == (None, 'bold', 'normal')
    assert group_tex(formula) == '\\mathbf{a\\mathrm{b}\\frac{c}{d}}'
    box, _ = formula_box_of(formula)
    a, b, c, d = all_atoms(box)
    assert a.gid == font.get_nominal_glyph(0x1D41A)  # bold a
    assert b.gid == font.get_nominal_glyph(ord('b'))  # normal b
    assert c.gid == font.get_nominal_glyph(0x1D41C)  # bold c (inherited)
    root, _, _ = parse(serialize(Group([formula, NL])))
    found, = [t for t in root.childs if isinstance(t, MathGroup)]
    assert group_tex(found) == group_tex(formula)
    assert 'variant' in serialize(Group([formula, NL]))
    assert item_class(MathGroup(Text('+'), kind='text')) == 'ord'
    assert item_class(MathGroup(Text('sin'), kind='name')) == 'op'
    styled = MathGroup(Text('x', Style(mathvariant='bold',
                                       mathkind='name')))
    assert group_tex(styled) == 'x'
    x, = all_atoms(formula_box_of(styled)[0])
    assert x.gid == font.get_nominal_glyph(0x1D465)  # italic


def test_M_69():
    "M-69: the Math panel without a selection: Kind and Variant set the "
    "box at the cursor (the formula, or the group around the cursor); a "
    "selection that is a group's content: that group"
    from .test_code import frame_with
    from .guitest import close, choose, pick
    formula = MathGroup(Group([Text('x+'), MathGroup(Text('R'))]))
    frame = frame_with(Group([Text('t '), formula, NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('R'))
        panel.update()
        pick(panel.change, r'\mathbb{}')
        assert formulas_in(model) == ['x+\\mathbb{R}']
        editor.set_index(model.get_text().index('x'))
        panel.update()
        pick(panel.change, r'\mathbf{}')
        assert formulas_in(model) == ['\\mathbf{x+\\mathbb{R}}']
        j = model.get_text().index('R')
        editor.set_index(j)
        editor.set_index(j + 1, extend=True)  # the group's content
        panel.update()
        assert panel.change.chosen == r'\mathbb{}'
        choose(panel.choices['kind'], 'Text')
        assert formulas_in(model) == ['\\mathbf{x+\\mathbb{\\text{R}}}']
    finally:
        close(frame)


def test_M_70():
    "M-70: Shift-Tab on \\mathbf, \\mathbb ... \\text, \\operatorname: an "
    "empty group with that variant or kind, the cursor in it; Tab "
    "completes these names too"
    from ..formulas.commands import command_names
    from .test_code import frame_with
    from .guitest import close
    assert {'mathbf', 'mathbb', 'text', 'operatorname'} \
        <= set(command_names())
    assert tab('\\mathb')[1] == 'x\\mathb'  # mathbb, mathbf
    for command, latex in (('\\mathbf', '\\mathbf{v}'),
                           ('\\mathbb', '\\mathbb{v}'),
                           ('\\mathrm', '\\mathrm{v}'),
                           ('\\text', '\\text{v}'),
                           ('\\operatorname', '\\operatorname{v}')):
        frame = frame_with(Group([Text('t '), MathGroup(Text('x')), NL]))
        try:
            editor, model = frame.editor, frame.document.textmodel
            editor.set_index(model.get_text().index('x') + 1)
            editor.insert_text(command)
            press(editor, wx.WXK_TAB, True)
            editor.insert_text('v')
            assert formulas_in(model) == ['x' + latex], command
        finally:
            close(frame)


def test_M_71():
    "M-71: the button Group: the selection becomes a new group, still "
    "selected (when enabled: M-72)"
    from .test_code import frame_with
    from .guitest import close, press
    frame = frame_with(Group([Text('t '), MathGroup(Text('a+b+c')), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        j = model.get_text().index('a+b')
        editor.set_index(j)
        editor.set_index(j + 3, extend=True)
        panel.update()
        press(panel.segments['group'], 'group')
        assert formulas_in(model) == ['{a+b}+c']
        assert sorted(editor.selection) == [j + 1, j + 4]
    finally:
        close(frame)


def test_M_72():
    "M-72: Group enabled only with a selection in math (not across "
    "container borders), not a group's whole content ({{x}}); Ungroup "
    "only with a group's whole content selected, for an empty group the "
    "cursor in it"
    from ..textmodel.texeltree import grouped
    from .test_code import frame_with
    from .guitest import close
    formula = MathGroup(grouped([Text('x+'), MathGroup(Text('ab')),
                               MathGroup(None, 'sup')]))
    frame = frame_with(Group([Text('t '), formula, NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        text = frame.document.textmodel.get_text()
        i, j = text.index('x'), text.index('ab')
        empty = j + 4  # in the empty superscript

        def states(j1, j2):
            editor.set_index(j2)
            editor.selection = j1, j2
            panel.update()
            return tuple(
                'group' in rows_shown(panel)
                and key not in panel.segments['group'].disabled
                for key in ('group', 'ungroup'))
        assert states(j + 1, j + 1) == (False, False)  # a cursor
        assert states(j, j + 1) == (True, False)  # a part of 'ab'
        assert states(j, j + 2) == (False, True)  # all of 'ab'
        assert states(i, i + 1) == (True, False)  # a part of the formula
        assert states(i, empty + 1) == (False, True)  # all of it
        assert states(j + 1, empty) == (False, False)  # across borders
        assert states(empty, empty) == (False, True)  # an empty group
        assert states(0, 1) == (False, False)  # text
    finally:
        close(frame)


def test_M_73():
    "M-73: a click on a name in the path selects that element's content "
    "and shows its rows (Ungroup enabled); Position on a selection that "
    "is no group's content makes a new group; raising and lowering keep "
    "the group's kind"
    from ..textmodel.texeltree import grouped
    from ..formulas.texels import Root
    from .test_code import frame_with
    from .guitest import close, choose, click_button, press
    formula = MathGroup(grouped([Text('x'),
                                 MathGroup(Root(Text('r')), 'sup')]))
    frame = frame_with(Group([Text('a '), formula, NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('r'))
        panel.update()
        assert path_names(panel) == ['Formula', 'Superscript', 'Root']
        click_button(panel.crumbs[1][1])
        assert path_names(panel) == ['Formula', 'Superscript']
        assert rows_shown(panel) == ['position', 'kind', 'mathstyle',
                                     'group']
        assert 'ungroup' not in panel.segments['group'].disabled
        press(panel.segments['group'], 'ungroup')
        assert formulas_in(model) == ['x\\sqrt{r}']
        j = model.get_text().index('x')
        editor.set_index(j)
        editor.set_index(j + 1, extend=True)
        press(panel.segments['position'], 'sub')
        assert formulas_in(model) == ['_{x}\\sqrt{r}']
        choose(panel.choices['kind'], 'Name')
        editor.controller.handle_action('move_par_up', False)
        assert formulas_in(model) == ['\\operatorname{x}\\sqrt{r}']
    finally:
        close(frame)


def test_M_74():
    "M-74: Position over and under: a limit (\\limits after an operator, "
    "else \\overset); the path names it; lowering a limit over (raising "
    "one under) puts it on the baseline, raising it further does nothing; "
    "a space after an operator before a letter (\\sum x)"
    from ..textmodel.texeltree import grouped
    from .test_code import frame_with
    from .guitest import close, press
    formula = MathGroup(grouped([Text('\u2211x'), MathGroup(Text('k'),
                                                         'sub')]))
    frame = frame_with(Group([Text('a '), formula, NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('k'))
        panel.update()
        press(panel.segments['position'], 'under')
        assert formulas_in(model) == ['\\sum \\underset{k}{x}']
        assert path_names(panel) == ['Formula', 'Under']
        assert pressed(panel) == ['under']
        editor.controller.handle_action('move_par_down', False)
        assert formulas_in(model) == ['\\sum \\underset{k}{x}']
        editor.controller.handle_action('move_par_up', False)
        assert formulas_in(model) == ['\\sum x{k}']
        press(panel.segments['position'], 'over')
        assert formulas_in(model) == ['\\sum \\overset{k}{x}']
        editor.controller.handle_action('move_par_down', False)
        assert formulas_in(model) == ['\\sum x{k}']
    finally:
        close(frame)


def test_M_75():
    "M-75: prescripts (presup, presub) follow their base in the text, "
    "set before it, right-aligned, the base moved right by the wider; "
    "LaTeX {}_{a}^{b}x; Position sets them, raising a presub (lowering a "
    "presup) puts it on the baseline"
    from ..textmodel.texeltree import grouped
    from .test_code import frame_with
    from .guitest import close, press
    assert group_tex(index_formula('x', ('presub', 'a'), ('presup', 'b'))) \
        == '{}_{a}^{b}x'
    assert group_tex(index_formula('x', ('sup', '2'), ('presup', '14'))) \
        == '{}^{14}x^{2}'
    box, _ = formula_box_of(index_formula('y', 'x', ('presub', 'a'),
                                          ('presup', 'bb'), ('sup', '2')))
    y, x, a, b1, b2, two = all_atoms(box)
    pos = positions(box)
    assert abs(pos[b1][0] - (pos[y][0] + y.width)) < 1e-6  # (the wider)
    assert abs(pos[x][0] - (pos[b2][0] + b2.width)) < 1e-6
    assert abs(pos[a][0] + a.width - pos[x][0]) < 1e-6  # right-aligned
    assert pos[b1][1] + b1.height < pos[x][1] + x.height  # raised
    assert pos[a][1] + a.height > pos[x][1] + x.height  # lowered
    assert pos[two][0] >= pos[x][0] + x.width
    formula = MathGroup(grouped([Text('C'), MathGroup(Text('6'), 'sub')]))
    frame = frame_with(Group([Text('a '), formula, NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('6'))
        panel.update()
        press(panel.segments['position'], 'presub')
        assert formulas_in(model) == ['{}_{6}C']
        assert path_names(panel) == ['Formula', 'Presubscript']
        editor.controller.handle_action('move_par_down', False)
        assert formulas_in(model) == ['{}_{6}C']
        editor.controller.handle_action('move_par_up', False)
        assert formulas_in(model) == ['C{6}']
    finally:
        close(frame)


def display_box_of(*texels):
    """The DisplayBox in a paragraph of texels and the rows."""
    records = flat(generate(doc(par(*texels)), width=300)[0])
    found = [box for row, *_ in records for box in row.childs
             if isinstance(box, DisplayBox)]
    return found[0], records


def test_M_76():
    "M-76: a displayed formula: the file format keeps it; LaTeX as its "
    "content, Markdown $$...$$; a row of its own, centred (a click finds "
    "the index under it); display "
    "style: a sum's sup and sub over and under it, an integral's beside, "
    "a fraction's parts farther from the rule"
    from ..textmodel.texeltree import grouped
    from ..io.texeltreeformat import serialize, parse
    from ..io.mdfilter import _load_mistune, _doc_to_md
    from ..formulas.texels import DisplayFormula, Fraction
    from ..formulas.latex import element_tex
    formula = DisplayFormula(grouped([Text('∑'), MathGroup(Text('k'), 'sub'),
                                      MathGroup(Text('n'), 'sup')]))
    root, _, _ = parse(serialize(Group([formula, NL])))
    found, = [t for t in root.childs if isinstance(t, DisplayFormula)]
    assert element_tex(found) == '\\sum_{k}^{n}'
    document = _load_mistune('')
    document.textmodel.texel = Group([Text('a'), formula, Text('b'), NL])
    assert _doc_to_md(document) == 'a$$\\sum_{k}^{n}$$b\n'
    box, records = display_box_of('a ', formula, ' b')
    assert [row.childs[0] is box for row, *_ in records] \
        == [False, True, False]
    assert box.width == 300 and abs(2 * box.indent + box.childs[1].width
                                    - 300) < 1e-6
    op, k, n = all_atoms(box)
    pos = positions(box)
    assert pos[n][1] + n.height + n.depth < pos[op][1]  # over
    assert pos[k][1] > pos[op][1] + op.height + op.depth  # under
    for j, atom in ((1, op), (3, k)):  # a click on an atom: its index
        x, y = pos[atom]
        assert box.get_index(x + 0.3 * atom.width,
                             y + atom.height / 2) == j
    box, _ = display_box_of(DisplayFormula(grouped([
        Text('∫'), MathGroup(Text('0'), 'sub')])))
    op, zero = all_atoms(box)
    assert positions(box)[zero][0] > positions(box)[op][0]  # beside
    fraction = Fraction(Text('1'), Text('2'))
    box, _ = display_box_of(DisplayFormula(fraction))
    inline, _ = formula_box_of(MathGroup(Fraction(Text('1'), Text('2'))))
    assert box.height > inline.height


def test_M_77():
    "M-77: the Math panel: Display makes the selection a displayed "
    "formula (outside math only), the path names it"
    from .test_code import frame_with
    from .guitest import close, press
    frame = frame_with(Group([Text('a x+1 b'), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        j = model.get_text().index('x')
        editor.set_index(j)
        editor.set_index(j + 3, extend=True)
        press(panel.new, 'display')
        assert formulas_in(model) == ['x+1']
        assert editor.index == j + 4  # (its end)
        panel.update()
        assert path_names(panel) == ['Display']
        press(panel.new, 'display')  # (in math: nothing)
        assert formulas_in(model) == ['x+1']
    finally:
        close(frame)


def test_M_78():
    "M-78: a displayed formula's number: counted as footnotes are (also "
    "a labelled one), shown at the right; a label instead of the count; "
    "the file format keeps it; Markdown \\tag; the panel's Number and "
    "Label"
    from ..io.texeltreeformat import serialize, parse
    from ..io.mdfilter import _load_mistune, _doc_to_md
    from ..formulas.texels import DisplayFormula, elements
    from .test_code import frame_with
    from .guitest import close, click, enter
    formulas = [DisplayFormula(Text('a'), ''), DisplayFormula(Text('b')),
                DisplayFormula(Text('c'), '*'), DisplayFormula(Text('d'), '')]
    records = flat(generate(doc(par('x', *formulas, 'y')), width=300)[0])
    boxes = [box for row, *_ in records for box in row.childs
             if isinstance(box, DisplayBox)]
    assert [box.number and box.number.text for box in boxes] \
        == ['(1)', None, '(*)', '(3)']
    root, _, _ = parse(serialize(Group(formulas + [NL])))
    assert [t.number for t in elements(root)
            if isinstance(t, DisplayFormula)] == ['', None, '*', '']
    document = _load_mistune('')
    document.textmodel.texel = Group(formulas + [NL])
    assert _doc_to_md(document) \
        == '$$a\\tag{1}$$$$b$$$$c\\tag{*}$$$$d\\tag{3}$$\n'
    frame = frame_with(Group([Text('t '), DisplayFormula(Text('x')), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('x'))
        panel.update()
        assert rows_shown(panel) == ['number', 'label']
        assert not panel.number_label.IsEnabled()
        click(panel.numbered, True)
        found = [t for t in elements(model.texel)
                 if isinstance(t, DisplayFormula)]
        assert found[0].number == ''
        enter(panel.number_label, 'A')
        found = [t for t in elements(model.texel)
                 if isinstance(t, DisplayFormula)]
        assert found[0].number == 'A'
        assert panel.numbered.GetValue() and panel.number_label.IsEnabled()
    finally:
        close(frame)


def test_M_79():
    "M-79: a group's mathstyle sets its content's level (TeX: "
    "\\displaystyle ...): display in the text - a large operator, its "
    "sub under it -, script smaller; the file format keeps it; LaTeX "
    "{\\displaystyle ...}; the panel's Math style, \\displaystyle as a "
    "command"
    from ..textmodel.texeltree import grouped
    from ..io.texeltreeformat import serialize, parse
    from ..formulas.commands import GROUPS
    from .test_code import frame_with
    from .guitest import close, choose

    def sum_formula(mathstyle):
        return MathGroup(grouped([Text('a+'), MathGroup(grouped([
            Text('∑'), MathGroup(Text('k'), 'sub')]), mathstyle=mathstyle)]))
    formula = sum_formula('display')
    assert group_tex(formula) == 'a+{\\displaystyle\\sum_{k}}'
    root, _, _ = parse(serialize(Group([formula, NL])))
    found, = [t for t in root.childs if isinstance(t, MathGroup)]
    assert group_tex(found) == group_tex(formula)
    atoms = {}
    for mathstyle in (None, 'display', 'script'):
        box, _ = formula_box_of(sum_formula(mathstyle))
        a, plus, op, k = all_atoms(box)
        atoms[mathstyle] = op, k, positions(box)
    op, k, pos = atoms[None]
    large, k2, pos2 = atoms['display']
    assert large.height + large.depth > op.height + op.depth
    assert pos2[k2][1] > pos2[large][1] + large.height + large.depth
    assert pos[k][0] > pos[op][0]  # (beside in text style)
    assert atoms['script'][0].size < op.size
    assert GROUPS['displaystyle'] == ('mathstyle', 'display')
    frame = frame_with(Group([Text('t '), MathGroup(Text('x')), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('x'))
        panel.update()
        choose(panel.choices['mathstyle'], 'Display')
        assert formulas_in(model) == ['\\displaystyle x']
    finally:
        close(frame)


def test_M_80():
    "M-80: a displayed formula's number never overlaps it: centred if "
    "there is room, else centred left of the number, else the number "
    "below"
    from ..formulas.texels import DisplayFormula
    for text, where in (('x', 'centred'), ('x' * 41, 'left'),
                        ('x' * 45, 'below'), ('x' * 50, 'below')):
        box, _ = display_box_of(DisplayFormula(Text(text), ''))
        number, content = box.number, box.childs[1].width
        right = box.indent + box.childs[0].width + content
        assert right <= box.width - number.width or where == 'below', \
            text
        centred = abs(2 * box.indent + content - 300) < 1e-6
        assert centred == (where == 'centred'), (text, box.indent)
        x, y = box.number_at
        assert x + number.width == 300, text  # (also a wider formula)
        assert (y >= box.height) == (where == 'below'), text


def test_M_81():
    "M-81: indices of the same pos don't overlap: a second prescript, or "
    "one after a pair, goes left of them, as in LaTeX {}_{b}{}_{a}x; a "
    "second limit over (under) the first, as \\overset{b}{\\overset{a}{x}}"
    from ..formulas.texels import DisplayFormula
    from ..textmodel.texeltree import grouped
    formula = index_formula('x', ('presub', 'a'), ('presub', 'b'))
    assert group_tex(formula) == '{}_{b}{}_{a}x'
    box, _ = formula_box_of(formula)
    x, a, b = all_atoms(box)
    pos = positions(box)
    assert abs(pos[a][0] + a.width - pos[x][0]) < 1e-6
    assert abs(pos[b][0] + b.width - pos[a][0]) < 1e-6
    formula = index_formula('x', ('presub', 'a'), ('presup', 'b'),
                            ('presub', 'c'))
    assert group_tex(formula) == '{}_{c}{}_{a}^{b}x'
    box, _ = formula_box_of(formula)
    x, a, b, c = all_atoms(box)
    pos = positions(box)
    assert abs(pos[b][0] + b.width - pos[x][0]) < 1e-6  # a pair
    assert abs(pos[c][0] + c.width - pos[a][0]) < 1e-6  # (a the wider)
    for kind in ('over', 'under'):
        formula = index_formula('x', (kind, 'a'), (kind, 'b'))
        box, _ = formula_box_of(formula)
        x, a, b = all_atoms(box)
        pos = positions(box)
        if kind == 'over':
            assert pos[b][1] + b.height + b.depth < pos[a][1]
        else:
            assert pos[b][1] > pos[a][1] + a.height + a.depth
    box, _ = display_box_of(DisplayFormula(grouped([
        Text('∑'), MathGroup(Text('a'), 'sup'), MathGroup(Text('b'), 'sup')])))
    op, a, b = all_atoms(box)
    pos = positions(box)
    assert pos[b][1] + b.height + b.depth < pos[a][1]


def test_M_82():
    "M-82: a name's sub in display style: under it for names with limits "
    "in LaTeX (lim, max ...), else beside it (sin); in the text beside"
    from ..formulas.texels import DisplayFormula
    from ..textmodel.texeltree import grouped

    def name_formula(name):
        return grouped([MathGroup(Text(name), kind='name'),
                        MathGroup(Text('x'), 'sub')])
    assert group_tex(MathGroup(name_formula('lim'))) == '\\lim_{x}'
    for name, under in (('lim', True), ('max', True), ('sin', False)):
        box, _ = display_box_of(DisplayFormula(name_formula(name)))
        *_, m, x = all_atoms(box)
        pos = positions(box)
        assert (pos[x][0] < pos[m][0] + m.width) == under, name
        box, _ = formula_box_of(MathGroup(name_formula(name)))
        *_, m, x = all_atoms(box)
        pos = positions(box)
        assert pos[x][0] >= pos[m][0] + m.width, name


def test_M_83():
    "M-83: LaTeX import (Markdown): every formula of test/formulas.txl "
    "comes back from its LaTeX; prescripts in columns, \\limits, "
    "\\overset; a variant around a name one group; unknown commands, "
    "environments, & and ~ as RawIcons (the braces after a command as "
    "they are, spaces kept); \\{ \\% \\backslash ...: characters, also "
    "as brackets; \\rm, \\bf ... variants up to the group's end; \\mbox, "
    "\\hbox \\text (other LaTeX in it: a RawIcon); \\root n \\of x a "
    "root; \\eqno (n), \\leqno (n) the number; # % $ and broken LaTeX: "
    "None"
    import os
    from ..io.txlio import load
    from ..formulas.texels import elements, MATH, DisplayFormula, Fence
    from ..formulas.latex import element_tex
    from ..formulas.latex import formula, display_formula
    from ..mdelements.raw import RawIcon
    from ..textmodel.texeltree import get_text
    path = os.path.join(os.path.dirname(__file__), '..', '..', 'test',
                        'formulas.txl')
    found = [t for t in elements(load(path).textmodel.texel)
             if isinstance(t, MATH)]
    assert len(found) > 50
    for texel in found:
        source = element_tex(texel)
        if isinstance(texel, DisplayFormula):
            back = display_formula(source)
        else:
            back = formula(source)
        assert back is not None and element_tex(back) == source, source
    group = formula('{}_{c}{}_{a}^{b}x').childs[1]
    assert [(t.pos, get_text(t.childs[1])) for t in elements(group)
            if isinstance(t, MathGroup)] \
        == [('presub', 'a'), ('presup', 'b'), ('presub', 'c')]
    assert [t.pos for t in elements(formula('\\sum\\limits_k^n').childs[1])
            if isinstance(t, MathGroup)] == ['under', 'over']
    assert group_tex(formula('\\overset{!}{=}')) == '\\overset{!}{=}'
    inner = formula('\\mathbf{\\operatorname{argmax}}').childs[1]
    assert (inner.kind, inner.variant) == ('name', 'bold')
    assert group_tex(formula('E = mc^2')) == 'E=mc^{2}'
    assert display_formula('x\\tag{A}').number == 'A'
    assert display_formula('x\\leqno (16)').number == '16'
    assert group_tex(formula('\\root n+1 \\of a')) == '\\sqrt[n+1]{a}'
    for source in ('x_{1},\\ldots', 'a&b\\\\c', '\\foo{\\mathbf{a}}',
                   '\\foo a', '\\begin{foo}a&b\\end{foo}^{2}',
                   '\\foo{if, and only if }x', '1\\foo{\\displaystyle a}',
                   '\\{a\\}\\%\\#\\&\\$\\_'):
        assert group_tex(formula(source)) == source, source
    assert get_text(formula('\\{a\\}\\%').childs[1]) == '{a}%'
    assert group_tex(formula('g^\\bullet\\uparrow\\vert a\\backslash b')) \
        == 'g^{\u2219}\u2191|a\\backslash b'
    fence = formula('\\bigl\\backslash a\\bigr\\Vert').childs[1]
    assert (fence.left, fence.right) == ('\\', '\u2016')
    fence = Fence(Text('a'), '{', '\\', 'normal')  # (no \left)
    assert group_tex(MathGroup(fence)) == '\\{a\\backslash'
    for source, back in (('{\\rm Var}(X)', '\\mathrm{Var}(X)'),
                         ('\\bf a+\\cal A', '\\mathbf{a+\\mathcal{A}}'),
                         ('\\mbox{\\quad a b\\%}', '\\text{\\quad a b\\%}'),
                         ('\\hbox{\\tiny a}', '\\hbox{\\tiny a}')):
        assert group_tex(formula(source)) == back, source
    raws = [t.source for t in elements(formula('\\foo{a}\\begin{x} '
                                               '\\end{x}').childs[1])
            if isinstance(t, RawIcon)]
    assert raws == ['\\foo', '\\begin{x} \\end{x}']
    for source in ('\\frac{a}', 'x^', 'x^\\foo', '\\begin{x}', 'a}',
                   '50%', 'a#b'):
        assert formula(source) is None, source



def test_M_84():
    "M-84: dots and spaces are characters, the export writes them as "
    "commands (\\dots: \\ldots, two \\quad: \\qquad); a space is as wide "
    "as in TeX and no atom: the gap between its neighbours stays"
    from ..formulas.latex import formula
    from ..formulas.layout import formula_box
    from ..textmodel.texeltree import get_text
    assert get_text(formula('\\dots\\cdots\\vdots\\ddots').childs[1]) \
        == '\u2026\u22ef\u22ee\u22f1'
    assert group_tex(formula('x\\dots\\,\\:\\;y')) == 'x\\ldots\\,\\:\\;y'
    assert group_tex(formula('a\\quad\\quad b\\qquad c')) \
        == 'a\\qquad b\\qquad c'
    style = Style(font_size=18)

    def width(source):
        return formula_box(formula(source), style).width
    assert abs(width('a\\quad b') - width('ab') - 18) < 0.01
    assert abs(width('a\\,+b') - width('a+b') - 3) < 0.01


def test_M_85():
    "M-85: accents: every LaTeX accent comes back (LaTeX, TXL); Shift-Tab "
    "inserts one; a combining one over taller content raised, others "
    "stacked; stretchy ones as wide as the content; a brace's sub under "
    "it"
    from ..formulas.latex import formula
    from ..formulas.texels import Accent, ACCENTS
    from ..formulas.boxes import IndexBox
    from ..formulas.layout import accent_box, formula_box
    from ..io.txlio import dumps, loads
    from ..textmodel.textmodel import TextModel
    for name in ACCENTS:
        source = '\\%s{x+1}' % name
        texel = formula(source)
        assert group_tex(texel) == source
        model = TextModel()
        model.texel = Group([texel, NL])
        back = loads(dumps(model))[0].texel.childs[0]
        assert group_tex(back) == source, name
    assert tab('\\hat', shift=True)[2] == ['x\\hat{}']
    style = Style(font_size=18)

    def parts(source):
        box = accent_box(formula(source).childs[1], style, None, 0)
        return box, box.items[1][0], box.items[3]
    box, content, (sign, _, shift) = parts('\\hat{x}')
    low = shift
    box, content, (sign, _, shift) = parts('\\hat{A}')
    assert shift > low  # (raised over a capital)
    box, content, (sign, _, shift) = parts('\\overbrace{a+b}')
    assert shift - sign.depth > content.height  # (a gap)
    assert abs(sign.width - content.width) < 0.1
    box, content, (sign, _, shift) = parts('\\underline{a+b}')
    assert shift < 0 and abs(sign.width - content.width) < 0.1
    found = formula_box(formula('\\underbrace{x+y}_{n}'), style)
    inner = found.childs[1]
    brace, index = [(b, x, s) for b, x, s in inner.items
                    if isinstance(b, (type(box), IndexBox))]
    assert index[2] < -brace[0].depth + 0.01  # (under it)
    assert isinstance(formula('\\vec v').childs[1], Accent)


def test_M_86():
    "M-86: a bracket of a fixed size alone (Delimiter): \\big/, \\bigm| "
    "in brackets, \\bigl( without \\bigr) - LaTeX and TXL come back; as "
    "tall as in brackets; \\bigm spaced as a relation; alone in the text "
    "(laid out, Markdown: $...$, no foreign content, nor a Raw)"
    from ..formulas.latex import formula
    from ..formulas.texels import Delimiter, Fence, elements
    from ..formulas.layout import formula_box
    from ..io.txlio import dumps, loads
    from ..io.mdfilter import _load_mistune, _doc_to_md, _check_md
    from ..textmodel.textmodel import TextModel
    found = [t for t in elements(formula('\\bigg/\\bigl(a\\bigm|b').childs[1])
             if isinstance(t, Delimiter)]
    assert [(t.char, t.size, t.side) for t in found] \
        == [('/', 'bigg', ''), ('(', 'big', 'l'), ('|', 'big', 'm')]
    fence = formula('\\Bigl\\{x\\Bigm\\vert x>0\\Bigr\\}').childs[1]
    assert isinstance(fence, Fence) and fence.size == 'Big'
    for source in ('\\frac{a}{b}\\bigg/c', '\\Bigl\\{x\\Bigm|x>0\\Bigr\\}',
                   '\\bigl(a', 'a\\Bigr\\backslash'):
        texel = formula(source)
        assert group_tex(texel) == source
        model = TextModel()
        model.texel = Group([texel, NL])
        assert group_tex(loads(dumps(model))[0].texel.childs[0]) == source
    style = Style(font_size=18)

    def box(source):
        return formula_box(formula(source), style)
    assert abs(box('\\Big/').height + box('\\Big/').depth
               - box('\\Bigl/\\Bigr.').height
               - box('\\Bigl/\\Bigr.').depth) < 0.01
    assert box('\\Big/').height > box('/').height
    assert abs(box('a\\bigm|b').width - box('a\\big|b').width - 10) < 0.01
    document = _load_mistune('')
    document.textmodel.texel = Group([Text('a '), Delimiter('/', 'Big'),
                                      formula('\\bigm|\\foo'), NL])
    assert _doc_to_md(document) == 'a $\\Big/$$\\bigm|\\foo$\n'
    assert _check_md(document) == []
    generate(document.textmodel.texel)  # (no Delimiter_handler: an error)


def test_M_87():
    "M-87: the Math panel at a bracket alone (Delimiter) - the cursor "
    "before or after it, or it selected: the path ends with Bracket, "
    "the rows Bracket, Height, Role; a change in one undo step, the "
    "cursor kept; another character: no choice"
    from .test_code import frame_with
    from .guitest import close, choose
    from ..formulas.latex import formula
    from ..formulas.texels import Delimiter
    from ..formulas.commands import set_attributes
    frame = frame_with(Group([Text('a '), formula('x\\big/y'), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        j = model.get_text().index('x') + 1  # (before the bracket)
        editor.set_index(j)
        panel.update()
        assert path_names(panel) == ['Formula', 'Bracket']
        assert rows_shown(panel) == ['delimiter_char', 'delimiter_size',
                                     'delimiter_side']
        for key, value in (('side', 'Relation'), ('size', 'Big'),
                           ('char', '(')):
            choose(panel.choices['delimiter_' + key], value)
        assert formulas_in(model) == ['x\\Bigm(y']
        assert editor.index == j
        editor.undo()
        assert formulas_in(model) == ['x\\Bigm/y']
        editor.set_index(j + 2)  # (after y: none)
        panel.update()
        assert path_names(panel) == ['Formula']
        assert 'delimiter_char' not in rows_shown(panel)
        editor.set_index(j)
        editor.set_index(j + 1, extend=True)  # (selected)
        set_attributes(editor, Delimiter, char='⟮')
        panel.update()
        assert formulas_in(model) == ['x\\Bigm⟮y']
        assert panel.choices['delimiter_char'].GetSelection() \
            == wx.NOT_FOUND
        assert panel.choices['delimiter_side'].GetStringSelection() \
            == 'Relation'
    finally:
        close(frame)


def test_M_88():
    "M-88: fractions without the rule: plain TeX's \\over, \\atop, \\choose, "
    "\\brace, \\brack (all of the group before it the numerator, a style "
    "switch only in its part) and \\binom - LaTeX (\\frac, {a\\atop b}, "
    "\\binom) and TXL come back; set with TeX's stack gap, no rule; the "
    "panel's tiles switch it in one undo step"
    from ..formulas.latex import formula
    from ..formulas.texels import Fraction
    from ..formulas.layout import fraction_box
    from ..io.txlio import dumps, loads
    from ..textmodel.textmodel import TextModel
    from .test_code import frame_with
    from .guitest import close, pick
    for source, back in (('{a+1\\over b}c', '\\frac{a+1}{b}c'),
                         ('n\\choose k', '\\binom{n}{k}'),
                         ('{n\\brack k}', '\\left[{n\\atop k}\\right]'),
                         ('x_{\\scriptstyle a\\atop b}',
                          'x_{{{\\scriptstyle a}\\atop b}}'),
                         ('\\binom{n}{k}', '\\binom{n}{k}')):
        texel = formula(source)
        assert group_tex(texel) == back, source
        model = TextModel()
        model.texel = Group([texel, NL])
        assert group_tex(loads(dumps(model))[0].texel.childs[0]) == back
    style = Style(font_size=18)
    box = fraction_box(Fraction(Text('a'), Text('b'), False), style, None, 0)
    assert box.marks == []
    (upper, _, up), (lower, _, down) = box.items[1], box.items[3]
    assert up - upper.depth - (down + lower.height) > 0  # (a gap)
    frame = frame_with(Group([Text('a '), formula('\\frac{x}{y}'), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('x'))
        panel.update()
        assert panel.change.chosen == r'\frac{}{}'
        pick(panel.change, r'{\atop}')
        assert formulas_in(model) == ['{x\\atop y}']
        editor.undo()
        assert formulas_in(model) == ['\\frac{x}{y}']
    finally:
        close(frame)


def test_M_89():
    "M-89: no selection yet (just loaded): the Math panel shows the "
    "element at the cursor, its commands work"
    from .test_code import frame_with
    from .guitest import close, pick
    frame = frame_with(Group([Text('a '), MathGroup(Text('x')), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('x'))
        editor.selection = None
        panel.update()
        assert path_names(panel) == ['Formula']
        pick(panel.buttons, r'\frac{}{}')
        assert formulas_in(model) == ['\\frac{}{}x']
    finally:
        close(frame)


def test_M_90():
    "M-90: Matrix: LaTeX's environments (matrix, pmatrix ... in their "
    "brackets, array, cases, aligned, gathered) and plain TeX's \\matrix, "
    "\\pmatrix come back as environments (LaTeX, TXL); array with lines, "
    "unknown ones stay RawIcons; columns aligned, the whole centred on "
    "the math axis; aligned: = keeps its gap; the palette's Matrix "
    "inserts 2x2; alone in the text laid out"
    from ..formulas.latex import formula
    from ..formulas.texels import Matrix, Fence
    from ..formulas.chars import math_font, C
    from ..formulas.layout import formula_box
    from ..io.txlio import dumps, loads
    from ..textmodel.textmodel import TextModel
    from ..mdelements.raw import RawIcon
    from .test_code import frame_with
    from .guitest import close, pick
    for source, back in (
            ('\\begin{pmatrix}1&0\\\\0&1\\end{pmatrix}',
             '\\begin{pmatrix}1 & 0 \\\\ 0 & 1\\end{pmatrix}'),
            ('\\begin{matrix}a&b\\\\c\\end{matrix}',
             '\\begin{matrix}a & b \\\\ c & \\end{matrix}'),
            ('\\begin{cases}x&x>0\\\\-x&x<0\\end{cases}',
             '\\begin{cases}x & x>0 \\\\ -x & x<0\\end{cases}'),
            ('\\begin{array}{rcl}a&=&b\\end{array}',
             '\\begin{array}{rcl}a & = & b\\end{array}'),
            ('\\begin{aligned}x&=1\\\\y&=2\\\\\\end{aligned}',
             '\\begin{aligned}x & =1 \\\\ y & =2\\end{aligned}'),
            ('\\begin{gathered}a\\\\b\\end{gathered}',
             '\\begin{gathered}a \\\\ b\\end{gathered}'),
            ('\\pmatrix{a&b\\cr c&d\\cr}',
             '\\begin{pmatrix}a & b \\\\ c & d\\end{pmatrix}'),
            ('\\begin{array}{|c|}a\\end{array}',
             '\\begin{array}{|c|}a\\end{array}')):
        texel = formula(source)
        assert group_tex(texel) == back, source
        model = TextModel()
        model.texel = Group([texel, NL])
        assert group_tex(loads(dumps(model))[0].texel.childs[0]) == back
    fence = formula('\\begin{bmatrix}a\\end{bmatrix}').childs[1]
    assert isinstance(fence, Fence) and fence.left == '['
    assert isinstance(fence.childs[1], Matrix)
    assert isinstance(formula('\\begin{foo}a\\end{foo}').childs[1], RawIcon)
    style = Style(font_size=18)
    box = formula_box(formula('\\begin{array}{rl}a&b\\\\aaa&bbb'
                              '\\end{array}'), style).childs[1].items[0][0]
    cells = [(b, x) for b, x, _ in box.items if b.width]
    (a, xa), (b, xb), (aaa, x3), (bbb, x4) = cells
    assert abs(xa + a.width - x3 - aaa.width) < 0.01  # (right)
    assert xb == x4  # (left)
    font = math_font()
    axis = font.get_math_constant(C.AXIS_HEIGHT) * 18 / font.face.upem
    assert abs((box.height - box.depth) / 2 - axis) < 0.01
    aligned = formula_box(formula('\\begin{aligned}x&=y\\end{aligned}'),
                          style)
    plain = formula_box(formula('x=y'), style)
    assert abs(aligned.width - plain.width) < 0.01
    frame = frame_with(Group([Text('a '), MathGroup(Text('z')), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        j = model.get_text().index('z')
        editor.set_index(j)
        editor.set_index(j + 1, extend=True)
        pick(panel.buttons, r'\begin{matrix}&\\&\end{matrix}')
        editor.insert_text('1')
        assert formulas_in(model) == [
            '\\begin{matrix}z & 1 \\\\  & \\end{matrix}']
        panel.update()
        assert path_names(panel) == ['Formula', 'Matrix']
    finally:
        close(frame)
    generate(Group([Matrix([Text('a')]), NL]))  # (alone in the text)


def test_M_91():
    "M-91: the Math panel at a matrix: Row and Column (Insert under or "
    "right of the cursor's, Delete it; not the last), the cursor's "
    "column's Align, Kind - each in one undo step, the cursor in the "
    "cell (a new one: in it)"
    from .test_code import frame_with
    from .guitest import close, choose, press
    from ..formulas.latex import formula
    frame = frame_with(Group([Text('a '), formula(
        '\\begin{matrix}a&b\\\\c&d\\end{matrix}'), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('b'))
        panel.update()
        assert path_names(panel) == ['Formula', 'Matrix']
        assert rows_shown(panel) == ['matrix_row', 'matrix_column',
                                     'matrix_align', 'matrix_lines',
                                     'matrix_kind']
        row, column = (panel.segments['matrix_' + key]
                       for key in ('row', 'column'))
        press(row, 'insert')
        editor.insert_text('x')  # (in the new cell)
        assert formulas_in(model) == [
            '\\begin{matrix}a & b \\\\  & x \\\\ c & d\\end{matrix}']
        press(column, 'insert')
        assert formulas_in(model) == [
            '\\begin{matrix}a & b &  \\\\  & x &  \\\\ c & d & '
            '\\end{matrix}']
        press(panel.segments['matrix_align'], 'l')
        assert formulas_in(model)[0].startswith('\\begin{array}{ccl}')
        editor.undo()
        # (undo puts the cursor after it) into the new column, x's row
        editor.set_index(model.get_text().index('x') + 2)
        press(column, 'delete')
        press(row, 'delete')
        assert formulas_in(model) == [
            '\\begin{matrix}a & b \\\\ c & d\\end{matrix}']
        choose(panel.choices['matrix_kind'], 'Aligned')
        assert formulas_in(model) == [
            '\\begin{aligned}a & b \\\\ c & d\\end{aligned}']
        assert panel.segments['matrix_align'].chosen == ['l']  # (b)
        assert 'matrix_lines' not in rows_shown(panel)
        press(column, 'delete')
        assert formulas_in(model) == ['\\begin{aligned}a \\\\ c\\end{aligned}']
        assert column.disabled == ['delete']
        editor.undo()
        assert formulas_in(model) == [
            '\\begin{aligned}a & b \\\\ c & d\\end{aligned}']
    finally:
        close(frame)


def test_M_92():
    "M-92: stretchable arrows: \\xrightarrow[u]{o} ... is an arrow with "
    "a limit over (under) it and comes back (LaTeX, TXL; \\overset{o}{\\to} "
    "too); with a limit the arrow is as wide as its widest one and 0.6 em "
    "(at least as wide as it is), the limits centred over it; without "
    "one it stays as it is"
    from ..formulas.latex import formula
    from ..formulas.boxes import AtomBox, SignAtomBox, IndexBox
    from ..formulas.layout import formula_box
    from ..io.txlio import dumps, loads
    from ..textmodel.textmodel import TextModel
    for source, back in (('A\\xrightarrow{f}B', 'A\\xrightarrow{f}B'),
                         ('\\xleftarrow[g]{f}', '\\xleftarrow[g]{f}'),
                         ('\\xRightarrow[n]{}', '\\xRightarrow[n]{}'),
                         ('\\overset{a}{\\to}', '\\xrightarrow{a}')):
        texel = formula(source)
        assert group_tex(texel) == back, source
        model = TextModel()
        model.texel = Group([texel, NL])
        assert group_tex(loads(dumps(model))[0].texel.childs[0]) == back
    style = Style(font_size=18)

    def parts(source):
        items = formula_box(formula(source), style).childs[1].items
        return [(box, x) for box, x, _ in items
                if isinstance(box, (AtomBox, SignAtomBox, IndexBox))]
    (arrow, xa), (label, xl) = parts('\\xrightarrow{a+b+c+d}')
    assert isinstance(arrow, SignAtomBox)
    assert abs(arrow.width - label.width - 0.6 * 18) < 1.5  # (its ink)
    assert abs(xa + arrow.width / 2 - xl - label.width / 2) < 0.01
    (plain, _), = parts('\\to')
    (short, _), _ = parts('\\xrightarrow{a}')
    assert isinstance(plain, AtomBox) and short.width >= plain.width - 0.01


def test_M_93():
    "M-93: a formula in the text longer than the line breaks after a "
    "relation or a binary operator on its top level (TeX), not in "
    "brackets; its parts have its length; one not broken is one box as "
    "before; the cursor's frame in the part holding it"
    from ..formulas.latex import formula
    from ..formulas.boxes import FormulaPart, ElementBox, place_at
    texel = formula('a+b=c\\cdot\\left(x+y\\right)-d')
    records = flat(generate(doc(par('a ', texel, ' b')), width=40)[0])
    rows = [[b for b in row.childs if isinstance(b, FormulaPart)]
            for row, *_ in records]
    rows = [parts for parts in rows if parts]
    assert len(rows) > 1
    parts = [b for row in rows for b in row]
    assert sum(len(b) for b in parts) == length(texel)
    assert all(isinstance(b.items[-1][0], AtomBox)
               and b.items[-1][0].char in '+=\u22c5-' for b in parts[:-1])
    assert sum(isinstance(box, ElementBox)  # (brackets whole, in one)
               for b in parts for box, _, _ in b.items) == 1
    assert place_at(parts[1], 1, 0, 0)[2] is parts[1]  # (the frame's)
    records = flat(generate(doc(par('a ', texel, ' b')), width=400)[0])
    assert not any(isinstance(b, FormulaPart)
                   for row, *_ in records for b in row.childs)



def test_M_94():
    "M-94: \\dfrac, \\tfrac, \\dbinom, \\tbinom: a group of mathstyle "
    "display (text) around the fraction, written back as they were; "
    "\\not and a character: the character struck through (\\not\\equiv: "
    "≢), a relation as the character; else \\not stays a RawIcon"
    from ..formulas.latex import formula
    from ..formulas.texels import Fraction, Fence
    from ..formulas.chars import char_class
    from ..mdelements.raw import RawIcon
    group = formula('\\dfrac{a}{b}').childs[1]
    assert group.mathstyle == 'display'
    assert isinstance(group.childs[1], Fraction)
    group = formula('\\tbinom{n}{k}').childs[1]
    assert group.mathstyle == 'text' and isinstance(group.childs[1], Fence)
    for source in ('\\dfrac{a}{b}', 'x+\\tfrac{1}{2}', '\\dbinom{n}{k}',
                   '\\tbinom{n}{k}'):
        assert group_tex(formula(source)) == source
    assert group_tex(formula('x\\not\\equiv y\\not=z')) == 'x\u2262y\u2260z'
    assert char_class('\u2262') == 'rel'
    assert isinstance(formula('\\not x').childs[1].childs[0], RawIcon)


def test_M_95():
    "M-95: colour: a character's colour (style color) is its glyph's, "
    "else the text's around the formula, also of rules and signs; "
    "\\textcolor{c}{...} and \\color{c} (up to the group's end) colour the "
    "characters, the export writes \\textcolor; a character after a "
    "coloured one keeps its own"
    from ..formulas.latex import formula
    from ..formulas.boxes import AtomBox, ElementBox
    from ..formulas.layout import formula_box
    red = Style(color='#ff0000')
    texel = MathGroup(Group([Text('a'), Text('b', red)]))
    assert group_tex(texel) == 'a\\textcolor{#ff0000}{b}'
    style = Style(font_size=18, color='#0000ff')
    items = formula_box(texel, style).childs[1].items
    assert [b.color for b, _, _ in items if isinstance(b, AtomBox)] \
        == ['#0000ff', '#ff0000']
    box = formula_box(formula('\\frac{x}{y}'), style).childs[1].items[0][0]
    assert isinstance(box, ElementBox)
    assert box.marks[0][0].color == '#0000ff'
    for source, back in (('a\\textcolor{red}{b}c', 'a\\textcolor{red}{b}c'),
                         ('{\\color{red}x}+y', '{\\textcolor{red}{x}}+y'),
                         ('\\textcolor{red}{\\frac{a}{b}}',
                          '\\frac{\\textcolor{red}{a}}{\\textcolor{red}{b}}')):
        assert group_tex(formula(source)) == back, source


def test_M_96():
    "M-96: Enclose: \\boxed, \\cancel, \\bcancel, \\xcancel come back (LaTeX, "
    "TXL); Shift-Tab inserts one; boxed: a frame 0.3 em and a rule's "
    "thickness around the content, struck through: as wide as it; the "
    "panel's Kind switches it; alone in the text laid out"
    from ..formulas.latex import formula
    from ..formulas.texels import Enclose, ENCLOSURES
    from ..formulas.chars import math_font, C
    from ..formulas.boxes import ElementBox
    from ..formulas.layout import formula_box
    from ..io.txlio import dumps, loads
    from ..textmodel.textmodel import TextModel
    from .test_code import frame_with
    from .guitest import close, pick
    for name in ENCLOSURES:
        source = '\\%s{x+1}' % name
        texel = formula(source)
        assert group_tex(texel) == source
        model = TextModel()
        model.texel = Group([texel, NL])
        assert group_tex(loads(dumps(model))[0].texel.childs[0]) == source
    assert tab('\\boxed', shift=True)[2] == ['x\\boxed{}']
    style = Style(font_size=18)

    def parts(source):
        box = formula_box(formula(source), style).childs[1].items[0][0]
        return box, box.items[1][0]
    font = math_font()
    rule = font.get_math_constant(C.FRACTION_RULE_THICKNESS) \
        * 18 / font.face.upem
    box, content = parts('\\boxed{a}')
    assert isinstance(box, ElementBox)
    assert abs(box.width - content.width - 2 * (0.3 * 18 + rule)) < 0.01
    box, content = parts('\\cancel{a}')
    assert box.width == content.width
    frame = frame_with(Group([Text('t '), formula('\\boxed{x}'), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('x'))
        panel.update()
        assert path_names(panel) == ['Formula', 'Frame']
        pick(panel.change, r'\xcancel{}')
        assert formulas_in(model) == ['\\xcancel{x}']
    finally:
        close(frame)
    generate(Group([Enclose(Text('a')), NL]))  # (alone in the text)


def test_M_97():
    "M-97: lines in a matrix: array's | and : between and around the "
    "columns, \\hline and \\hdashline over, between and under the rows come "
    "back (LaTeX, TXL); laid out in the middle of the gaps, at the edges "
    "0.5 em off the cells; inserting and deleting rows and columns keeps "
    "the other lines (a column's right one stays with it)"
    from ..formulas.latex import formula
    from ..formulas.boxes import MathList
    from ..formulas.layout import formula_box
    from ..formulas.commands import insert_column, delete_row
    from ..io.txlio import dumps, loads
    from ..textmodel.textmodel import TextModel
    from .test_code import frame_with
    from .guitest import close
    source = ('\\begin{array}{|c:c|}\\hline a & b \\\\ \\hdashline c & d '
              '\\\\ \\hline\\end{array}')
    texel = formula(source)
    assert group_tex(texel) == source
    assert (texel.childs[1].vlines, texel.childs[1].hlines) == ('|:|', '-:-')
    model = TextModel()
    model.texel = Group([texel, NL])
    assert group_tex(loads(dumps(model))[0].texel.childs[0]) == source
    style = Style(font_size=18)
    box = formula_box(texel, style).childs[1].items[0][0]
    vertical = [(x, b) for b, x, _ in box.marks if b.width < b.height]
    horizontal = [b for b, _, _ in box.marks if b.width > b.height]
    assert len(vertical) == 3 and len(horizontal) == 3
    for (x, rule), edge in zip(vertical[::2], (0, box.width)):
        assert abs(x + rule.width / 2 - edge) < 1e-6
    assert [rule.dash > 0 for _, rule in vertical] == [False, True, False]
    cells = [x for b, x, _ in box.items if type(b) is MathList]
    assert abs(cells[0] - 0.5 * 18) < 0.01
    frame = frame_with(Group([Text('t '), texel, NL]))
    try:
        editor, model = frame.editor, frame.document.textmodel
        editor.set_index(model.get_text().index('a', 2) + 1)
        insert_column(editor)
        delete_row(editor)
        assert formulas_in(model) == [
            '\\begin{array}{|c:cc|}\\hline c &  & d \\\\ \\hline\\end{array}']
    finally:
        close(frame)


def test_M_98():
    "M-98: phantoms (Enclose): \\phantom as wide and high as its content, "
    "\\hphantom without height and depth, \\vphantom without width; the "
    "content not drawn"
    from ..formulas.latex import formula
    from ..formulas.layout import formula_box
    style = Style(font_size=18)

    def parts(source):
        box = formula_box(formula(source), style).childs[1].items[0][0]
        return box, box.items[1][0]
    box, content = parts('\\phantom{\\frac{a}{b}}')
    assert (box.width, box.height, box.depth) \
        == (content.width, content.height, content.depth) and box.width
    box, content = parts('\\hphantom{\\frac{a}{b}}')
    assert (box.width, box.height, box.depth) == (content.width, 0, 0)
    box, content = parts('\\vphantom{\\frac{a}{b}}')
    assert (box.width, box.height) == (0, content.height)
    drawn = []
    content.draw = lambda *args: drawn.append(args)
    box.draw(0, 0, None)
    assert drawn == []


def test_M_99():
    "M-99: a group's limits: \\operatorname*{...} has its indices over and "
    "under it in display style, \\nolimits after a name or an operator "
    "beside it (a character: in a group of its own), also after "
    "\\mathbf{...}; come back (LaTeX, TXL); in the text beside; the "
    "panel's Limits sets them, shown for names only"
    from ..formulas.latex import formula
    from ..formulas.texels import DisplayFormula
    from ..io.txlio import dumps, loads
    from ..textmodel.textmodel import TextModel
    from .test_code import frame_with
    from .guitest import close, choose
    for source, under in (('\\operatorname*{argmax}_{x}', True),
                          ('\\operatorname{argmax}_{x}', False),
                          ('\\lim\\nolimits_{x}', False),
                          ('\\sum\\nolimits_{x}', False),
                          ('\\sum_{x}', True),
                          ('\\mathbf{\\sum}\\nolimits_{x}', False)):
        texel = formula(source)
        assert group_tex(texel) == source
        model = TextModel()
        model.texel = Group([texel, NL])
        assert group_tex(loads(dumps(model))[0].texel.childs[0]) == source
        box, _ = display_box_of(DisplayFormula(texel.childs[1]))
        *_, m, x = all_atoms(box)
        pos = positions(box)
        assert (pos[x][0] < pos[m][0] + m.width) == under, source
        box, _ = formula_box_of(texel)
        *_, m, x = all_atoms(box)
        pos = positions(box)
        assert pos[x][0] >= pos[m][0] + m.width, source
    frame = frame_with(Group([Text('t '), formula('\\lim_{x}'), Text(' '),
                              formula('{ab}_{x}'), NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('m'))
        panel.update()
        assert 'limits' in rows_shown(panel)
        choose(panel.choices['limits'], 'Beside')
        assert formulas_in(model) == ['\\lim\\nolimits_{x}', '{ab}_{x}']
        editor.set_index(model.get_text().index('b'))
        panel.update()
        assert 'limits' not in rows_shown(panel)  # (not a name)
    finally:
        close(frame)


def test_M_100():
    "M-100: a root's rule in the text's colour, as the radical sign"
    from ..formulas.texels import Root
    from ..formulas.layout import formula_box
    from ..layout.testdevice import TestDevice
    colors = []

    class Device(TestDevice):
        def draw_glyph(self, font, gid, x, y, size, gc, color='black'):
            colors.append(color)

        def fill_rect(self, x, y, w, h, color, gc):
            colors.append(color)
    style = Style(font_size=18, color='#0000ff')
    box = formula_box(MathGroup(Root(Text('x'))), style, Device())
    box.draw(0, 0, None)
    assert colors == ['#0000ff'] * 3  # (sign, radicand, rule)


def test_M_101():
    "M-101: \\smash (also [t], [b]) without height or depth, \\mathllap, "
    "\\mathrlap, \\mathclap without width, the content out to the left, "
    "right, both sides; drawn; \\llap ... with text in it come as "
    "\\mathllap{\\text{...}}; Shift-Tab offers no \\smash[t]"
    from ..formulas.latex import formula
    from ..formulas.layout import formula_box
    from ..formulas.commands import command_names
    style = Style(font_size=18)

    def parts(source):
        box = formula_box(formula(source), style).childs[1].items[0][0]
        content, x, _ = box.items[1]
        return box, content, x
    for source, extents in (('\\smash{\\frac{a}{b}}', (1, 0, 0)),
                            ('\\smash[t]{\\frac{a}{b}}', (1, 0, 1)),
                            ('\\smash[b]{\\frac{a}{b}}', (1, 1, 0))):
        box, content, x = parts(source)
        assert (box.width, box.height, box.depth) == tuple(
            k * v for k, v in zip(extents, (content.width, content.height,
                                            content.depth))), source
    for name, start in (('mathllap', -1), ('mathrlap', 0), ('mathclap', -0.5)):
        box, content, x = parts('\\%s{xy}' % name)
        assert box.width == 0 and box.height == content.height
        assert x == start * content.width, name
        drawn = []
        content.draw = lambda *args: drawn.append(args)
        box.draw(0, 0, None)
        assert drawn
    assert group_tex(formula('\\rlap{\\,/}')) == '\\mathrlap{\\text{\\,/}}'
    assert 'smash' in command_names()
    assert 'smash[t]' not in command_names()


def test_M_102():
    "M-102: \\raisebox{lift}{text}: its text raised (em, ex, pt ...), comes "
    "back (LaTeX, TXL); with math in it, other lengths or [h][d] kept as "
    "LaTeX; the panel's Raise sets the lift (a length only)"
    from ..formulas.latex import formula
    from ..formulas.chars import points
    from ..formulas.layout import formula_box
    from ..io.txlio import dumps, loads
    from ..textmodel.textmodel import TextModel
    from .test_code import frame_with
    from .guitest import close
    for source in ('\\raisebox{0.5em}{up}', '\\raisebox{-2pt}{a\\%b}'):
        texel = formula(source)
        assert group_tex(texel) == source
        model = TextModel()
        model.texel = Group([texel, NL])
        assert group_tex(loads(dumps(model))[0].texel.childs[0]) == source
    for source in ('\\raisebox{1em}[2pt]{a}', '\\raisebox{\\height}{a}'):
        assert group_tex(formula(source)) == source  # (a RawIcon)
    assert formula('\\raisebox{1em}{$x$}') is None  # (stays text)
    assert formula('\\text{$x$}') is None
    assert (points('0.5em', 10), points('72bp', 10), points('2px', 10)) \
        == (5, 72, None)
    style = Style(font_size=18)
    box = formula_box(formula('\\raisebox{0.5em}{up}'), style).childs[1]
    box = box.items[0][0]
    content, _, shift = box.items[1]
    assert shift == 9 and box.height == content.height + 9
    frame = frame_with(Group([Text('t '), formula('\\raisebox{1ex}{up}'),
                              NL]))
    try:
        panel, editor = frame.math_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('p'))
        panel.update()
        assert path_names(panel) == ['Formula', 'Frame', 'Group']
        panel.on_crumb(1)  # (the text in it: its path)
        panel.update()
        assert panel.lift.IsShown() and panel.lift.GetValue() == '1ex'
        for value, back in (('2pt', '2pt'), ('2 apples', '2pt')):
            panel.lift.ChangeValue(value)
            panel.lift.ProcessEvent(wx.CommandEvent(
                wx.wxEVT_TEXT_ENTER, panel.lift.GetId()))
            assert formulas_in(model) == ['\\raisebox{%s}{up}' % back]
            assert panel.lift.GetValue() == back
    finally:
        close(frame)


def test_M_103():
    "M-103: \\mathstrut is \\vphantom{(} (as high and deep as a bracket, "
    "no width), written back as \\mathstrut"
    from ..formulas.latex import formula
    from ..formulas.texels import Enclose
    from ..formulas.layout import formula_box
    texel = formula('\\sqrt{\\mathstrut a}')
    assert group_tex(texel) == '\\sqrt{\\mathstrut a}'
    assert group_tex(formula('\\vphantom{(}')) == '\\mathstrut'
    strut = formula('\\mathstrut')
    assert isinstance(strut.childs[1], Enclose)
    box = formula_box(strut, Style(font_size=18)).childs[1].items[0][0]
    assert box.width == 0 and box.height > 0 and box.depth > 0


def test_M_104():
    "M-104: Kern: \\!, \\negmedspace, \\negthickspace (-3, -4, -5 mu), "
    "\\kern, \\mkern, \\hskip, \\mskip, \\hspace with a length; set as a "
    "space of that width, also negative (the atoms' gap stays); come back "
    "(LaTeX, TXL); glue (plus, minus) and other lengths kept as LaTeX; a "
    "space after a length before a letter"
    from ..formulas.latex import formula
    from ..formulas.texels import Kern, elements
    from ..formulas.boxes import SpaceBox
    from ..io.txlio import dumps, loads
    from ..textmodel.textmodel import TextModel
    for source in ('\\int\\!\\!\\int', 'a\\negmedspace b\\negthickspace c',
                   'a\\kern-3mu b', '\\mkern-4mu x', 'a\\hspace{1em}b',
                   'a\\hskip2pt b', 'a\\mskip3mu b'):
        texel = formula(source)
        assert group_tex(texel) == source, source
        model = TextModel()
        model.texel = Group([texel, NL])
        assert group_tex(loads(dumps(model))[0].texel.childs[0]) == source
    for source in ('a\\hskip 1em plus 1fil b', 'a\\hskip2pt minus 1pt b',
                   'a\\kern\\fill b'):
        assert not any(isinstance(item, Kern)
                       for item in elements(formula(source)))
    box, _ = formula_box_of(formula('a\\!b'))
    a, b = all_atoms(box)
    pos = positions(box)
    kern, = [item for item in pos if isinstance(item, SpaceBox)]
    assert abs(kern.width + 3 / 18 * a.size) < 1e-6
    assert abs(pos[b][0] - pos[a][0] - a.width + 3 / 18 * a.size) < 1e-6
    loose, _ = formula_box_of(formula('a\\kern2pt b'))  # (TeX's pt)
    assert abs(loose.width - box.width - 2 * 72 / 72.27
               - 3 / 18 * a.size) < 1e-6


def test_M_105():
    "M-105: more variants: roundhand (\\mathscr; the script characters in "
    "the font's stylistic set 1), sans-serif italic (\\mathsfit), the bold "
    "forms (\\boldsymbol{\\mathfrak{...}}); \\bm and \\pmb as \\boldsymbol"
    from ..formulas.latex import formula
    from ..formulas.chars import math_char, math_font
    from ..formulas.boxes import AtomBox
    for char, variant, code in [
            ('A', 'bold-script', 0x1D4D0), ('A', 'bold-fraktur', 0x1D56C),
            ('x', 'bold-sans-serif', 0x1D605), ('1', 'bold-sans-serif',
                                                0x1D7ED),
            ('α', 'bold-sans-serif', 0x1D770), ('x', 'sans-serif-italic',
                                                0x1D639),
            ('α', 'sans-serif-bold-italic', 0x1D7AA),
            ('B', 'roundhand', 0x212C)]:
        assert math_char(char, variant) == code, (char, variant)
    font = math_font()
    for variant, alternate in [('script', False), ('roundhand', True),
                               ('bold-roundhand', True)]:
        name = font.glyph_to_string(AtomBox('A', 'ord', 10,
                                            variant=variant).gid)
        assert name.endswith('.ss01') == alternate, name
    for source in ('\\mathcal{A}+\\mathscr{A}', '\\mathsfit{x}',
                   '\\boldsymbol{\\mathfrak{A}}', '\\boldsymbol{\\mathscr{L}}',
                   '\\boldsymbol{\\mathsfit{x}}'):
        assert group_tex(formula(source)) == source, source
    assert group_tex(formula('\\bm{\\mathsf{x}}')) \
        == '\\boldsymbol{\\mathsf{x}}'
    assert group_tex(formula('\\pmb{x}')) == '\\boldsymbol{x}'
    assert group_tex(formula('\\mathbf{\\mathfrak{A}}')) \
        == '\\mathfrak{A}'  # (LaTeX)
    assert group_tex(formula('\\boldsymbol{\\mathrm{x}}')) == '\\mathbf{x}'
    assert group_tex(formula('\\bm{\\mathit{x}}')) == '\\boldsymbol{x}'


def test_M_106():
    "M-106: \\bmod: the name mod, 5 mu around it, in indices too, a minus "
    "after it a sign; \\pmod{n}: (mod n) in plain brackets, 8 mu before "
    "it, displayed 18; split read as aligned; all kept in the TXL file"
    from ..formulas.latex import formula
    from ..formulas.layout import math_list
    from ..formulas.texels import DISPLAY, Fence
    from ..io.txlio import dumps, loads
    from ..textmodel.textmodel import TextModel
    for source, back in [
            ('a\\bmod n', 'a\\bmod n'), ('a\\pmod{n}', 'a\\pmod{n}'),
            ('a\\pmod n', 'a\\pmod{n}'), ('a\\pmod{}', 'a\\pmod{}'),
            ('a\\pmod{2^k}', 'a\\pmod{2^{k}}'),
            ('a\\pmod{\\phi}', 'a\\pmod{\\phi}'.replace('\\phi', 'ϕ')),
            ('(a\\bmod n)', '(a\\bmod n)'),
            ('\\operatorname*{mod}_n', '\\operatorname*{mod}_{n}'),
            ('\\begin{split}a&=b\\end{split}',
             '\\begin{aligned}a & =b\\end{aligned}')]:
        texel = formula(source)
        assert group_tex(texel) == back, source
        assert group_tex(formula(back)) == back, source
        model = TextModel()
        model.texel = Group([texel, NL])
        assert group_tex(loads(dumps(model))[0].texel.childs[0]) == back

    name = MathGroup(Text('mod', Style(color='red')), kind='name')
    assert group_tex(MathGroup(Fence(Group([name, Text('n')]),
                                     size='normal'))) \
        == '(\\operatorname{\\textcolor{red}{mod}}n)'

    def gaps(source, level):  # between the boxes, in mu
        style = Style(font_size=18)
        items = math_list(formula(source).childs[1], style, None,
                          level).items
        return [round((x2 - x1 - b1.width) / items[0][0].size * 18, 3)
                for (b1, x1, _), (_, x2, _) in zip(items, items[1:])]
    for level in (DISPLAY, 0, 1):
        assert gaps('a\\bmod n', level) == [5, 5]
        assert gaps('a\\bmod(n)', level)[:2] == [5, 5]
    assert gaps('a\\bmod-n', 0) == [5, 5, 0]
    assert gaps('a\\pmod{n}', 0) == [8]
    assert gaps('a\\pmod{n}', DISPLAY) == [18]


def test_M_107():
    "M-107: \\middle| (Delimiter of size auto): as tall as the brackets it "
    "stands directly in, elsewhere the plain character; dcases, drcases "
    "(Matrix of kind display) and smallmatrix (small): the cells in "
    "display and script style; all kept in the TXL file"
    from ..formulas.latex import formula
    from ..formulas.layout import math_list
    from ..formulas.texels import Delimiter, Fence, Matrix
    from ..io.txlio import dumps, loads
    from ..textmodel.textmodel import TextModel
    bar = Delimiter('|', 'auto')
    small = '\\begin{smallmatrix}a & b \\\\ c & d\\end{smallmatrix}'
    for texel, tex in [
            (formula('\\left(\\frac{a}{b}\\middle|c\\right)'),
             '\\left(\\frac{a}{b}\\middle|c\\right)'),
            (formula('\\left\\{a\\middle\\rangle b\\middle/c\\right]'),
             '\\left\\{a\\middle\\rangle b\\middle/c\\right]'),
            (MathGroup(Group([Text('a'), bar, Text('b')])), 'a|b'),
            (MathGroup(Fence(Group([Text('a'), bar]), size='big')),
             '\\bigl(a|\\bigr)'),
            (formula(small), small),
            (formula('\\left(%s\\right)' % small),
             '\\left(%s\\right)' % small),
            (formula('\\begin{dcases}a&b\\end{dcases}'),
             '\\begin{dcases}a & b\\end{dcases}'),
            (formula('\\begin{drcases}a&b\\end{drcases}'),
             '\\begin{drcases}a & b\\end{drcases}'),
            (MathGroup(Matrix([Text('a'), None], 2, 'lr', 'display')),
             '\\begin{array}{lr}\\displaystyle a & \\end{array}')]:
        assert group_tex(texel) == tex, tex
        model = TextModel()
        model.texel = Group([texel, NL])
        assert group_tex(loads(dumps(model))[0].texel.childs[0]) == tex

    def boxes(source, level=0):
        return math_list(formula(source).childs[1], Style(font_size=18),
                         None, level).items
    for content in ('\\frac{a}{b}', '\\frac{\\frac{a}{b}}{\\frac{c}{d}}'):
        (fence, _, _), = boxes('\\left(%s\\middle|c\\right|' % content)
        inner, _, _ = fence.items[1]
        middle, _, _ = inner.items[1]
        right, _, _ = fence.marks[1]
        assert abs(middle.height + middle.depth
                   - right.height - right.depth) < 1e-6
        assert abs(middle.height - right.height) < 1e-6
    minus = boxes('\\left(a\\middle|-b\\right)')[0][0].items[1][0].items
    (bar, x1, _), (sign, x2, _), (b, x3, _) = minus[1:]
    assert abs(x2 - x1 - bar.width) < 1e-6  # (a sign: no gaps)
    assert abs(x3 - x2 - sign.width) < 1e-6

    def size_of(name, text):  # of the first cell's letter
        (box, _, _), = boxes('\\begin{%s}%s\\end{%s}' % (name, text, name))
        return [b for b in all_atoms(box) if b.char == 'a'][0].size
    assert size_of('matrix', 'a') == 18 > size_of('smallmatrix', 'a')
    assert size_of('matrix', '\\frac{a}{b}') \
        < size_of('dcases', '\\frac{a}{b}') == 18


def test_M_108():
    "M-108: tall rows of a matrix (cases ...) don't touch: at least 0.2 em "
    "between them; others stay as tall as the strut"
    from ..formulas.latex import formula
    from ..formulas.layout import math_list

    def cells(source):
        (box, _, _), = math_list(
            formula('\\begin{matrix}%s\\end{matrix}' % source).childs[1],
            Style(font_size=20)).items
        return [(cell, shift) for cell, _, shift in box.items[1::2]]

    for source, least in [('\\frac{1}{x}\\\\\\sum_k a_k', 4),
                          ('\\frac{1}{x}\\\\\\frac{1}{x}', 4)]:
        (upper, y1), (lower, y2) = cells(source)
        space = y1 - upper.depth - y2 - lower.height
        assert abs(space - least) < 1e-6, space
    for source in ('a\\\\b', 'y\\\\b', 'f(x)\\\\g(x)'):
        (_, y1), (_, y2) = cells(source)
        assert abs(y1 - y2 - 1.2 * 20) < 1e-6, source


def test_M_109():
    "M-109: limits wider than their base (\\overset, \\underset, \\sum"
    "\\limits, \\underbrace): the base moves right, they begin where it "
    "would and count in the width; centred over each other"
    from ..formulas.latex import formula
    from ..formulas.layout import math_list
    for source in ('\\underset{abcdef}{x}', '\\overset{abcdef}{x}',
                   '\\overset{abc}{\\underset{abcdefgh}{x}}',
                   '\\overset{abcdefgh}{\\underset{abc}{x}}',
                   '\\sum\\limits_{abcdef}^{abcdefgh}',
                   '\\underbrace{x}_{abcdef}', '\\underset{abcdef}{{}_{a}x}'):
        line = math_list(formula('a%sb' % source).childs[1],
                         Style(font_size=20))
        (a, x, _), *inner, (b, end, _) = line.items
        before = 0  # (3 mu between a and an operator)
        if 'sum' in source:
            before = 3 / 18 * 20
        assert abs(min(x for _, x, _ in inner) - x - a.width
                   - before) < 1e-6, source
        assert max(x + box.width for box, x, _ in inner) < end + 1e-6, source
    _, (base, x1, _), (under, x2, _), (over, x3, _), _ = math_list(
        formula('a\\overset{abc}{\\underset{abcdefgh}{x}}b').childs[1],
        Style(font_size=20)).items
    centres = [x1 + base.width / 2, x2 + under.width / 2,
               x3 + over.width / 2]
    assert max(centres) - min(centres) < 1e-6


def test_M_110():
    "M-110: import of \\overset, \\underset: a prescript before belongs to "
    "their base, not to the next atom; over or under several atoms: these "
    "a group; a {}_{c} after it is a prescript of the next"
    from ..formulas.latex import formula
    for source, back in [
            ('a{}_{c}\\underset{d}{x}b', 'a\\underset{d}{{}_{c}x}b'),
            ('{}_{c}^{e}\\overset{d}{x_1}b',
             '\\overset{d}{{}_{c}^{e}x_{1}}b'),
            ('{}_{c}\\overset{a}{\\underset{b}{x}}y',
             '\\overset{a}{\\underset{b}{{}_{c}x}}y'),
            ('x_1\\underset{d}{y}{}_{c}b', 'x_{1}\\underset{d}{y}{}_{c}b'),
            ('\\underset{d}{xy}', '\\underset{d}{{xy}}'),
            ('\\overset{d}{\\textcolor{red}{xy}}z',
             '\\overset{d}{{\\textcolor{red}{xy}}}z'),
            ('\\overset{!}{=}', '\\overset{!}{=}'),
            ('\\underset{d}{}b', '\\underset{d}{}b')]:
        assert group_tex(formula(source)) == back, source
        assert group_tex(formula(back)) == back, back


def test_M_111():
    "M-111: the selection is one band, as tall as the line; inside a "
    "formula as its content, with a root's sign, at least as the cursor"
    from ..formulas.latex import formula
    from ..formulas.layout import formula_box
    from ..layout.boxes import Row, TextBox
    from ..layout.testdevice import TESTDEVICE
    rects = []

    class Device(type(TESTDEVICE)):
        def invert_rect(self, *args):
            rects.append(args[:4])

    device, style = Device(), Style(font_size=20)
    box = formula_box(formula('a+\\sqrt{xy}'), style, device)
    row = Row([TextBox('ab', style, device), box,
               TextBox('cd', style, device)], device)
    root, x, _ = box.childs[1].items[2]
    letter = root.items[1][0].items[0][0]
    cursor = letter.get_cursorrect(0, 0, 0, None)
    for i1, i2, left, width, least in [
            (1, len(row) - 1, 1, box.width + 2, row.height + row.depth),
            (5, 5 + len(root), 2 + box.childs[0].width + x, root.width,
             root.height + root.depth),
            (6, 7, None, letter.width, cursor.y2 - cursor.y1)]:
        rects.clear()
        row.draw_selection(i1, i2, 0, 0, None)
        (x1, _, w, h), = rects
        assert left is None or abs(x1 - left) < 1e-6
        assert abs(w - width) < 1e-6 and h > least - 1e-6
    for source in ('\\mathrlap{abc}', '\\mathllap{abc}'):  # (of width 0)
        rects.clear()
        box = formula_box(formula(source), style, device)
        box.childs[1].draw_selection(0, len(box) - 2, 0, 0, None)
        (_, _, w, _), = rects
        assert abs(w - formula_box(formula('abc'), style, device).width) < 1e-6


def math_editor(texel):
    from ..texteditor.editor import Editor
    from ..textmodel.textmodel import TextModel
    model = TextModel()
    model.texel = texel
    return Editor(model)


def test_M_112():
    "M-112: Ctrl+L: a formula becomes a Raw TeX and back, also numbered, "
    "in one undo step each; the cursor stays in it"
    from ..formulas.commands import toggle_latex
    from ..formulas.latex import formula, display_formula, math_source
    from ..formulas.texels import MATH
    from ..mdelements.raw import Raw
    for texel in (formula('a+\\frac{b}{c}'), formula('\\foo x'), formula(''),
                  display_formula('x^2'), display_formula('x\\tag{A}'),
                  display_formula('x\\tag{}')):
        editor = math_editor(Group([Text('a '), texel, Text(' b'), NL]))
        editor.set_index(3)
        before = math_source(texel)
        assert toggle_latex(editor)
        raw = editor.target.texel.childs[1]
        assert isinstance(raw, Raw) and raw.lang == 'tex'
        assert raw.source == before
        n = 2 if before.startswith('$$') and len(before) > 2 else 1
        assert editor.index == 2 + length(raw) - 1 - n
        assert toggle_latex(editor)
        math = editor.target.texel.childs[1]
        assert isinstance(math, MATH) and math_source(math) == before
        assert editor.index == 2 + length(math) - 1
        editor.undo()
        assert isinstance(editor.target.texel.childs[1], Raw)
        editor.undo()
        assert isinstance(editor.target.texel.childs[1], MATH)


def test_M_113():
    "M-113: Ctrl+L: selected LaTeX becomes a formula, the paragraph stays; "
    "in the text an empty Raw TeX; with an error or in code nothing changes"
    from ..formulas.commands import toggle_latex
    from ..formulas.latex import math_source
    from ..mdelements.code import Code
    from ..mdelements.raw import Raw
    for source in ('\\frac{a}{b}', '$\\frac{a}{b}$', '\\(\\frac{a}{b}\\)'):
        editor = math_editor(Group([Text(source), NL, Text('b'), NL]))
        editor.set_index(len(source) + 1)
        editor.selection = 0, len(source) + 1
        assert toggle_latex(editor)
        assert math_source(editor.target.texel.childs[0]) \
            == '$\\frac{a}{b}$'
        assert editor.target.get_text().endswith('\nb\n')
    editor = math_editor(Group([Text('ab'), NL]))
    editor.set_index(1)
    assert toggle_latex(editor)
    editor.insert_text('x_1')
    assert editor.target.texel.childs[1].source == '$x_1$'
    for texel in (Raw.from_text('$\\frac{a}$', 'tex'), Code.from_text('x')):
        editor = math_editor(Group([texel, NL]))
        editor.set_index(2)
        assert not toggle_latex(editor)
        assert editor.target.texel.childs[0] is texel


def test_M_114():
    "M-114: Markdown and HTML write a Raw TeX as a formula"
    from ..io.mdfilter import raw_md
    from ..io.htmlexport import raw_html
    from ..mdelements.raw import RawIcon
    for source, md, html in (
            ('a<b', '$a<b$', '\\(a&lt;b\\)'),
            ('$a$', '$a$', '\\(a\\)'),
            ('$$a\\tag{1}$$', '$$a\\tag{1}$$', '\\[a\\tag{1}\\]')):
        raw = RawIcon(source, 'tex')
        assert raw_md(raw) == [md]
        assert raw_html(raw) == html


def test_M_115():
    "M-115: Tab in a Raw TeX completes \\name, also commands a formula "
    "does not complete (\\begin); after \\\\ or without \\name, or in "
    "other languages, it is a tab character"
    from .test_code import frame_with
    from .guitest import close
    from ..mdelements.raw import Raw
    for source, lang, handled, result in (
            ('\\overs', 'tex', True, '\\overset'),
            ('\\beg', 'tex', True, '\\begin'),
            ('\\alp', 'tex', True, '\\alpha'),
            ('\\in', 'tex', True, '\\in'),  # (several: the list)
            ('a', 'tex', False, 'a'), ('a\\\\', 'tex', False, 'a\\\\'),
            ('\\alp', 'html', False, '\\alp')):
        raw = Raw.from_text(source, lang)
        frame = frame_with(Group([Text('t '), raw, NL]))
        try:
            editor, model = frame.editor, frame.document.textmodel
            i = model.get_text().index(source)
            editor.set_index(i + len(source))
            assert press(editor, wx.WXK_TAB) == handled
            assert model.get_text()[i:].startswith(result + '\n')
        finally:
            close(frame)
    assert tab('\\hli')[1] == 'x\\hli'  # (in a formula: not)


def test_M_116():
    "M-116: the import knows the commands Tab completes in a Raw TeX"
    from ..formulas.latex import formula, LATEX_NAMES
    from ..formulas.texels import elements
    from ..mdelements.raw import RawIcon
    sources = {'left': '\\left(a\\right)',
               'hline': '\\begin{matrix}\\hline a\\end{matrix}',
               'hdashline': '\\begin{matrix}\\hdashline a\\end{matrix}',
               'nolimits': 'a\\nolimits', 'not': '\\not=',
               'color': '\\color{red}a', 'raisebox': '\\raisebox{1em}{a}',
               'kern': '\\kern 1em', 'mkern': '\\mkern 1mu',
               'hskip': '\\hskip 1em', 'mskip': '\\mskip 1mu',
               'hspace': '\\hspace{1em}'}
    for name in LATEX_NAMES - {'end', 'right', 'tag'}:
        source = sources.get(name, '\\%s{a}{b}' % name)
        if name.rstrip('lr') in ('big', 'Big', 'bigg', 'Bigg', 'middle'):
            source = '\\%s(' % name
        math = formula(source)
        assert math is not None, name
        assert not any(isinstance(texel, RawIcon)
                       for texel in elements(math.childs[1])), name


def test_M_117():
    "M-117: Tab in a Raw TeX completes an environment's name and closes it, "
    "\\begin with its \\end; | is the cursor"
    from .test_code import frame_with
    from .guitest import close
    from ..formulas.commands import complete_environment
    from ..mdelements.raw import Raw
    for before, after, names in (
            ('\\begin{pm|', '\\begin{pmatrix}|\\end{pmatrix}', []),
            ('\\begin{cases|', '\\begin{cases}|\\end{cases}', []),
            ('\\begin{ar|', '\\begin{array}{|}\\end{array}', []),
            ('\\begin{pm|}', '\\begin{pmatrix|}', []),  # (closed already)
            ('\\end{pm|', '\\end{pmatrix}|', []),
            ('\\begin{d|', '\\begin{d|', ['dcases', 'drcases']),
            ('\\begin{x|', '\\begin{x|', []),
            ('\\\\begin{pm|', '\\\\begin{pm|', None)):  # (a row's end)
        raw = Raw.from_text(before.replace('|', ''), 'tex')
        frame = frame_with(Group([Text('t '), raw, NL]))
        try:
            editor, model = frame.editor, frame.document.textmodel
            i = model.get_text().index('\\')
            editor.set_index(i + before.index('|'))
            assert complete_environment(editor) == names
            assert model.get_text()[i:].startswith(after.replace('|', '')
                                                   + '\n')
            assert editor.index == i + after.index('|')
        finally:
            close(frame)


def test_M_118():
    "M-118: Shift-Tab replaces \\binom, \\dfrac, \\overset, \\pmod ... and "
    "\\begin{name (also closed) by the empty element, the cursor in its "
    "first place; one undo step"
    from .test_code import frame_with
    from .guitest import close
    for command, latex in (
            ('\\binom', '\\binom{v}{}'), ('\\dfr', '\\dfrac{v}{}'),
            ('\\tbinom', '\\tbinom{v}{}'), ('\\dbinom', '\\dbinom{v}{}'),
            ('\\tfrac', '\\tfrac{v}{}'), ('\\overset', '\\overset{}{{v}}'),
            ('\\underset', '\\underset{}{{v}}'), ('\\pmod', '\\pmod{v}'),
            ('\\bmod', '\\bmod v'),
            ('\\begin{pm', '\\begin{pmatrix}v &  \\\\  & \\end{pmatrix}'),
            ('\\begin{cases}', '\\begin{cases}v &  \\\\  & \\end{cases}'),
            ('\\begin{array}', '\\begin{matrix}v &  \\\\  & \\end{matrix}'),
            ('\\begin{ga', '\\begin{gathered}v \\\\ \\end{gathered}')):
        frame = frame_with(Group([Text('t '), MathGroup(Text('x')), NL]))
        try:
            editor, model = frame.editor, frame.document.textmodel
            editor.set_index(model.get_text().index('x') + 1)
            editor.insert_text(command)
            before = model.get_text()
            press(editor, wx.WXK_TAB, True)
            editor.insert_text('v')
            assert formulas_in(model) == ['x' + latex], command
            editor.undo()
            editor.undo()
            assert model.get_text() == before
        finally:
            close(frame)
    assert tab('\\begin{pm')[1] == 'x\\begin{pmatrix'
    for command in ('\\begin', '\\begin{d', '\\end{pmatrix'):  # (nothing)
        assert tab(command, shift=True)[1] == 'x' + command


def test_M_119():
    "M-119: import of a matrix: the space after a row (\\\\[2pt]) is left out; "
    "other brackets, also after a blank, are content"
    from ..formulas.latex import formula
    for rows, expected in (('1\\\\[2pt]2', '1 \\\\ 2'),
                           ('1\\\\[-0.5em]\\hline 2', '1 \\\\ \\hline 2'),
                           ('1\\\\[2pt]', '1'), ('1\\\\[a]2', '1 \\\\ [a]2'),
                           ('1\\\\ [2pt]2', '1 \\\\ [2pt]2')):
        texel = formula('\\begin{matrix}%s\\end{matrix}' % rows)
        assert group_tex(texel) == '\\begin{matrix}%s\\end{matrix}' % expected


def test_M_120():
    "M-120: import of \\  (a word space, also in \\mathrm; in \\text a "
    "blank) and \\strut (as \\mathstrut)"
    from ..formulas.latex import formula
    for source, expected in (
            ('a\\ b', 'a\\ b'),
            ('\\mathrm{\\ wenn\\ }n', '\\mathrm{\\ wenn\\ }n'),
            ('\\text{a\\ b}', '\\text{a b}'),
            ('\\frac{\\strut1}{2}', '\\frac{\\mathstrut1}{2}')):
        assert group_tex(formula(source)) == expected
    assert formula_box('a\u2005b')[0].width > formula_box('ab')[0].width


def test_M_121():
    "M-121: an empty place (e.g. an empty numerator) is framed on "
    "screen, not in print and PDF"
    from ..formulas.latex import formula
    from ..layout.testdevice import TestDevice
    from .test_rowfactory import pages_from, small_memo
    texel = formula('\\frac{}{b}')
    page = pages_from(doc(par(texel)), small_memo(width=200, height=50))[0]
    rects = []
    saved = TestDevice.draw_rect
    TestDevice.draw_rect = lambda self, x, y, w, h, dc: rects.append(w)
    try:
        page.draw(0, 0, None)
        screen = list(rects)
        del rects[:]
        page.draw_for_print(0, 0, None)
        page.draw(0, 0, None)  # printing is over: framed again
    finally:
        TestDevice.draw_rect = saved
    assert len(screen) == 2  # the page's frame, the empty numerator
    assert rects == screen  # print: nothing


def test_M_122():
    "M-122: an index after a character, also in a group, by the font's "
    "constants alone (TeX rule 18a): g_i, {g}_i, \\mathbf{g}_i as low as "
    "x_i, )^2 as high as a^2; after a box (\\frac, {gg}) also by its "
    "height or depth"
    from ..formulas.latex import formula

    def shifts(source):
        box, _ = formula_box_of(formula(source))
        pos = positions(box)
        atoms = all_atoms(box)
        # baselines, below the formula's
        return [pos[a][1] + a.height - box.height for a in atoms]
    assert shifts('g_i') == shifts('x_i')
    assert shifts('(a)^2')[-1] == shifts('a^2')[-1]
    assert shifts('{g}_i') == shifts('\\mathbf{g}_i') == shifts('x_i')
    assert shifts('\\frac{a}{b}^2')[-1] < shifts('a^2')[-1] - 1
    assert shifts('{gg}_i')[-1] > shifts('x_i')[-1] + 1


def test_M_123():
    "M-123: import of align, align*, gather, gather*: as aligned and "
    "gathered, without numbers (\\notag, \\nonumber dropped); with a \\tag "
    "or \\label in it as it is"
    from ..formulas.latex import display_formula, element_tex
    for source, expected in (
            ('\\begin{align}a&=b\\\\c&=d\\end{align}',
             '\\begin{aligned}a & =b \\\\ c & =d\\end{aligned}'),
            ('\\begin{align*}a&=b\\nonumber\\\\c&=d\\notag\\end{align*}',
             '\\begin{aligned}a & =b \\\\ c & =d\\end{aligned}'),
            ('\\begin{gather}a\\\\b\\end{gather}',
             '\\begin{gathered}a \\\\ b\\end{gathered}'),
            ('\\begin{gather*}a\\end{gather*}',
             '\\begin{gathered}a\\end{gathered}'),
            ('\\begin{align}a&=b\\tag{1}\\\\c&=d\\end{align}',
             '\\begin{align}a&=b\\tag{1}\\\\c&=d\\end{align}'),
            ('\\begin{align}a&=b\\label{x}\\end{align}',
             '\\begin{align}a&=b\\label{x}\\end{align}')):
        texel = display_formula(source)
        assert element_tex(texel) == expected, source
        assert texel.number is None
    assert display_formula('a\\tag{2}').number == '2'  # (as before)


def test_M_124():
    "M-124: a deep superscript, a tall subscript further off (TeX rules "
    "18c, 18b): x^{\\frac{a}{b}} at least SUPERSCRIPT_BOTTOM_MIN above the "
    "baseline, x_{\\frac{a}{b}} at most SUBSCRIPT_TOP_MAX"
    from ..formulas.latex import formula
    from ..formulas.chars import const

    def extent(source):  # (top, bottom) of the index's atoms, upwards
        box, _ = formula_box_of(formula(source))
        pos = positions(box)
        x, *index = all_atoms(box)
        tops = [box.height - pos[a][1] for a in index]
        bottoms = [top - a.height - a.depth for top, a in zip(tops, index)]
        return max(tops), min(bottoms), x.size
    _, bottom, size = extent('x^{\\frac{a}{b}}')
    assert bottom >= const('SUPERSCRIPT_BOTTOM_MIN', size) - 1e-6
    top, _, size = extent('x_{\\frac{a}{b}}')
    assert top <= const('SUBSCRIPT_TOP_MAX', size) + 1e-6


def test_M_125():
    "M-125: an empty group ({}) and an empty matrix cell have no width, "
    "as in LaTeX; on screen a line marks them; an empty numerator, index "
    "keep their frame"
    from ..formulas.latex import formula
    from ..formulas.boxes import PlaceholderBox
    from ..layout.testdevice import TestDevice

    def width(source):
        return formula_box_of(formula(source))[0].width

    def places(box):
        if isinstance(box, PlaceholderBox):
            return [box]
        found = [p for child in getattr(box, 'childs', None) or ()
                 for p in places(child)]
        return found + [p for child, *_ in getattr(box, 'items', ())
                        for p in places(child)]
    assert width('a{}=b') == width('a=b')
    box, _ = formula_box_of(formula('\\begin{aligned}&=a\\\\&=b'
                                    '\\end{aligned}'))
    assert [p.width for p in places(box)] == [0, 0]
    lines = []

    class Device(TestDevice):
        def draw_line(self, x1, y1, x2, y2, width, dc, color='black'):
            lines.append(x2 - x1)
    places(box)[0].device = Device()
    places(box)[0].draw(0, 0, None)
    assert lines == [0]  # (vertical)
    for source in ('\\frac{}{b}', 'x^{}'):
        box, _ = formula_box_of(formula(source))
        assert all(p.width > 0 for p in places(box)), source


def test_M_126():
    "M-126: \\lvert ... \\rvert, \\lVert ... \\rVert: brackets of the plain "
    "bars, a sign after them as after ( (|-x| typed: TeX's spacing); "
    "written back; without \\rvert a bar"
    from ..formulas.latex import formula
    from ..formulas.texels import Fence
    for source in ('\\lvert-x\\rvert', '\\lVert v\\rVert', '\\lvert a\\rVert'):
        assert group_tex(formula(source)) == source
    fence = formula('\\lvert-x\\rvert').childs[1]
    assert isinstance(fence, Fence) and fence.size == 'normal'
    assert formula_box_of(formula('\\lvert-x\\rvert'))[0].width \
        < formula_box_of(formula('|-x|'))[0].width
    assert group_tex(formula('\\lvert x')) == '|x'


def test_M_127():
    "M-127: a formula as an image (Copy as > Image): as printed, without "
    "placeholders; transparent around; displayed in display style; an "
    "element alone as in the text"
    import io
    from ..formulas.latex import formula, display_formula
    from ..formulas.layout import formula_png
    from ..layout.cairodevice import CairoDevice
    from .guitest import app
    app()
    device = CairoDevice()
    style = Style(font_size=12, font_family='Arial', color='#000000')

    def image(elem):
        data = formula_png(elem, style, device)
        return wx.Image(io.BytesIO(data), wx.BITMAP_TYPE_PNG)
    def ink(image):
        return sum(1 for a in bytes(image.GetAlphaBuffer()) if a)
    plain, empty = image(formula('x')), image(formula('x{}'))
    assert abs(ink(plain) - ink(empty)) < 20  # (no line of {}: ~60)
    assert plain.GetAlpha(0, 0) == 0
    inline = image(formula('\\sum_{i}i'))
    shown = image(display_formula('\\sum_{i}i'))
    assert shown.GetHeight() > inline.GetHeight()
    frac = formula('\\frac{a}{b}')
    assert image(frac.childs[1]).GetSize() == image(frac).GetSize()
