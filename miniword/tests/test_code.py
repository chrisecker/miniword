# -*- coding: utf-8 -*-

"""
Tests for code blocks (texel Code: a container like a table with one
cell; develnotes/code_block_concept.md). IDs CODE-n.

Run with: python runtests.py miniword/tests/test_code.py
"""

from ..mdelements.code import Code
from ..textmodel.styles import Style
from ..textmodel.texeltree import Group, Text, NL, grouped, length
from .test_rowfactory import doc, par, pages_from, small_memo


def code(*lines, **kw):
    """A Code texel of lines (its last newline is the closing SEP)."""
    texels = []
    for line in lines:
        texels += [Text(line), NL.set_parstyle(Style(base='pre'))]
    return Code(grouped(texels[:-1]), **kw)


def test_CODE_1():
    "CODE-1: a code block is a box of its own row, as wide as the text"
    from ..mdelements.code import CodeBox
    texel = code('x = 1', 'y = 2')
    page = pages_from(doc(par('a'), par(texel), par('b')),
                      small_memo(width=300, height=300))[0]
    boxes = [(row, box) for _, _, row in page.rows for box in row.childs
             if isinstance(box, CodeBox)]
    (row, box), = boxes
    assert row.childs[0] is box and len(box) == length(texel)
    assert len(row) == length(texel) + 1  # its end beside it
    assert box.width == 300


def test_CODE_2():
    "CODE-2: the language is kept; a copy keeps it; Raw: html by default"
    from ..mdelements.raw import Raw
    assert (Code().lang, Raw().lang) == ('', 'html')
    texel = code('x', lang='python')
    assert texel.set_childs(texel.childs).lang == 'python'


def frame_with(texel):
    from ..core.document import Document
    from ..ui.mainwindow import MainFrame
    from .guitest import app
    from ..io.mdfilter import _register_styles
    app()
    document = Document()
    _register_styles(document)  # 'pre': the role of code lines
    frame = MainFrame(document)
    frame.editor.insert_texel(Group([Text('a'), NL, texel, NL]))
    frame.canvas.builder.assure_index(len(document.textmodel), 0)
    return frame


def test_CODE_3():
    "CODE-3: typing inside a code block, undo"
    from .guitest import close
    frame = frame_with(code('x = 1'))
    try:
        model = frame.document.textmodel
        i = model.get_text().index('x')
        frame.editor.set_index(i + 1)
        frame.editor.insert_text('y')
        assert 'xy = 1' in model.get_text()
        frame.editor.undo()
        assert 'x = 1' in model.get_text()
    finally:
        close(frame)


def test_CODE_4():
    "CODE-4: a click into the box puts the cursor into the code"
    from ..mdelements.code import CodeBox
    from ..layout.boxes import find_box_at
    from .guitest import close
    frame = frame_with(code('x = 1', 'y = 2'))
    try:
        layout, model = frame.canvas.layout, frame.document.textmodel
        start = model.get_text().index('x')
        i1, (x, y), box = find_box_at(layout, start, CodeBox)
        i = layout.get_index(x + box.width / 2, y + box.height - 2, 0)
        assert model.get_text()[model.linestart(i)] == 'y'  # 2nd line
    finally:
        close(frame)


def codes(texel):
    """(type, lang, text) of each code block and expanded Raw in texel;
    type: 'code' or 'raw'."""
    from ..textmodel.texeltree import get_text
    if isinstance(texel, Code):
        return [(texel.txl_name, texel.lang, get_text(texel.childs[1]))]
    return [c for child in getattr(texel, 'childs', ()) for c in codes(child)]


def test_CODE_5():
    "CODE-5: the file format keeps a code block and Raw, their language"
    from ..io.texeltreeformat import serialize, parse
    from ..mdelements.raw import Raw
    texel = Group([code('x = 1', '', 'y', lang='python'), NL,
                   Raw.from_text('<b>'), NL,
                   Raw.from_text('a: 1', 'markdown'), NL])
    root, _, _ = parse(serialize(texel))
    assert codes(root) == codes(texel) == [
        ('code', 'python', 'x = 1\n\ny'), ('raw', 'html', '<b>'),
        ('raw', 'markdown', 'a: 1')]


def test_CODE_6():
    "CODE-6: Markdown code blocks (with a language or not) and back"
    from ..io.mdfilter import _load_mistune, _doc_to_md, _check_md
    md = 'Text\n\n```python\nx = 1\n\ny = 2\n```\n\n```\nplain\n```\n'
    document = _load_mistune(md)
    assert codes(document.textmodel.texel) == [
        ('code', 'python', 'x = 1\n\ny = 2'), ('code', '', 'plain')]
    assert _doc_to_md(document) == md
    assert _check_md(document) == []


def test_CODE_7():
    "CODE-7: a fence longer than the backticks in the code"
    from ..io.mdfilter import _load_mistune, _doc_to_md
    md = '````\n```\nnot the end\n```\n````\n'
    document = _load_mistune(md)
    assert codes(document.textmodel.texel) == [
        ('code', '', '```\nnot the end\n```')]
    assert _doc_to_md(document) == md


def test_CODE_8():
    "CODE-8: HTML <pre><code class=language-x> becomes a code block"
    from ..core.document import Document
    from ..io.htmlfilter import html_text_to_fragment
    texel = html_text_to_fragment(
        '<p>a</p><pre><code class="language-python">x = 1\n'
        'y</code></pre>', Document())
    assert codes(texel) == [('code', 'python', 'x = 1\ny')]


def test_CODE_9():
    "CODE-9: Insert > Code Block: an empty block of its own, cursor in it"
    from ..mdelements.code import insert_code
    from ..core.document import Document
    from ..ui.mainwindow import MainFrame
    from .guitest import app, close
    app()
    document = Document()
    document.textmodel.insert_text(0, 'abcd')
    frame = MainFrame(document)
    try:
        frame.editor.set_index(2)
        insert_code(frame.editor)
        frame.editor.insert_text('x = 1')
        assert codes(document.textmodel.texel) == [('code', '', 'x = 1')]
        text = document.textmodel.get_text()
        assert text.startswith('ab\n') and text.endswith('\ncd')
    finally:
        close(frame)


def test_CODE_10():
    "CODE-10: what is pasted into code stays as it is (styles, paragraph "
    "styles), but shows as code: the factory ignores the styles"
    from ..layout.boxes import find_box_at
    from ..mdelements.code import CodeBox
    from .guitest import close
    frame = frame_with(code('x'))
    try:
        model = frame.document.textmodel
        frame.editor.set_index(model.get_text().index('x'))
        frame.editor.insert_texel(Group([
            Text('bold', Style(bold=True)), NL.set_parstyle(Style(base='h1'))]))
        frame.editor.insert_text('line')
        (_, lang, text), = codes(model.texel)
        assert text == 'bold\nlinex'
        j = model.get_text().index('bold')
        assert model.get_style(j).get('bold')
        assert model.get_parstyle(j)['base'] == 'h1'
        canvas = frame.canvas
        canvas.builder.assure_index(len(model), 0)
        i = model.get_text().index('bold') - 1
        _, _, box = find_box_at(canvas.layout, i, CodeBox)
        styles = text_styles(box)
        assert len(styles) >= 3 and not styles[0].get('bold')
        assert all(style == styles[0] for style in styles)
        from ..textmodel import TextModel  # plain text, with an end mark
        frame.editor.insert_model(TextModel('p\nq'))
        assert codes(model.texel)[0][2] == 'bold\nlinep\nqx'
    finally:
        close(frame)


def text_styles(box):
    """The styles of the text boxes in box."""
    from ..layout.boxes import TextBox
    if isinstance(box, TextBox):
        return [box.style]
    return [style for _, _, child in box.iter_childs()
            for style in text_styles(child)]


HTML = '<div>\n  <b>x</b>\n</div>'


def test_CODE_12():
    "CODE-12: Raw collapses (RawIcon) and expands (Raw), its language kept"
    from ..mdelements.raw import RawIcon, toggle_raw
    from .guitest import close
    frame = frame_with(RawIcon(HTML))
    try:
        editor, model = frame.editor, frame.document.textmodel
        i = model.get_text().index(RawIcon.text)
        assert toggle_raw(editor, i)  # expand
        assert codes(model.texel) == [('raw', 'html', HTML)]
        editor.set_index(i + 3)  # in the code
        assert toggle_raw(editor, editor.index)  # collapse
        assert codes(model.texel) == []
        assert RawIcon.text in model.get_text()
        editor.undo()
        assert codes(model.texel) == [('raw', 'html', HTML)]
        assert not toggle_raw(editor, 0)  # nothing there
    finally:
        close(frame)


def test_CODE_13():
    "CODE-13: Raw collapsed is only its icon, in the text; expanded a "
    "block, the icon at the top right"
    from ..mdelements.raw import RawIcon, RawIconBox, Raw
    page = pages_from(doc(par(RawIcon(HTML)), par('a', RawIcon(HTML), 'b'),
                          par(Raw.from_text(HTML))),
                      small_memo(width=400, height=400))[0]
    rows = [row.childs for _, _, row in page.rows]
    icons = [boxes for boxes in rows
             if any(isinstance(box, RawIconBox) for box in boxes)]
    assert len(icons) == 2
    assert len(icons[1]) > 2  # with the text beside it
    expanded, = code_parts([page])
    assert isinstance(expanded.icon, RawIconBox)
    assert expanded.icon.label is None  # html: </>
    page = pages_from(doc(par(RawIcon('a: 1', 'markdown'))),
                      small_memo(width=400, height=400))[0]
    icon, = [box for _, _, row in page.rows for box in row.childs
             if isinstance(box, RawIconBox)]
    assert icon.label.text == 'MD'


def test_CODE_14():
    "CODE-14: a double click on the icon toggles, collapsed and expanded"
    from ..mdelements.raw import RawIcon, RawIconBox
    from ..layout.boxes import find_box_at
    from ..mdelements.code import CodeBox
    from .guitest import close, double_click
    frame = frame_with(RawIcon(HTML))
    try:
        canvas, model = frame.canvas, frame.document.textmodel
        build = lambda: canvas.builder.assure_index(len(model), 0)
        i = model.get_text().index(RawIcon.text)
        _, (x, y), box = find_box_at(canvas.layout, i, RawIconBox)
        assert box.pointer_at(2, 2) == 'hand'
        double_click(canvas, x + box.width + 5, y + 2)  # beside it
        assert codes(model.texel) == []
        double_click(canvas, x + 2, y + 2)  # on the icon
        assert codes(model.texel) == [('raw', 'html', HTML)]
        build()
        _, (x, y), box = find_box_at(canvas.layout, i + 1, CodeBox)
        double_click(canvas, x + box.width - 3, y + 3)
        assert codes(model.texel) == []
    finally:
        close(frame)


def test_CODE_15():
    "CODE-15: the Elements panel: language, expand/collapse, insert"
    from ..mdelements.raw import RawIcon
    from .guitest import close, click_button, enter
    frame = frame_with(code('x = 1'))
    try:
        panel, editor = frame.elements_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('x') + 1)
        panel.update()
        assert panel.language.IsShown()
        enter(panel.language, 'python')
        assert codes(model.texel) == [('code', 'python', 'x = 1')]
        editor.set_index(0)
        panel.update()
        assert not panel.language.IsShown()
        click_button(panel.buttons['rule'])
        from ..mdelements.rule import Rule
        assert Rule.text in model.get_text()
    finally:
        close(frame)
    frame = frame_with(RawIcon(HTML))
    try:
        panel, editor = frame.elements_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index(RawIcon.text))
        panel.update()
        assert panel.toggle.IsShown() and panel.toggle.label == 'Expand'
        click_button(panel.toggle)
        assert codes(model.texel) == [('raw', 'html', HTML)]
        panel.update()
        assert panel.toggle.label == 'Collapse'
    finally:
        close(frame)


LINES = ['line%02d' % k for k in range(30)]


def code_parts(pages):
    """The CodeBoxes on pages, in order."""
    from ..mdelements.code import CodeBox
    return [box for page in pages for _, _, row in page.rows
            for box in row.childs if isinstance(box, CodeBox)]


def box_lines(box):
    """The text lines in a CodeBox."""
    from ..layout.boxes import TextBox
    cell, = box.cells[0]
    return [''.join(b.text for _, _, b in row.iter_childs()
                    if isinstance(b, TextBox)).strip()
            for _, _, rows in cell.iter_childs()
            for _, _, row in rows.iter_childs()]


def test_CODE_16():
    "CODE-16: a long code block is split across pages at line breaks, "
    "nothing lost; the first part owns the leading SEP"
    texel = code(*LINES)
    document = doc(par('a'), par(texel), par('b'))
    pages = pages_from(document, small_memo(width=200, height=12))
    parts = code_parts(pages)
    assert len(parts) > 1
    assert [line for box in parts for line in box_lines(box)] == LINES
    assert sum(len(box) for box in parts) == length(texel)
    assert sum(len(page) for page in pages) == length(document)
    assert all(box_lines(box) for box in parts)  # a line at least
    assert [box.is_continuation for box in parts] == \
        [False] + [True] * (len(parts) - 1)
    for page in pages:
        bottom = max(y + r.height + r.depth for _, y, r in page.rows)
        assert bottom <= 1 + 12


def test_CODE_17():
    "CODE-17: restarting in the middle of a code block gives the same"
    texel = doc(par('a'), par(code(*LINES)), par('b'))
    pages = pages_from(texel, small_memo(width=200, height=12))
    assert len(pages) > 2
    start = 0
    for k in range(len(pages) - 1):
        start += len(pages[k])
        again = pages_from(texel, pages[k].restartmemo, start)
        assert [box_lines(b) for b in code_parts(again)] == \
            [box_lines(b) for b in code_parts(pages[k + 1:])]


def test_CODE_18():
    "CODE-18: a click into a later part gives the index of its line"
    from ..layout.boxes import find_box_at
    from ..mdelements.code import CodeBox
    from .guitest import close
    frame = frame_with(code(*['line%03d' % k for k in range(150)]))
    try:
        canvas, model = frame.canvas, frame.document.textmodel
        text = model.get_text()
        i = text.index('line140')
        _, (x, y), box = find_box_at(canvas.layout, i, CodeBox)
        assert box_lines(box)[0] != 'line000'  # a later part
        j = canvas.layout.get_index(x + 1, y + 1, 0)
        assert text[j:j + 7] == box_lines(box)[0]
    finally:
        close(frame)


def test_CODE_19():
    "CODE-19: a code block in a known language is colorized, in another "
    "one not"
    from ..mdelements.colorize import KEYWORD

    def colors(lang):
        page = pages_from(doc(par(code('def f():', '    pass', lang=lang))),
                          small_memo(width=300, height=300))[0]
        box, = code_parts([page])
        return {style['color'] for style in text_styles(box)}

    found = colors('python')
    assert KEYWORD['color'] in found and len(found) > 1
    for lang in ('', 'cobol'):
        assert len(colors(lang)) == 1


def test_CODE_20():
    "CODE-20: the panel offers the registered languages, others can be "
    "typed"
    from .guitest import close, enter
    frame = frame_with(code('x = 1'))
    try:
        panel, editor = frame.elements_panel, frame.editor
        model = frame.document.textmodel
        editor.set_index(model.get_text().index('x') + 1)
        panel.update()
        assert 'python' in panel.language.GetStrings()
        enter(panel.language, 'cobol')
        assert codes(model.texel) == [('code', 'cobol', 'x = 1')]
    finally:
        close(frame)


def test_CODE_21():
    "CODE-21: Markdown: text beside a block in one paragraph is written "
    "as paragraphs of their own, the block intact (Raw: see HTML-6)"
    from ..io.mdfilter import _load_mistune, _doc_to_md
    from ..tables.tables import from_strings
    for block, md in (
            (Code.from_text('x = 1', lang='python'),
             '```python\nx = 1\n```'),
            (from_strings([['a']]), '|     |\n| --- |\n| a   |')):
        document = _load_mistune('')
        document.textmodel.texel = grouped([Text('left'), block,
                                            Text('right'), NL])
        assert _doc_to_md(document) == 'left\n\n%s\n\nright\n' % md


def test_CODE_22():
    "CODE-22: the Elements panel names the element at the cursor (any of "
    "its elements) and shows its settings, or 'No settings.'; elsewhere "
    "'-' and a hint; the focus stays where it is"
    import wx
    from ..mdelements.raw import RawIcon
    from ..mdelements.checkbox import Checkbox
    from .guitest import close
    frame = frame_with(Group([code('x = 1'), NL, Text('text'), NL,
                              Checkbox(), Text('todo '), NL,
                              RawIcon(HTML)]))
    try:
        panel, editor = frame.elements_panel, frame.editor
        text = frame.document.textmodel.get_text()

        def at(i):
            editor.set_index(i)
            panel.update()
            return panel.current.GetLabel()

        frame.canvas.SetFocus()
        focus = wx.Window.FindFocus()
        assert at(text.index('x') + 1) == 'Code block'
        assert panel.language.IsShown() and not panel.toggle.IsShown()
        assert not panel.hint.IsShown() and not panel.no_settings.IsShown()
        assert at(text.index(RawIcon.text)) == 'Raw HTML'
        assert panel.toggle.IsShown() and panel.language.IsShown()
        assert at(text.index('todo')) == 'Checkbox'
        assert panel.no_settings.IsShown() and not panel.toggle.IsShown()
        assert at(text.index('text') + 1) == '\u2013'
        assert panel.hint.IsShown() and not panel.no_settings.IsShown()
        assert wx.Window.FindFocus() is focus
    finally:
        close(frame)


def test_CODE_23():
    "CODE-23: a code block's paragraph is one row - the block, its end "
    "beside it -, with the code style's block_margin above and below; a "
    "table's with the table's margin"
    from ..io.mdfilter import _load_mistune
    from ..layout.rowfactory import RowFactory, State
    from ..layout.testdevice import TESTDEVICE
    from ..tables.table_boxes import TableBox
    document = _load_mistune('```\nx\n```\n\n| a |\n| - |\n| 1 |\n')
    sheet = document.basestyles
    margin = sheet.mk_parstyle(Style(base='pre'))['block_margin']
    assert margin > 0
    factory = RowFactory(State(300), sheet, TESTDEVICE)
    rows = [par[0][0] for par in factory.generate(document.textmodel.texel,
                                                  0)]
    for row, expected in zip(rows, (margin, TableBox.margin)):
        assert len(rows) == 2  # no empty paragraphs, no empty rows
        box = row.childs[0]
        assert box.standalone and len(row.childs) == 2  # (its end)
        assert row.height == box.height + expected
        assert row.depth == box.depth + expected


def test_CODE_24():
    "CODE-24: Markdown import: no empty paragraphs around code blocks, "
    "tables and quotes (two quotes in a row: one between them)"
    from ..io.mdfilter import _load_mistune
    from ..textmodel.utils import iter_paragraphs
    from ..textmodel.texeltree import get_text
    md = 'a\n\n```\nx\n```\n\nb\n\n| t |\n| - |\n| 1 |\n\nc\n\n> q\n\n' \
        'd\n\n> e\n\n> f\n'
    document = _load_mistune(md)
    texts = [''.join(get_text(e) for e in elems[:-1]).strip()
             for *_, elems in iter_paragraphs(document.textmodel.texel, 0)]
    assert texts.count('') == 1  # between the two quotes
    assert texts.index('') == texts.index('f') - 1


def test_CODE_25():
    "CODE-25: Raw TeX in a formula (LaTeX the import didn't know) expands "
    "and collapses in it, its controller in it; expanded a CodeBox as "
    "wide as its lines; the LaTeX stays"
    from ..mdelements.code import CodeBox
    from ..mdelements.raw import Raw, RawIcon, RawController, toggle_raw
    from ..formulas.latex import formula
    from ..formulas.texels import MathGroup, elements
    from ..formulas.latex import element_tex
    from .guitest import close
    frame = frame_with(formula('x\\foo y'))
    try:
        editor, model = frame.editor, frame.document.textmodel
        i = model.get_text().index(RawIcon.text)
        assert toggle_raw(editor, i)  # expand
        assert isinstance(editor.controller, RawController)  # (in it)
        group, = [t for t in elements(model.texel)
                  if isinstance(t, MathGroup)]
        assert any(isinstance(t, Raw) for t in elements(group.childs[1]))
        assert element_tex(group) == 'x\\foo y'
        assert toggle_raw(editor, editor.index)  # collapse
        group, = [t for t in elements(model.texel)
                  if isinstance(t, MathGroup)]
        assert element_tex(group) == 'x\\foo y'
    finally:
        close(frame)
    raw = Raw.from_text('\\foo', 'tex')
    page = pages_from(doc(par('a', MathGroup(grouped([Text('x'), raw])))),
                      small_memo(width=400, height=400))[0]
    found = []

    def walk(box):
        if isinstance(box, CodeBox):
            found.append(box)
            return
        for *_, child in box.iter_boxes(0, 0, 0):
            walk(child)
    for _, _, row in page.rows:
        walk(row)
    box, = found
    assert box.icon is not None and box.width < 100
