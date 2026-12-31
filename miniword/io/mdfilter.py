# Markdown import/export for Miniword; registers its filters when
# imported (see importexport.load_formats).
#
# Parses with mistune (a dependency of Miniword).

import base64
import html
import os
import re

from miniword.io.importexport import register_import, register_export, \
    register_paste_as, register_copy_as
from miniword.textmodel.styles import Style, updated_style
from mistune.plugins.math import BLOCK_MATH_PATTERN

# $...$ as in mistune, but not across an HTML tag: in "start it with
# <code>$\`</code> and end it with <code>\`$</code>" the dollars are text
HTML_TAG = r'</?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?/?>'
MATH_CHAR = r'(?:(?!' + HTML_TAG + r')(?:[^$\\\n]|\\.))'
INLINE_MATH_PATTERN = (r'\$\$(?:[^$\\]|\\.)*?\$\$'
                       r'|\$(?P<math_ticks>`+)[\s\S]*?(?P=math_ticks)\$'
                       r'|\$(?!\$)(?!\s)' + MATH_CHAR + r'+?\$(?!\d)')

_BR = re.compile(r'<br\s*/?>', re.I)


# ---------------------------------------------------------------------------
# Export: Document → Markdown
# ---------------------------------------------------------------------------

_folder = ''  # folder of the file read or written (relative image paths)
images = 'data'  # images: 'data' embedded (a file stays one file); 'link'
                 # by path or URL if they have one; 'short' the same, the
                 # data shortened (to look at)


def _save(doc, path):
    global _folder
    _folder = os.path.dirname(os.path.abspath(path))
    try:
        md = _doc_to_md(doc)
    finally:
        _folder = ''
    with open(path, 'w', encoding='utf-8') as f:
        f.write(md)


def _doc_to_md(doc):
    from miniword.textmodel.utils import iter_paragraphs
    from miniword.textmodel.texeltree import NewLine
    from miniword.tables import Table as TableTexel
    from miniword.core.styles import style_default, updated
    from miniword.mdelements.rule import Rule
    from miniword.mdelements.raw import RawIcon
    from miniword.mdelements.code import Code  # also Raw

    texel          = doc.textmodel.get_xtexel()
    parts          = []
    footnotes      = []
    formulas       = []  # the numbered displayed formulas
    prev_block_key = None
    in_pre         = False
    markers        = []  # list markers of the items above, by level
    numbers        = []  # their numbers (None: bullet)
    levels         = []  # (first line in parts, quote level), by paragraph

    def quote_level(nl):
        """The quote level of nl's paragraph (an old document's quote
        style, without one: 1)."""
        base = nl.parstyle.get('base', 'normal')
        ps = updated(doc.basestyles.base_style(nl.parstyle) or style_default,
                     nl.parstyle)
        if base in ('quote',) + _ALERTS:
            return max(1, ps['quote_level'])
        return ps['quote_level']

    def item_pad(nl):
        """The indent of a continued paragraph - more of the list item
        above, aligned with its text -, or None (no item above)."""
        if nl.parstyle.get('paragraph_type') != 'continued' \
                or prev_block_key != 'list' or len(markers) <= nl.indent:
            return None
        return ' ' * sum(map(len, markers[:nl.indent + 1]))

    def close_pre():
        nonlocal in_pre
        if in_pre:
            parts.append('```')
            in_pre = False

    blocks = (TableTexel, Rule, RawIcon, Code)

    def paragraphs():  # text beside a block: paragraphs of their own
        for *_, elems in iter_paragraphs(texel, 0):
            yield from beside_blocks(elems, blocks)

    for elems in paragraphs():
        nl = elems[-1]
        if not isinstance(nl, NewLine):
            close_pre()
            continue  # ENDMARK — skip
        levels.append((len(parts), quote_level(nl)))

        content = elems[:-1]
        block = content[0] if len(content) == 1 else None
        if isinstance(block, blocks):
            close_pre()
            if parts:  # a blank line before (--- under text: a heading)
                parts.append('')
            pad = item_pad(nl)
            lines = block_md(block)
            if pad is not None:  # in a list item
                lines = [pad + line if line else line for line in lines]
            parts.extend(lines)
            prev_block_key = None if pad is None else 'list'
            continue

        basestyle = doc.basestyles.base_style(nl.parstyle) or style_default
        ps     = updated(basestyle, nl.parstyle)
        base   = ps.get('base', 'normal')
        ptype  = ps.get('paragraph_type', 'normal')
        indent = nl.indent

        inline = _elems_to_inline(content, footnotes, plain=base == 'pre',
                                  formulas=formulas)
        if base != 'pre':
            inline = '\n'.join(map(_escape_start, inline.split('\n')))
        if not inline.strip():
            continue  # empty paragraph — skip

        if base == 'pre':
            if not in_pre:
                if parts:
                    parts.append('')
                parts.append('```')
                in_pre = True
            parts.append(inline)
            prev_block_key = 'pre'
            continue

        close_pre()

        pad = item_pad(nl)
        if pad is not None:  # more of a list item, after a blank line
            parts.append('')
            parts.extend(pad + line for line in inline.split('\n'))
            continue

        # Blank line between block elements, but not between consecutive same-type blocks
        quote = base in ('quote',) + _ALERTS
        if quote:
            block_key = base
        elif ptype in ('list', 'numbered'):
            block_key = 'list'  # one list, also with both kinds of items
        else:
            block_key = None
        same_block = block_key is not None and prev_block_key == block_key
        # a blank line, also between two quote paragraphs (in a
        # quote it becomes '>', see quoted_lines)
        if parts and (quote or not same_block):
            parts.append('')
        if base in _ALERTS and not same_block:
            parts.append('[!%s]' % base.upper())

        if base in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            level = int(base[1])
            parts.append('#' * level + ' ' + inline)
        elif ptype in ('list', 'numbered'):
            number = None
            if ptype == 'numbered':  # numbered on, as Miniword shows it
                prev = numbers[indent] if len(numbers) > indent else None
                number = ps.get('start_number') or (prev or 0) + 1
            numbers = (numbers + [None] * indent)[:indent] + [number]
            marker = '%d. ' % number if number else '- '
            # indented by the width of the markers above (CommonMark)
            above = (markers + ['  '] * indent)[:indent]  # a gap: '- '
            markers = above + [marker]
            prefix = ' ' * sum(map(len, above)) + marker
            parts.append(prefix + inline)
        else:
            parts.append(inline)

        prev_block_key = block_key

    close_pre()
    parts = quoted_lines(parts, levels)
    if footnotes:
        parts.append('')
        for n, fn in enumerate(footnotes, 1):
            parts.append('[^%d]: %s' % (n, _footnote_md(fn)))
    return '\n'.join(parts) + '\n'


def _footnote_md(footnote):
    """A footnote's content as Markdown inline, for its definition; more
    paragraphs joined by forced line breaks, continued lines indented."""
    from miniword.textmodel.utils import iter_paragraphs
    lines = [_elems_to_inline(elems[:-1]) for _, _, elems
             in iter_paragraphs(footnote.content, 0)]
    text = '\\\n'.join(line for line in lines if line)
    return text.replace('\n', '\n    ')


def _table_to_md(table):
    """Render a Table texel as Markdown table lines.

    MD requires exactly one header row. If nheader==0, an empty header row is
    inserted. If nheader>1, only the first row is treated as header (lossy).
    """
    n_rows, n_cols = table.nrows, table.ncols
    cell_texels = table.childs[1::2]
    grid = [[_cell_md(cell_texels[r * n_cols + c])
             for c in range(n_cols)]
            for r in range(n_rows)]
    if table.nheader == 0:
        grid = [[''] * n_cols] + grid
    widths = [max(max(len(grid[r][c]) for r in range(len(grid))), 3)
              for c in range(n_cols)]
    def fmt(cells):
        return '| ' + ' | '.join(c.ljust(w) for c, w in zip(cells, widths)) + ' |'
    lines = [fmt(grid[0]),
             '| ' + ' | '.join(_rule(a, w) for a, w in
                               zip(_column_aligns(table), widths)) + ' |']
    for row in grid[1:]:
        lines.append(fmt(row))
    return lines


def _alignment_sets(table):
    """Per column the set of its cells' alignments."""
    seps = table.childs[2::2]  # their parstyle is the cell's paragraph's
    return [{seps[r * table.ncols + c].parstyle.get('alignment')
             for r in range(table.nrows)} for c in range(table.ncols)]


def _column_aligns(table):
    """Each column's alignment: its cells', if they all agree."""
    return [column.pop() if len(column) == 1 else None
            for column in _alignment_sets(table)]


def _rule(align, width):
    """A column's part of a table's separator line: '---', ':--', ..."""
    left = ':' if align in ('left', 'center') else '-'
    right = ':' if align in ('right', 'center') else '-'
    return left + '-' * (width - 2) + right


def _cell_md(cell):
    """A table cell as Markdown inline (formatting, links, images): its
    paragraphs on one line, '|' escaped."""
    from miniword.textmodel.utils import iter_leafes
    from miniword.textmodel.texeltree import NewLine
    paragraphs = [[]]
    for *_, elem in iter_leafes(cell, 0):
        if isinstance(elem, NewLine):
            paragraphs.append([])
        else:
            paragraphs[-1].append(elem)
    return ' '.join(_elems_to_inline(p) for p in paragraphs if p) \
        .replace('|', '\\|').replace('\\\n', '<br>')


# < only before a tag (<b> </b> <!-- <?), _ not in a_b
_SPECIAL = re.compile(r'([\\`*]|<(?=[A-Za-z/!?]|$)|(?<!\w)_|_(?!\w))')
_ENTITY  = re.compile(r'&(?=#?\w+;)')
_LINK_END = re.compile(r'\](?=[(\[:])')  # ](url) [ref] [label]: url
_MATH = re.compile(INLINE_MATH_PATTERN)


def _escape(text, before='', after='', link=False):
    """text with the Markdown characters escaped; ']' only where it would
    make a link, before '(', '[' or ':', so that pandoc citations [@doe]
    stay; '^' and '~' only where they could pair (see escape_pairs); a
    formula ($...$, see math_as_text) as it is. before, after: the characters
    around text. link: all brackets."""
    m = None if link else _MATH.search(text)
    if m:
        i, j = m.span()
        return _escape(text[:i], before, '$') + m.group() \
            + _escape(text[j:], '$', after)
    text = escape_pairs(_ENTITY.sub(r'\\&', _SPECIAL.sub(r'\\\1', text)),
                        before, after)
    if link:
        return re.sub(r'([\[\]])', r'\\\1', text)
    escaped = _LINK_END.sub(r'\\]', text + after)
    return escaped[:len(escaped) - len(after)]


def escape_pairs(text, before, after):
    """text with '^' and '~' escaped in a word with two of them (^x^, ~x~,
    ~~x~~), or with one at an edge of text that a character other than a
    space continues (before, after: the characters around text)."""
    def word(m):
        w = m.group()
        edge = (m.start() == 0 and before.strip() != '') \
            or (m.end() == len(text) and after.strip() != '')
        for c in '^~':
            if w.count(c) + edge > 1:
                w = w.replace(c, '\\' + c)
        return w
    return re.sub(r'\S*[\^~]\S*', word, text)


def _escape_start(line):
    """line with a leading block marker escaped: # heading, > quote,
    - + 1. list, --- === rule or underline."""
    if re.match(r'#{1,6}(\s|$)|>|[-+](\s|$)|(-+|=+)\s*$', line):
        return '\\' + line
    return re.sub(r'^(\d+)([.)])(?=\s|$)', r'\1\\\2', line)


def _code_span(text):
    """text as inline code, fenced by more backticks than it contains."""
    n = max(map(len, re.findall('`+', text)), default=0) + 1
    pad = ' ' if text[:1] == '`' or text[-1:] == '`' else ''
    return '`' * n + pad + text + pad + '`' * n


def _elems_to_inline(elems, footnotes=None, plain=False, formulas=None):
    """Convert a list of leaf texels (excluding the NL) to Markdown inline;
    plain: text only, unescaped (code blocks). Images: see image_md.
    footnotes, formulas: the numbered ones so far (counted).

    Formatting is nested over pieces, as Markdown does: a mark stays open
    while the next pieces have it too (bold over code and text, a forced
    line break); spaces at its edges go outside it."""
    from miniword.textmodel.texeltree import get_text
    from miniword.images.images import Image as ImageTexel
    from miniword.footnotes.footnotes import Footnote as FootnoteTexel
    from miniword.core.texels import BR
    from miniword.mdelements.checkbox import Checkbox
    from miniword.mdelements.raw import Raw, RawIcon
    from miniword.formulas.texels import MATH, DisplayFormula
    from miniword.formulas.latex import element_tex
    pieces = []  # (Markdown, its marks; None: keep the open ones)
    for i, elem in enumerate(elems):
        marks = None if plain else _marks(getattr(elem, 'style', {}))
        if isinstance(elem, Checkbox):  # a task list item's
            pieces.append(('[x] ' if elem.checked else '[ ] ', None))
        elif isinstance(elem, (Raw, RawIcon)):  # in the text: inline
            pieces.append(('\n'.join(raw_md(elem)), None))
        elif isinstance(elem, DisplayFormula):  # $$LaTeX$$
            tex = element_tex(elem)
            if elem.number is not None and formulas is not None:
                formulas.append(elem)
                tex += '\\tag{%s}' % (elem.number or len(formulas))
            pieces.append(('$$%s$$' % tex, None))
        elif isinstance(elem, MATH):  # $LaTeX$
            pieces.append(('$%s$' % element_tex(elem), None))
        elif isinstance(elem, BR):
            pieces.append(('\n' if plain else '\\\n', None))
        elif isinstance(elem, FootnoteTexel):
            if footnotes is not None:  # (it is drawn superscript)
                footnotes.append(elem)
                pieces.append(('[^%d]' % len(footnotes), marks and [
                    m for m in marks
                    if m[0] not in ('superscript', 'subscript')]))
        elif isinstance(elem, ImageTexel):
            src = image_src(elem)
            if src:
                alt = _escape(elem.alt, link=True)
                pieces.append(('![%s](%s)' % (alt, src), marks))
        elif plain:
            pieces.append((get_text(elem), None))
        else:
            style = getattr(elem, 'style', {})
            text = get_text(elem)
            if style.get('font_family', '').lower() in (
                    'courier', 'courier new', 'monospace', 'consolas'):
                text = _code_span(text)
            else:
                before, after = '', ''  # the characters around; not text: '['
                if i > 0:
                    prev = elems[i - 1]
                    before = prev.text[-1:] if prev.is_text else '['
                if i + 1 < len(elems):
                    nxt = elems[i + 1]
                    after = nxt.text[:1] if nxt.is_text else '['
                text = _escape(text, before, after, link='href' in style)
            pieces.append((text, marks))

    md, open_marks = '', []

    def close(n):  # all marks from the n-th on; spaces stay outside
        nonlocal md
        body = md.rstrip()
        md = body + ''.join(
            _DELIMS[key][1] + (value + ')' if key == 'href' else '')
            for key, value in reversed(open_marks[n:])) + md[len(body):]
        del open_marks[n:]

    for text, marks in pieces:
        if marks is None or not text.strip():
            md += text
            continue
        n = 0  # the open marks the piece keeps
        while n < len(open_marks) and open_marks[n] in marks:
            n += 1
        close(n)
        core = text.lstrip()
        md += text[:len(text) - len(core)]
        for key, value in marks:
            if (key, value) not in open_marks:
                md += _DELIMS[key][0]
                open_marks.append((key, value))
        md += core
    close(0)
    return md


# Markdown marks of a text style, outermost first: (opening, closing)
_DELIMS = {'href': ('[', ']('), 'strike': ('~~', '~~'),  # (url)
           'bold': ('**', '**'), 'italic': ('*', '*'),
           'superscript': ('^', '^'), 'subscript': ('~', '~')}


def _marks(style):
    """[(mark, value)] of a text style, in the order of _DELIMS."""
    marks = [(key, style.get(key)) for key in ('href', 'strike', 'bold',
                                               'italic') if style.get(key)]
    position = style.get('vertical_position')
    if position in ('superscript', 'subscript'):
        marks.append((position, True))
    return marks


# ---------------------------------------------------------------------------
# Import: Markdown → Document
# ---------------------------------------------------------------------------

def _load(path):
    global _folder
    with open(path, encoding='utf-8-sig') as f:  # also with a BOM
        text = f.read()
    _folder = os.path.dirname(os.path.abspath(path))
    try:
        return _load_mistune(text)
    finally:
        _folder = ''


def image_run(alt, src, size=None, load=False):
    """The run of an image (Markdown, HTML): a data URI embedded, a path
    or URL linked; with load (paste) a URL is loaded now. size: display
    (width, height) in pixels, either may be None - becomes its scale
    if the image's pixel size is known."""
    from miniword.images import imageio
    from miniword.images.images import fetch_image, is_url, memory_path
    if src.startswith('data:'):
        data, path, relative = fetch_image(src), None, False
    else:
        data, (path, relative) = None, memory_path(src, _folder)
        if load and is_url(src) and src not in imageio.external:
            imageio.load_url(src)
    pixels = size and any(size) and imageio.pixel_size(
        data or (path and imageio.external_content(path)))
    return '', {'_image': (alt, data, path, _scale(size, pixels),
                           relative)}


def _image(alt, data, path, scale, relative):
    """The Image texel of an image run (see image_run)."""
    from miniword.images.images import Image
    return Image(data, *scale, alt=alt, path=path, relative=relative)


def _scale(size, pixels):
    """(scale_x, scale_y) for display size (width, height) of an image of
    pixels (width, height); one given keeps the proportions."""
    w, h = size or (None, None)
    if not pixels or not (w or h):
        return 1.0, 1.0
    sx, sy = w and w / pixels[0], h and h / pixels[1]
    return sx or sy, sy or sx


# --- builder: blocks -> document -------------------------------------------
#
# Markdown (mistune, see _md_blocks) and HTML (htmlfilter.py) are both
# turned into a flat list of blocks, like Miniword's paragraphs:
#
#   (ptype, indent, runs[, ps]) a paragraph; ptype 'normal', 'h1'..'h6',
#                               'list', 'numbered', 'continued' (more of
#                               a list item), 'quote', 'pre' or an
#                               alert ('note', 'warning' ...); ps:
#                               more paragraph properties (start_number)
#   ('code', lines, lang[, ptype, indent[, ps]])
#                               a code block (container Code), in a list
#                               item: ptype 'continued'
#   ('raw', lines, lang)        Raw in lang, e.g. a YAML header with its
#                               --- lines (Raw Markdown)
#   ('table', grid[, nheader[, aligns]])
#                               grid: rows of cells (runs or strings);
#                               aligns: per column 'left', 'center',
#                               'right' or None
#
# runs: (text, props); special runs carry '_image' (see image_run),
# '_footnote' (its runs, or text), '_br' (forced line break), '_rule' (in a
# paragraph of ptype 'rule'), '_checkbox' (checked or not), '_html'
# (the source of an HTML block or inline tag: Raw HTML) or '_formula' (its
# texel) instead of text - see _special.

def _build_blocks(doc, blocks):
    """Build blocks into a new doc.textmodel (the space around tables and
    code blocks comes from their boxes' margin, no empty paragraphs).
    Equal image data (e.g. the same data URI twice) ends up as one bytes
    object."""
    from miniword.textmodel.textmodel import TextModel
    from miniword.textmodel.texeltree import grouped
    text, runs, pars, marks = [], [], [], []
    size = 0
    interned = {}

    def add(s, props=None):
        nonlocal size
        if props:
            runs.append((size, size + len(s), props))
        text.append(s)
        size += len(s)

    for block in blocks:
        if block[0] == 'table':
            marks.append((size, _table(*block[1:])))
            pars.append((size, 'normal', 0))  # its paragraph: body
            add('\n')  # the table's own NL
            continue
        if block[0] in ('code', 'raw'):
            _, lines, lang, *par = block
            ptype, indent, *ps = par or ('normal', 0)
            marks.append((size, code_block(lines, lang, block[0] == 'raw')))
            pars.append((size, ptype, indent, *ps))
            add('\n')  # the code block's own NL
            continue
        ptype, indent, block_runs, *ps = block
        for run_text, props in block_runs:
            if props.get('_image'):  # equal data: one object
                alt, data, *rest = props['_image']
                data = interned.setdefault(data, data) if data else data
                props = dict(props, _image=(alt, data, *rest))
            special = _special(props)
            if special is not None:
                marks.append((size, special))
            else:
                add(run_text, props)
        pars.append((size, ptype, indent, *ps))
        add('\n')

    model = TextModel(''.join(text))
    for i, *par in pars:
        _apply_parstyle(model, i, *par)
    for i1, i2, props in runs:
        model.set_properties(i1, i2, **props)
    # zero-width marks, back to front: an insertion only shifts what
    # follows, and marks at the same place keep their order
    for i, texel in reversed(marks):
        piece = model.create_textmodel()
        piece.texel = texel if texel.is_container else grouped([texel])
        model.insert(i, piece)
    doc.textmodel = model


def _special(props):
    """The texel of a special run (see _build_blocks), or None."""
    from miniword.textmodel.texeltree import ENDMARK, grouped, Style
    from miniword.footnotes.footnotes import Footnote
    from miniword.core.texels import BR
    from miniword.mdelements.rule import Rule
    from miniword.mdelements.checkbox import Checkbox
    from miniword.mdelements.raw import RawIcon
    if props.get('_image'):  # with the formatting around it (a link)
        style = {k: v for k, v in props.items() if not k.startswith('_')}
        return _image(*props['_image']).set_style(Style(**style))
    if props.get('_footnote'):
        return Footnote(grouped([_cell_texel(props['_footnote']), ENDMARK]))
    if props.get('_br'):
        return BR()
    if props.get('_rule'):
        return Rule()
    if '_checkbox' in props:
        return Checkbox().set_checked(props['_checkbox'])
    if '_html' in props:
        return RawIcon(props['_html'])
    if '_formula' in props:
        return props['_formula']
    return None


def block_ps(block):
    """The more paragraph properties of a block (see _build_blocks)."""
    if block[0] == 'code':
        return block[5] if len(block) > 5 else {}
    if block[0] == 'table':
        return {}
    return block[3] if len(block) > 3 else {}


def quoted(block):
    """block one quote level deeper (quote_level in its properties); a
    table stays as it is (not in quotes yet)."""
    if block[0] == 'table':
        return block
    ps = block_ps(block)
    ps = dict(ps, quote_level=ps.get('quote_level', 0) + 1)
    if block[0] == 'code':
        _, lines, lang, *par = block
        ptype, indent = par[:2] if par else ('normal', 0)
        return ('code', lines, lang, ptype, indent, ps)
    return block[:3] + (ps,)


def _apply_parstyle(model, nl_pos, ptype, indent, more={}):
    # the styles are named as the ptypes, but 'normal' is 'body', so is
    # 'continued' (more of a list item)
    base = 'body' if ptype in ('normal', 'continued') else ptype
    ps = dict(more, base=base)
    if ptype == 'continued':  # list and numbered: the style's
        ps['paragraph_type'] = ptype
    if ps.get('quote_level') == 1 and base in ('quote',) + _ALERTS:
        del ps['quote_level']  # the style's
    model.set_parstyle(nl_pos, Style(**ps))
    if indent:
        model.set_indent(nl_pos, indent)


def quoted_lines(lines, levels):
    """lines with '> ' per quote level before them; levels: (first line,
    level) of the paragraphs, in order. A blank line between two
    paragraphs has the smaller level of the two ('>' in a quote)."""
    result, prev = [], 0
    bounds = levels + [(len(lines), 0)]
    for (start, level), (end, _) in zip(bounds, bounds[1:]):
        leading = True  # the blank lines before the paragraph
        for line in lines[start:end]:
            leading = leading and not line
            prefix = '> ' * (min(prev, level) if leading else level)
            result.append(prefix + line if line else prefix.rstrip())
        prev = level
    return lines[:bounds[0][0]] + result


def beside_blocks(elems, blocks):
    """A paragraph's elems in parts, each ending with its newline: a
    block (of the classes blocks, e.g. a table) with text beside it is a
    part of its own, so is the text before and after it. Raw (also
    expanded) stays in the text: a block only alone in its paragraph."""
    from miniword.mdelements.raw import Raw, RawIcon
    *content, nl = elems
    parts, current = [], []
    for elem in content:
        if isinstance(elem, blocks) and not isinstance(elem, (Raw, RawIcon)):
            if current:
                parts.append(current + [nl])
                current = []
            parts.append([elem, nl])
        else:
            current.append(elem)
    if current or not parts:  # an empty paragraph stays one
        parts.append(current + [nl])
    return parts


def block_md(block):
    """The Markdown lines of a paragraph that is one block: a rule, Raw,
    a code block or a table."""
    from miniword.mdelements.rule import Rule
    from miniword.mdelements.raw import Raw, RawIcon
    from miniword.mdelements.code import Code
    if isinstance(block, Rule):
        return ['---']
    if isinstance(block, (Raw, RawIcon)):
        return raw_md(block)
    if isinstance(block, Code):
        return code_md(block)
    return _table_to_md(block)


def code_block(lines, lang='', raw=False):
    """A Code texel of lines (strings); raw: a Raw in lang."""
    from miniword.mdelements.code import Code
    from miniword.mdelements.raw import Raw
    cls = Raw if raw else Code
    return cls.from_text('\n'.join(lines), lang)


# the languages of Raw that Markdown writes as they are (else: left out)
RAW_LANGS = ('html', 'markdown')


def raw_md(raw):
    """The Markdown lines of Raw (Raw, RawIcon): its source if Markdown
    writes its language (RAW_LANGS), TeX as a formula, else none."""
    from miniword.formulas.latex import split_math
    if raw.lang == 'tex':
        source, display = split_math(raw.source)
        mark = '$$' if display else '$'
        return (mark + source + mark).split('\n')
    if raw.lang in RAW_LANGS:
        return raw.source.split('\n')
    return []


def code_md(code):
    """The Markdown lines of a code block: fenced (longer than any
    backticks in it)."""
    lines = code.source.split('\n')
    ticks = max(map(len, re.findall('`+', '\n'.join(lines))), default=0)
    fence = '`' * max(3, ticks + 1)
    return [fence + code.lang] + lines + [fence]


def _table(grid, nheader=1, aligns=()):
    """A Table texel from a 2-D list of cells (see _cell_texel); aligns:
    the columns' alignment, of their cells' paragraphs."""
    from miniword.tables.tables import Table
    styles = [{'alignment': a} if a else {} for a in aligns] \
        or [{}] * len(grid[0])
    table = Table(*[(_cell_texel(cell), Style(**styles[c]))
                    for row in grid for c, cell in enumerate(row)],
                  ncols=len(grid[0]))
    return table.set_nheader(nheader) if nheader else table


_INLINE_PROPS = {'strong': {'bold': True}, 'emphasis': {'italic': True},
                 'strikethrough': {'strike': True},
                 'superscript': {'vertical_position': 'superscript'},
                 'subscript': {'vertical_position': 'subscript'}}


def _inline_runs(nodes, props={}, notes={}):
    """Runs (text, props) of mistune inline nodes; notes: the footnotes'
    texts by key."""
    runs = []
    for node in nodes:
        t, children = node.get('type'), node.get('children', [])
        if t in ('text', 'raw_text'):
            runs.append((html.unescape(node.get('raw', '')), props))
        elif t == 'softbreak':
            runs.append((' ', props))
        elif t == 'inline_math':  # as text: a line break as a softbreak
            texel = math_texel(node['raw'])
            if texel is None:
                runs.append((node['raw'].replace('\n', ' '), props))
            else:
                runs.append(('', {'_formula': texel}))
        elif t == 'linebreak' or t == 'inline_html' \
                and _BR.fullmatch(node.get('raw', '')):
            runs.append(('', {'_br': True}))
        elif t == 'inline_html':
            runs.append(('', {'_html': node.get('raw', '')}))
        elif t == 'footnote_ref':
            key = node.get('raw')
            runs.append(('', {'_footnote': notes.get(key, key)}))
        elif t == 'codespan':
            runs.append((node.get('raw', ''),
                         dict(props, font_family='Courier New')))
        elif t == 'image':  # in a link: with its href
            alt = ''.join(text for text, _ in _inline_runs(children))
            text, image = image_run(alt, node['attrs'].get('url', ''))
            runs.append((text, dict(props, **image)))
        elif t == 'link':
            runs += _inline_runs(children,
                                 dict(props, href=node['attrs'].get('url')),
                                 notes)
        else:
            runs += _inline_runs(children,
                                 dict(props, **_INLINE_PROPS.get(t, {})),
                                 notes)
    return runs


def _cell_texel(cell):
    """The content of a table cell: a string, or runs (text with props,
    special runs; see _build_blocks)."""
    from miniword.textmodel.textmodel import TextModel
    from miniword.textmodel.texeltree import Text, grouped
    if isinstance(cell, str):
        return Text(cell)
    model = TextModel('')
    for text, props in cell:
        pos = len(model)
        special = _special(props)
        if special is not None:
            piece = model.create_textmodel()
            piece.texel = grouped([special])
            model.insert(pos, piece)
        elif text:
            model.insert_text(pos, text)
            if props:
                model.set_properties(pos, pos + len(text), **props)
    return model.texel


def _register_styles(doc, preset='github', overwrite=True, skip=()):
    """Register the MD paragraph styles (h1..h6, body, list, numbered,
    quote, pre) on doc.basestyles.

    overwrite=False skips any name doc already defines, instead of
    replacing it -- used when pasting into an already-open document, whose
    existing styles of the same name (if any) should win.
    skip: names to never touch -- used for roles _adopt_existing_styles
    already resolved to one of doc's own (differently-named) styles, so a
    second, disconnected style under the parser's canonical name doesn't
    also get added.
    """
    from miniword.io.mdstyles import preset as md_preset
    styles, _ = md_preset(preset)
    if overwrite and doc.basestyles.contains('normal'):
        doc.basestyles.delete('normal')  # body is the normal style
    for name, style in styles.items():
        if name in skip:
            continue
        if not overwrite and (doc.basestyles.contains(name)
                              or name not in _CANONICAL_ROLES):
            continue  # pasting: no header/footer styles
        doc.basestyles.set(name, style)


_ALERTS = ('note', 'tip', 'important', 'warning', 'caution')
_CANONICAL_ROLES = set(_ALERTS) | {'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
                                    'body', 'list', 'numbered', 'quote',
                                    'pre', 'rule'}


def _adopt_existing_styles(textmodel, doc):
    """Rename textmodel's paragraph styles to whatever name doc's own
    basestyles already uses for the same role (e.g. its own 'h1'-tagged
    heading style, however it's actually named), so pasted content matches
    the target document's look instead of introducing a second,
    disconnected style under the parser's canonical name.

    Returns the set of canonical role names doc already had a match for --
    the caller should skip registering a fallback style for those (see
    _register_styles's skip= parameter).
    """
    from miniword.textmodel.utils import iter_paragraphs
    from miniword.textmodel.texeltree import NewLine
    from miniword.io.mdstyles import role_keys, ROLES

    role_to_key = role_keys(doc)
    keys = {name: role_to_key.get(ROLES.get(name, name))
            for name in _CANONICAL_ROLES}  # body: doc's normal style
    remap = {name: key for name, key in keys.items()
             if key and key != name}

    if remap:
        for i1, i2, elems in iter_paragraphs(textmodel.get_xtexel(), 0):
            nl = elems[-1]
            if not isinstance(nl, NewLine):
                continue
            base = nl.parstyle.get('base')
            if base in remap:
                textmodel.set_parstyle(
                    i2 - 1, updated_style(nl.parstyle, dict(base=remap[base])))

    return {name for name, key in keys.items() if key}


def md_text_to_fragment(text, target_doc):
    """Parse Markdown text into a texel fragment for insertion into an
    already-open document (e.g. via Editor.insert_texel()).

    Paragraphs whose role (heading, list, ...) target_doc already has a
    style for adopt that style's name (see _adopt_existing_styles); any
    other roles get the standard MD styles registered as a fallback (see
    _register_styles(..., overwrite=False)). Embedded images carry their
    data in the Image texels. No new Document is created. Also
    \\(...\\) and \\[...\\] are formulas (see latex_math).
    """
    from types import SimpleNamespace
    from miniword.textmodel.textmodel import TextModel

    shim = SimpleNamespace(textmodel=TextModel(''))
    _build_mistune(shim, text, [latex_math])

    covered = _adopt_existing_styles(shim.textmodel, target_doc)
    _register_styles(target_doc, overwrite=False, skip=covered)
    return shim.textmodel.texel


def image_src(image):
    """The URL of image in Markdown, by images: its data embedded (a
    data URL) or its path / URL (file paths relative to _folder); ''
    if it has neither."""
    from miniword.images.images import file_path, image_mime
    data = image.content
    if image.path and (images != 'data' or not data):
        return file_path(image, _folder)
    if not data:
        return ''
    src = 'data:%s;base64,' % image_mime(data)
    if images == 'short':
        return src + '…'
    return src + base64.b64encode(data).decode('ascii')


def fragment_to_md(textmodel, doc, mode='link'):
    """Markdown of textmodel - copied (Copy as Markdown) or the whole
    document - with the styles of doc; images by mode (see images)."""
    from types import SimpleNamespace
    global images
    images = mode
    try:
        return _doc_to_md(SimpleNamespace(textmodel=textmodel,
                                          basestyles=doc.basestyles))
    finally:
        images = 'data'


def get_menus(doc):
    """Return plugin menus for doc. Only adds a Markdown menu for MD documents."""
    from miniword.io.mdstyles import menu_items
    if getattr(doc, 'home_format', None) not in ('md', 'markdown'):
        return []
    return [("&Markdown", menu_items())]


# --- parser (mistune) ---------------------------------------------------------

def _load_mistune(text):
    """Import using mistune for more accurate MD parsing."""
    from miniword.core.document import Document

    doc = Document()
    _register_styles(doc)
    _build_mistune(doc, text)
    return doc


# a YAML header (pandoc, Obsidian, Hugo): at the start, ends with --- or ...
_YAML = re.compile(r'---[ \t]*\n(?![ \t]*\n).*?\n(?:---|\.\.\.)[ \t]*$',
                   re.S | re.M)


def _build_mistune(doc, text, plugins=()):
    """Parse text as Markdown and build it into doc.textmodel; doc only
    needs that attribute (paste: a stand-in, see md_text_to_fragment).
    plugins: more mistune plugins."""
    import mistune
    header = []
    m = _YAML.match(text)
    if m:
        header = [('raw', m.group().split('\n'), 'markdown')]
        text = text[m.end():]
    nodes = mistune.create_markdown(
        renderer='ast',
        plugins=['footnotes', 'strikethrough', 'table',
                 'superscript', 'subscript', 'task_lists',
                 math_as_text, *plugins])(text)
    _build_blocks(doc, header + _md_blocks(nodes))
    count_tags(doc.textmodel.texel)


def math_as_text(md):
    """mistune plugin: math ($...$, $$...$$) as tokens with their whole
    source, see math_texel."""
    def parser(kind):
        def parse(_parser, m, state):
            state.append_token({'type': kind, 'raw': m.group()})
            return m.end()
        return parse

    def parse_block(_parser, m, state):
        # "text\" on the line before (GitHub's documentation): the $$ line
        # ends the paragraph, so it is no line break; GitHub drops it
        last = state.last_token()
        if last and last['type'] == 'paragraph':
            last['text'] = re.sub(r'(?<!\\)((?:\\\\)*)\\\n$', r'\1\n',
                                  last['text'])
        return parser('block_math')(_parser, m, state)
    md.block.register('block_math', BLOCK_MATH_PATTERN, parse_block,
                      before='list')
    md.inline.register('inline_math', INLINE_MATH_PATTERN,
                       parser('inline_math'), before='codespan')


def latex_math(md):
    """mistune plugin: also \\(...\\) and \\[...\\] are math, as many
    programs write it; as tokens with $ and $$. Only for pasting: in
    Markdown they are escaped brackets."""
    def parser(kind):
        def parse(_parser, m, state):
            source = m.group().strip()
            if getattr(state, 'in_link', False):  # (our export escapes [])
                state.append_token({'type': 'text', 'raw': source[1]})
                return m.start() + 2
            mark = '$$' if source.startswith('\\[') else '$'
            state.append_token({'type': kind,
                                'raw': mark + source[2:-2] + mark})
            return m.end()
        return parse
    # (no blank line in it: that ends a paragraph)
    display = r'\\\[(?:(?!\n[ \t]*\n)[^\\]|\\[^\]])+?\\\]'
    md.block.register('latex_block',
                      r'^ {0,3}' + display + r'[ \t]*(?:\n|$)',
                      parser('block_math'), before='list')
    md.inline.register('latex_inline',
                       r'\\\((?:[^\\]|\\[^)])+?\\\)|' + display,
                       parser('inline_math'), before='escape')


def math_texel(source):
    """The formula of Markdown math source: $...$ in the text, $$...$$ a
    displayed one; None for LaTeX the import doesn't know (it stays text,
    a block Raw Markdown). $`...`$ (GitHub) is $...$."""
    from miniword.formulas.latex import formula, display_formula
    if source.startswith('$$'):
        return display_formula(source[2:-2])
    return formula(re.fullmatch(r'\$(`*)(.*)\1\$', source, re.S)[2])


def count_tags(texel, count=0):
    """Make the displayed formulas in texel counted whose \\tag is the
    number they get so (as the export writes it); others keep it as their
    label. count: the numbered ones before. Returns the count after."""
    from miniword.formulas.texels import DisplayFormula
    for child in getattr(texel, 'childs', ()):
        if not isinstance(child, DisplayFormula):
            count = count_tags(child, count)
        elif child.number is not None:
            count += 1
            if child.number == str(count):
                child.number = ''  # (new, not yet shared)
    return count


def _md_blocks(nodes):
    """The blocks (see _build_blocks) of a mistune AST."""
    notes = {item['attrs']['key']: _note_runs(item.get('children', []))
             for node in nodes if node.get('type') == 'footnotes'
             for item in node.get('children', [])}
    blocks = []

    def runs(node):
        return _inline_runs(node.get('children', []), notes=notes)

    def visit(node, quote=None):  # quote: in a quote, its style
        t = node.get('type')
        if t == 'heading':
            level = node.get('attrs', {}).get('level', 1)
            blocks.append(('h%d' % level, 0, runs(node)))
        elif t == 'paragraph':
            blocks.append((quote or 'normal', 0, runs(node)))
        elif t == 'list':
            visit_list(node, 0)
        elif t == 'block_code':
            info = (node.get('attrs', {}).get('info') or '').split()
            lang = info[0] if info else ''  # ```python ...
            lines = node.get('raw', '').rstrip('\n').split('\n')
            blocks.append(('code', lines, lang))
        elif t == 'table':
            grid, nheader, aligns = _table_grid(node)
            if grid:
                blocks.append(('table', grid, nheader, aligns))
        elif t == 'block_quote':
            kind, children = _alert(node.get('children', []))
            # an outer quote right after another one: an empty
            # paragraph keeps the two apart
            if quote is None and blocks and \
                    block_ps(blocks[-1]).get('quote_level'):
                blocks.append(('normal', 0, []))
            n = len(blocks)
            for child in children:
                visit(child, quote=kind)
            blocks[n:] = map(quoted, blocks[n:])  # one level deeper
        elif t == 'thematic_break':
            blocks.append(_RULE)
        elif t == 'block_math':
            source = node['raw'].strip()
            texel = math_texel(source)
            if texel is None:
                blocks.append(('raw', source.split('\n'), 'markdown'))
            else:
                blocks.append(('normal', 0, [('', {'_formula': texel})]))
        elif t == 'block_html':
            source = node.get('raw', '').rstrip('\n')
            blocks.append(('normal', 0, [('', {'_html': source})]))

    def visit_list(node, depth):
        attrs = node.get('attrs', {})
        ptype = 'numbered' if attrs.get('ordered') else 'list'
        # every numbered list starts anew, as in Markdown (Miniword would
        # count on across other paragraphs)
        start = {'start_number': attrs.get('start', 1)} \
            if ptype == 'numbered' else {}
        for item in node.get('children', []):
            box = []  # a task list item's checkbox, before its text
            if item.get('type') == 'task_list_item':
                box = [('', {'_checkbox': item['attrs'].get('checked')})]
            first = ptype  # the item's first paragraph, then more of it
            for child in item.get('children', []):
                if child.get('type') == 'list':
                    visit_list(child, depth + 1)
                elif child.get('type') in ('paragraph', 'block_text'):
                    blocks.append((first, depth, box + runs(child), start))
                    first, start, box = 'continued', {}, []
                elif child.get('type') == 'block_code':
                    visit(child)  # the code block, more of the item
                    blocks[-1] += ('continued', depth)
                else:
                    visit(child)

    for node in nodes:
        visit(node)
    return blocks


_RULE = ('rule', 0, [('', {'_rule': True})])  # the block of a rule


def _alert(children):
    """(style, children) of a quote: an alert's ('note', 'warning' ...)
    if its first line is [!NOTE] etc. alone, without that line; else
    ('quote', children)."""
    first = children[0].get('children', []) if children else []
    m = first and first[0].get('type') == 'text' \
        and re.fullmatch(r'\[!(\w+)\]\s*', first[0].get('raw', ''))
    kind = m and m.group(1).lower()
    after = first[1:]  # [!NOTE] must be alone: a line break, or nothing
    if kind not in _ALERTS or after and after[0].get('type') != 'softbreak':
        return 'quote', children
    head = [dict(children[0], children=after[1:])] if after[1:] else []
    return kind, head + children[1:]


def _note_runs(nodes):
    """The runs of a footnote's mistune nodes: its paragraphs, separated
    by a forced line break (a footnote has one paragraph)."""
    runs = []
    for node in nodes:
        if node.get('type') == 'blank_line':
            continue
        if runs:
            runs.append(('', {'_br': True}))
        if node.get('type') == 'paragraph':
            runs += _inline_runs(node.get('children', []))
        else:  # e.g. a code block
            runs.append((_plain_text([node]), {}))
    return runs


def _plain_text(nodes):
    """The text of mistune nodes, without formatting (a footnote's)."""
    parts = []
    for node in nodes:
        t = node.get('type')
        if t in ('text', 'raw_text'):
            parts.append(html.unescape(node.get('raw', '')))
        elif t in ('codespan', 'inline_math'):
            parts.append(node.get('raw', ''))
        elif t in ('softbreak', 'linebreak'):
            parts.append(' ')
        else:
            parts.append(_plain_text(node.get('children', [])))
    return ''.join(parts)


def _table_grid(node):
    """2-D list of cells (runs, see _inline_runs) of a mistune table, the
    number of header rows and the columns' alignments."""
    grid, nheader, aligns = [], 0, []
    for child in node.get('children', []):
        if child.get('type') == 'table_head':
            grid.append([_inline_runs(c.get('children', []))
                         for c in child.get('children', [])])
            aligns = [c.get('attrs', {}).get('align')
                      for c in child.get('children', [])]
            nheader = 1
        elif child.get('type') == 'table_body':
            for tr in child.get('children', []):
                grid.append([_inline_runs(c.get('children', []))
                             for c in tr.get('children', [])])
    return grid, nheader, aligns


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

def _formula_runs(texel):
    """The text runs of a formula's content texel, also in its
    containers; None for a foreign texel (not a formula's element; Raw
    is its LaTeX)."""
    from miniword.formulas.texels import runs, MATH, Delimiter, Kern
    from miniword.mdelements.raw import Raw, RawIcon
    for item in runs(texel):
        if isinstance(item, str):
            yield item
        elif isinstance(item, (Delimiter, Kern, Raw, RawIcon)):
            continue  # (no slots)
        elif isinstance(item, MATH):
            for slot in item.childs[1::2]:
                yield from _formula_runs(slot)
        else:
            yield None


def _check_md(doc):
    """Return list of features that cannot be represented in Markdown."""
    from miniword.textmodel.utils import iter_paragraphs
    from miniword.textmodel.texeltree import NewLine
    from miniword.tables.tables import Table as TableTexel
    from miniword.images.images import Image as ImageTexel
    from miniword.footnotes.footnotes import Footnote as FootnoteTexel
    from miniword.mdelements.rule import Rule
    from miniword.mdelements.checkbox import Checkbox
    from miniword.mdelements.raw import Raw, RawIcon
    from miniword.formulas.texels import MATH

    _OK_BASES  = set(_ALERTS) | {
        'normal', 'body', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
        'pre', 'list', 'numbered', 'quote', 'rule'}
    _OK_PTYPES = {'normal', 'list', 'numbered', 'continued'}
    _OK_PAR    = {'base', 'paragraph_type', 'start_number', 'quote_level'}
    _OK_CHAR   = {'bold', 'italic', 'font_family', 'href', 'strike',
                  'vertical_position'}
    _MONO      = {'courier', 'courier new', 'monospace', 'consolas',
                  'lucida console'}

    issues = set()
    texel = doc.textmodel.get_xtexel()
    numbered = set()  # levels of the current list with a numbered item

    for _i1, _i2, elems in iter_paragraphs(texel, 0):
        nl = elems[-1]
        if not isinstance(nl, NewLine):
            continue
        ps = nl.parstyle
        ptype = ps.get('paragraph_type') or doc.basestyles.base_style(
            ps).get('paragraph_type', 'normal')
        if ptype == 'continued':
            pass  # more of an item: the list goes on
        elif ptype not in ('list', 'numbered'):
            numbered = set()  # the list ends
            if nl.indent:  # only list levels are indented in Markdown
                issues.add("indented paragraph")
        else:
            numbered = {k for k in numbered if k <= nl.indent}
            if ps.get('start_number') is not None \
                    and nl.indent in numbered:
                issues.add("numbering restarted within a list")
            if ptype == 'numbered':
                numbered.add(nl.indent)
            else:  # a bullet list on this level: the numbered one ends
                numbered.discard(nl.indent)
        if ps.get('base', 'normal') not in _OK_BASES \
                and ps['base'] != doc.basestyles.normal_key():
            issues.add("custom paragraph style")
        if ps.get('paragraph_type', 'normal') not in _OK_PTYPES:
            issues.add("paragraph type '%s'" % ps.get('paragraph_type'))
        for key in ps:
            if key not in _OK_PAR:
                issues.add("paragraph attribute '%s'" % key)
        for elem in elems[:-1]:
            if isinstance(elem, FootnoteTexel):
                continue
            if isinstance(elem, Rule):
                if len(elems) != 2:  # not alone in its paragraph
                    issues.add("horizontal rule within text")
                continue
            if isinstance(elem, (Raw, RawIcon)):
                # in the text a blank line ends the paragraph
                if len(elems) != 2 and re.search(r'\n\s*\n', elem.source):
                    issues.add("raw with a blank line within text")
                continue
            if isinstance(elem, MATH):
                found = list(_formula_runs(elem))
                if None in found:
                    issues.add("foreign content in formulas")
                continue
            if isinstance(elem, Checkbox):
                at_start = elem is elems[0] and ptype in ('list', 'numbered')
                if not at_start:
                    issues.add("checkbox not at the start of a list item")
                continue
            if isinstance(elem, (TableTexel, ImageTexel)):
                if isinstance(elem, ImageTexel):
                    if elem.scale_x != 1.0 or elem.scale_y != 1.0:
                        issues.add("image size/scale")
                    if elem.crop is not None:
                        issues.add("image crop")
                elif isinstance(elem, TableTexel):
                    if any(len(s) > 1 for s in _alignment_sets(elem)):
                        issues.add("cells of a table column aligned "
                                   "differently")
                    if elem.nheader == 0:
                        issues.add("tables without header row (empty header added)")
                    elif elem.nheader > 1:
                        issues.add("tables with multiple header rows")
                continue
            style = getattr(elem, 'style', {})
            for key, val in style.items():
                if key == 'font_family':
                    if str(val).lower() not in _MONO:
                        issues.add("custom font")
                elif key not in _OK_CHAR:
                    issues.add("character attribute '%s'" % key)

    return sorted(issues)


register_import("Markdown", ["md", "markdown"], _load, lossless=False)
register_paste_as("&Markdown", md_text_to_fragment)
register_copy_as("&Markdown", fragment_to_md)
register_export("Markdown", ["md", "markdown"], _save,
                lossless=False, check_fn=_check_md)


# ---------------------------------------------------------------------------
# Quick test
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def _extract_pars(doc):
    """Extract list of (base, ptype, indent, runs) from a loaded Document.

    runs: list of (text, style_dict) for each leaf texel in the paragraph.
    """
    from miniword.textmodel.utils import iter_paragraphs
    from miniword.textmodel.texeltree import NewLine, get_text
    from miniword.core.styles import style_default, updated
    result = []
    for i1, i2, elems in iter_paragraphs(doc.textmodel.get_xtexel(), 0):
        nl = elems[-1]
        if not isinstance(nl, NewLine):
            continue
        basestyle = doc.basestyles.base_style(nl.parstyle) or style_default
        ps     = updated(basestyle, nl.parstyle)
        base   = ps.get('base', 'normal')
        ptype  = ps.get('paragraph_type', 'normal')
        indent = nl.indent
        runs   = [(get_text(e), dict(getattr(e, 'style', {})))
                  for e in elems[:-1]
                  if get_text(e)]
        if runs:
            result.append((base, ptype, indent, runs))
    return result


def _parse(md):
    """Parse a MD string; see _extract_pars."""
    return _extract_pars(_load_mistune(md))


def test_00():
    "normal paragraph"
    pars = _parse("Hello world\n")
    assert len(pars) == 1
    base, ptype, indent, runs = pars[0]
    assert base  == 'body'
    assert ptype == 'normal'
    assert ''.join(t for t, _ in runs) == 'Hello world'


def test_01(load=_load_mistune):
    "headings h1–h3"
    pars = _extract_pars(load("# Heading 1\n## Heading 2\n### Heading 3\n"))
    assert pars[0][0] == 'h1'
    assert pars[1][0] == 'h2'
    assert pars[2][0] == 'h3'
    assert ''.join(t for t, _ in pars[0][3]) == 'Heading 1'
    assert ''.join(t for t, _ in pars[1][3]) == 'Heading 2'
    assert ''.join(t for t, _ in pars[2][3]) == 'Heading 3'


def test_01b(load=_load_mistune):
    "indented ATX headings (up to 3 leading spaces) are still recognized"
    pars = _extract_pars(load("## Section\n   ### Sub A\n   ### Sub B\n"))
    assert pars[0][0] == 'h2'
    assert pars[1][0] == 'h3'
    assert pars[2][0] == 'h3'
    assert ''.join(t for t, _ in pars[1][3]) == 'Sub A'
    assert ''.join(t for t, _ in pars[2][3]) == 'Sub B'


def test_02():
    "heading with continuation line"
    pars = _parse("# Title\n\nParagraph text.\n")
    assert pars[0][0] == 'h1'
    assert ''.join(t for t, _ in pars[0][3]) == 'Title'
    assert pars[1][0] == 'body'


def test_03():
    "bold and italic"
    pars = _parse("Normal **bold** *italic* end\n")
    assert len(pars) == 1
    runs = pars[0][3]
    texts  = [t for t, _ in runs]
    styles = {t: s for t, s in runs}
    assert 'bold'   in texts
    assert 'italic' in texts
    assert styles['bold'].get('bold') == True
    assert styles['bold'].get('italic') != True
    assert styles['italic'].get('italic') == True
    assert styles['italic'].get('bold') != True


def test_03b():
    "single-character italic and bold"
    pars = _parse("*a* and **b**\n")
    runs = pars[0][3]
    styles = {t: s for t, s in runs}
    assert 'a' in styles, f"runs: {runs}"
    assert styles['a'].get('italic') == True
    assert 'b' in styles
    assert styles['b'].get('bold') == True


def test_04():
    "bold+italic combined"
    pars = _parse("***both***\n")
    runs = pars[0][3]
    assert len(runs) == 1
    text, style = runs[0]
    assert text == 'both'
    assert style.get('bold')   == True
    assert style.get('italic') == True


def test_05():
    "inline code"
    pars = _parse("Use `print()` here\n")
    runs = pars[0][3]
    styles = {t: s for t, s in runs}
    assert 'print()' in styles
    fam = styles['print()'].get('font_family', '')
    assert 'Courier' in fam or 'courier' in fam.lower() or 'mono' in fam.lower()


def test_06():
    "unordered list — top-level items have indent 0"
    pars = _parse("- Alpha\n- Beta\n")
    assert len(pars) == 2
    for base, ptype, indent, runs in pars:
        assert ptype  == 'list'
        assert indent == 0
    assert ''.join(t for t, _ in pars[0][3]) == 'Alpha'
    assert ''.join(t for t, _ in pars[1][3]) == 'Beta'


def test_07():
    "ordered list — top-level items have indent 0"
    pars = _parse("1. First\n2. Second\n")
    assert len(pars) == 2
    for base, ptype, indent, runs in pars:
        assert ptype  == 'numbered'
        assert indent == 0


def test_08():
    "nested list — deeper indent"
    pars = _parse("- Top\n  - Nested\n")
    assert pars[0][2] < pars[1][2]   # nested has higher indent


def test_08b():
    "list uniformly indented by 2 spaces (e.g. under a lead-in paragraph) is still top-level"
    pars = _parse("  - Alpha\n  - Beta\n  - Gamma\n")
    assert len(pars) == 3
    for base, ptype, indent, runs in pars:
        assert ptype  == 'list'
        assert indent == 0


def test_08c():
    "nesting inside a uniformly-indented list is still relative, not absolute"
    pars = _parse("  - Top\n    - Nested\n  - Top again\n")
    assert [indent for base, ptype, indent, runs in pars] == [0, 1, 0]


def test_08d(load=_load_mistune):
    "three-level nested list (with continuation line) ends up in NewLine.indent"
    md = ("- Top\n  continued.\n"
          "  - Level 1\n"
          "    - Level 2a\n"
          "    - Level 2b\n"
          "  - Level 1 again\n")
    pars = _extract_pars(load(md))
    assert [indent for base, ptype, indent, runs in pars] == [0, 1, 2, 2, 1]


def test_09():
    "list item with continuation line"
    pars = _parse("- First line\n  continues here\n- Second\n")
    assert len(pars) == 2
    text0 = ''.join(t for t, _ in pars[0][3])
    assert 'First line' in text0
    assert 'continues here' in text0
    assert pars[1][2] == 0


def code_texts(texel):
    """(lang, text) of each code block (Code) in texel."""
    from miniword.mdelements.code import Code
    from miniword.textmodel.texeltree import get_text
    if isinstance(texel, Code):
        return [(texel.lang, get_text(texel.childs[1]))]
    return [c for child in getattr(texel, 'childs', ())
            for c in code_texts(child)]


def test_10():
    "a fenced code block becomes a code block (Code) of its lines"
    doc = _load_mistune("```\nfirst line\nsecond line\n```\n")
    assert code_texts(doc.textmodel.texel) == \
        [('', 'first line\nsecond line')]


def test_11():
    "export roundtrip: headings, lists and code block"
    import tempfile, os
    md = "# Title\n\nNormal text.\n\n- Item one\n- Item two\n\n```\ncode here\n```\n"
    with tempfile.NamedTemporaryFile(suffix='.md', delete=False,
                                     mode='w', encoding='utf-8') as f:
        f.write(md)
        path = f.name
    try:
        doc = _load(path)
        out = _doc_to_md(doc)
        assert '# Title'     in out
        assert 'Normal text' in out
        assert '- Item one'  in out
        assert '- Item two'  in out
        assert '```'         in out
        assert 'code here'   in out
    finally:
        os.unlink(path)


def test_12(load=_load_mistune):
    "table import"
    from miniword.textmodel.utils import iter_paragraphs
    from miniword.textmodel.texeltree import get_text
    from miniword.tables import Table as TableTexel
    md = "| A | B |\n| --- | --- |\n| C | D |\n"
    doc = load(md)
    table = None
    for i1, i2, elems in iter_paragraphs(doc.textmodel.get_xtexel(), 0):
        content = elems[:-1]
        if content and isinstance(content[0], TableTexel):
            table = content[0]
            break
    assert table is not None
    assert table.nrows == 2
    assert table.ncols == 2
    cells = table.childs[1::2]
    assert [get_text(c) for c in cells] == ['A', 'B', 'C', 'D']


def test_13(load=_load_mistune):
    "table export"
    md = "| Name | City |\n| --- | --- |\n| Einstein | Ulm |\n| Darwin | Shrewsbury |\n"
    doc = load(md)
    out = _doc_to_md(doc)
    assert '| Name' in out
    assert '| ---' in out
    assert '| Einstein' in out
    assert '| Darwin' in out


def test_14(load=_load_mistune):
    "no blank paragraphs around a table or a code block (the space "
    "around them: their boxes' margin)"
    from miniword.textmodel.utils import iter_paragraphs
    from miniword.textmodel.texeltree import NewLine, get_text
    from miniword.tables import Table as TableTexel
    from miniword.mdelements.code import Code

    def bases(md):
        doc = load(md)
        result = []
        for _i1, _i2, elems in iter_paragraphs(doc.textmodel.get_xtexel(), 0):
            nl = elems[-1]
            if not isinstance(nl, NewLine) or nl.is_endmark:
                continue
            content = elems[:-1]
            if content and isinstance(content[0], TableTexel):
                result.append('table')
            elif content and isinstance(content[0], Code):
                result.append('code')
            else:
                text = ''.join(get_text(e) for e in content)
                result.append('blank' if not text.strip() else \
                              nl.parstyle.get('base', 'normal'))
        return result

    bs = bases("Before.\n\n| A | B |\n| - | - |\n| C | D |\n\nAfter.\n")
    ti = bs.index('table')
    assert 'blank' not in bs
    assert bs[ti - 1] == bs[ti + 1] == 'body'

    bs = bases("Before.\n\n```\ncode\n```\n\nAfter.\n")
    ci = bs.index('code')
    assert bs[ci - 1:ci + 2] == ['body', 'code', 'body']


def test_15():
    "blockquote import and export roundtrip"
    pars = _parse("> First line\n> Second line\n")  # one paragraph
    assert [(base, runs[0][0]) for base, _, _, runs in pars] == \
        [('quote', 'First line Second line')]

    doc = _load_mistune("> Hello\n>\n> World\n")  # two paragraphs
    out = _doc_to_md(doc)
    assert out == "> Hello\n>\n> World\n"  # one quote, kept apart
    pars = _extract_pars(_load_mistune(out))
    assert [runs[0][0] for *_, runs in pars] == ['Hello', 'World']


def test_16(load=_load_mistune):
    "no blank paragraphs around quotes (two quotes in a row: one)"
    from miniword.textmodel.utils import iter_paragraphs
    from miniword.textmodel.texeltree import NewLine, get_text

    def bases(md):
        doc = load(md)
        result = []
        for _i1, _i2, elems in iter_paragraphs(doc.textmodel.get_xtexel(), 0):
            nl = elems[-1]
            if not isinstance(nl, NewLine) or nl.is_endmark:
                continue
            text = ''.join(get_text(e) for e in elems[:-1])
            base = nl.parstyle.get('base', 'normal')
            result.append('blank' if not text.strip() else base)
        return result

    bs = bases("Before.\n\n> Quote line\n\nAfter.\n")
    assert bs == ['body', 'quote', 'body']
    assert bases("> a\n\n> b\n") == ['quote', 'blank', 'quote']


def test_17():
    "image export"
    from miniword.core.document import Document
    from miniword.images.images import Image as ImageTexel
    from miniword.textmodel.texeltree import grouped, Text, NL

    doc = Document()

    # default scale — no warnings
    img = ImageTexel(b'\x89PNG\r\n\x1a\n', alt='photo.png')
    doc.textmodel.texel = grouped([Text('before '), img, Text(' after'), NL])
    warnings = _check_md(doc)
    assert "images" not in warnings
    assert "image size/scale" not in warnings
    md = _doc_to_md(doc)
    assert '![photo.png](data:image/png;base64,' in md
    assert 'before' in md and 'after' in md

    # non-default scale — warns
    img_scaled = img.set_scale_x(0.5).set_scale_y(0.5)
    doc.textmodel.texel = grouped([img_scaled, NL])
    warnings = _check_md(doc)
    assert "image size/scale" in warnings

    # crop set — warns
    img_cropped = img.set_crop((10, 10, 100, 100))
    doc.textmodel.texel = grouped([img_cropped, NL])
    warnings = _check_md(doc)
    assert "image crop" in warnings


def test_18():
    "check_md warns about tables without header row"
    from miniword.core.document import Document
    from miniword.tables.tables import from_strings as mk_table
    from miniword.textmodel.texeltree import grouped, NL

    doc = Document()
    table = mk_table([['A', 'B'], ['1', '2']])  # nheader=0 by default
    doc.textmodel.texel = grouped([table, NL])
    warnings = _check_md(doc)
    assert any("without header" in w for w in warnings)


def test_19():
    "table with nheader=0"
    from miniword.core.document import Document
    from miniword.tables.tables import from_strings as mk_table
    from miniword.textmodel.texeltree import grouped, NL

    doc = Document()
    table = mk_table([['A', 'B'], ['1', '2']])  # nheader=0
    doc.textmodel.texel = grouped([table, NL])
    md = _doc_to_md(doc)
    lines = [l for l in md.splitlines() if l.startswith('|')]
    assert lines[0].replace('|', '').strip() == ''   # empty header
    assert '---' in lines[1]                          # separator
    assert 'A' in lines[2]                            # first data row


def test_20():
    "table with nheader=1 roundtrip"
    from miniword.core.document import Document
    from miniword.tables.tables import from_strings as mk_table
    from miniword.textmodel.texeltree import grouped, NL

    doc = Document()
    table = mk_table([['Name', 'Age'], ['Alice', '30']])
    table = table.set_nheader(1)
    doc.textmodel.texel = grouped([table, NL])
    warnings = _check_md(doc)
    assert not any("header" in w for w in warnings)
    md = _doc_to_md(doc)
    lines = [l for l in md.splitlines() if l.startswith('|')]
    assert 'Name' in lines[0]
    assert '---' in lines[1]
    assert 'Alice' in lines[2]


def test_21(load=_load_mistune):
    "footnote import"
    from miniword.textmodel.utils import iter_paragraphs
    from miniword.textmodel.texeltree import get_text
    from miniword.footnotes.footnotes import Footnote
    md = "Hello[^1] world.\n\n[^1]: Footnote text.\n"
    doc = load(md)
    fns = [e for _i1, _i2, elems in iter_paragraphs(doc.textmodel.get_xtexel(), 0)
           for e in elems if isinstance(e, Footnote)]
    assert len(fns) == 1
    # content ends with an ENDMARK ('\n')
    assert get_text(fns[0].content) == 'Footnote text.\n'


def test_22():
    "footnote export"
    from miniword.core.document import Document
    from miniword.textmodel.textmodel import TextModel
    from miniword.textmodel.texeltree import grouped, T, ENDMARK
    from miniword.footnotes.footnotes import Footnote
    doc = Document()
    _register_styles(doc)
    doc.textmodel = TextModel('Hello world.\n')
    fn = Footnote(grouped([T('Note text.'), ENDMARK]))
    fn_model = doc.textmodel.create_textmodel()
    fn_model.texel = grouped([fn])
    doc.textmodel.insert(5, fn_model)
    md = _doc_to_md(doc)
    assert '[^1]' in md
    assert '[^1]: Note text.' in md


def test_23(load=_load_mistune):
    "footnote roundtrip"
    md = "Text with footnote[^a].\n\n[^a]: The note.\n"
    doc = load(md)
    out = _doc_to_md(doc)
    assert '[^1]' in out
    assert '[^1]: The note.' in out


def test_24(load=_load_mistune):
    "image import: data from URI"
    from miniword.images.images import iter_images

    data = b'\x89PNG\r\n\x1a\nfakedata'
    b64 = base64.b64encode(data).decode('ascii')
    md = "Before.\n\n![photo.png](data:image/png;base64,%s)\n\nAfter.\n" % b64
    doc = load(md)

    images = list(iter_images(doc.textmodel.texel))
    assert [(image.content, image.alt) for image in images] == \
        [(data, 'photo.png')]

    out = _doc_to_md(doc)
    assert '![photo.png](data:image/png;base64,%s)' % b64 in out


def test_25(load=_load_mistune):
    "load test/tesla.md"
    import os
    from miniword.images.images import iter_images

    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    path = os.path.join(here, 'test', 'tesla.md')
    with open(path, encoding='utf-8') as f:
        doc = load(f.read())

    images = list(iter_images(doc.textmodel.texel))
    assert [image.alt for image in images] == ['teslasmall.jpg']
    assert images[0].content
    # the huge base64 data must not end up as plain text in the model
    assert len(doc.textmodel) < 2000


def test_26(load=_load_mistune):
    "load test/footnotes.md: roundtrip"
    import os

    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    path = os.path.join(here, 'test', 'footnotes.md')
    with open(path, encoding='utf-8') as f:
        doc = load(f.read())

    out = _doc_to_md(doc)
    for n in range(1, 8):
        assert '[^%d]' % n in out
        assert '[^%d]:' % n in out


def test_27(load=_load_mistune):
    "strikethrough import and export roundtrip"
    md_in = "Normal ~~struck~~ text.\n"
    doc   = load(md_in)
    md_out = _doc_to_md(doc)
    assert '~~struck~~' in md_out


def test_28(load=_load_mistune):
    "superscript and subscript import and export roundtrip"
    md_in = "H^2^O and CO~2~.\n"
    doc   = load(md_in)
    md_out = _doc_to_md(doc)
    assert '^2^' in md_out
    assert '~2~' in md_out


def test_29(load=_load_mistune):
    "hyperlink import and export roundtrip"
    md_in = "Visit [Python](https://python.org) today.\n"
    doc   = load(md_in)
    md_out = _doc_to_md(doc)
    assert '[Python](https://python.org)' in md_out


def test_30(load=_load_mistune):
    "load test/hyperlinks.md: roundtrip preserves key markup"
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    path = os.path.join(here, 'test', 'hyperlinks.md')
    with open(path, encoding='utf-8') as f:
        doc = load(f.read())
    out = _doc_to_md(doc)
    assert '[Python-Homepage](https://www.python.org)' in out
    assert '~~' in out
    assert '^' in out
    assert '[^1]' in out and '[^1]:' in out


def test_31():
    "_md_blocks (mistune AST): top-level list items have indent 0"
    # A minimal mistune-style AST by hand: exercises the adapter alone.
    nodes = [
        {'type': 'list', 'attrs': {'ordered': False}, 'children': [
            {'children': [
                {'type': 'paragraph', 'children': [{'type': 'text', 'raw': 'Alpha'}]},
                {'type': 'list', 'attrs': {'ordered': False}, 'children': [
                    {'children': [{'type': 'paragraph',
                                   'children': [{'type': 'text', 'raw': 'Nested'}]}]},
                ]},
            ]},
            {'children': [{'type': 'paragraph', 'children': [{'type': 'text', 'raw': 'Beta'}]}]},
        ]},
    ]
    indents = [(ptype, indent, runs[0][0])
               for ptype, indent, runs, *_ in _md_blocks(nodes)]
    assert indents == [('list', 0, 'Alpha'), ('list', 1, 'Nested'), ('list', 0, 'Beta')]


def test_32():
    "md_text_to_fragment: builds an insertable texel without creating a Document"
    from miniword.core.document import Document
    from miniword.textmodel.textmodel import TextModel
    from miniword.textmodel.utils import iter_paragraphs
    from miniword.textmodel.texeltree import NewLine, get_text

    doc = Document()
    texel = md_text_to_fragment("# Title\n\nBody text.\n", doc)

    model = TextModel()
    model.texel = texel
    assert model.get_text() == 'Title\nBody text.\n'

    bases = []
    for i1, i2, elems in iter_paragraphs(model.get_xtexel(), 0):
        nl = elems[-1]
        text = ''.join(get_text(e) for e in elems[:-1])
        if isinstance(nl, NewLine) and text:
            bases.append(nl.parstyle.get('base', 'normal'))
    assert bases == ['h1', 'normal']  # body text: the document's normal

    # the fragment only renders correctly if the styles it references
    # (h1, ...) actually got registered on the target document
    assert doc.basestyles.contains('h1')
    assert not doc.basestyles.contains('body')


def test_33():
    "md_text_to_fragment doesn't clobber a document's own existing style"
    from miniword.core.document import Document

    doc = Document()
    custom_h1 = {'font_size': 99}
    doc.basestyles.set('h1', custom_h1)

    md_text_to_fragment("# Title\n", doc)
    assert doc.basestyles.get('h1') == custom_h1

    # calling it again (e.g. a second paste) stays idempotent
    md_text_to_fragment("# Title again\n", doc)
    assert doc.basestyles.get('h1') == custom_h1


def test_34():
    "md_text_to_fragment adopts an existing role-tagged style under a different name"
    from miniword.core.document import Document
    from miniword.textmodel.textmodel import TextModel
    from miniword.textmodel.utils import iter_paragraphs
    from miniword.textmodel.texeltree import NewLine, get_text

    doc = Document()
    # doc already has a heading style for role 'h1', just not named 'h1'
    doc.basestyles.set('MyHeading', {'role': 'h1', 'font_size': 42})

    texel = md_text_to_fragment("# Title\n\nBody text.\n", doc)
    model = TextModel()
    model.texel = texel

    bases = {}
    for i1, i2, elems in iter_paragraphs(model.get_xtexel(), 0):
        nl = elems[-1]
        if isinstance(nl, NewLine):
            text = ''.join(get_text(e) for e in elems[:-1])
            if text:
                bases[text] = nl.parstyle.get('base')

    assert bases['Title'] == 'MyHeading'         # adopted, not the canonical 'h1'
    assert bases['Body text.'] == 'normal'        # the normal style
    assert not doc.basestyles.contains('h1')      # no disconnected extra style added
    assert doc.basestyles.get('MyHeading') == {'role': 'h1', 'font_size': 42}


if __name__ == '__main__':
    import tempfile, sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    sample = """\
# Heading 1

Normal paragraph with **bold** and *italic* text.

## Heading 2

- First item
- Second item
  - Nested item

1. Ordered first
2. Ordered second

### Heading 3

Code: `print("hello")` inline.
"""

    with tempfile.NamedTemporaryFile(suffix='.md', delete=False, mode='w',
                                     encoding='utf-8') as f:
        f.write(sample)
        path = f.name

    try:
        doc = _load(path)
        print("Import OK, paragraphs:")
        from miniword.textmodel.utils import iter_paragraphs
        from miniword.textmodel.texeltree import get_text, NewLine
        for i1, i2, elems in iter_paragraphs(doc.textmodel.get_xtexel(), 0):
            nl = elems[-1]
            if isinstance(nl, NewLine):
                text = get_text(elems[0]) if len(elems) > 1 else ''
                print('  [%s] %r' % (nl.parstyle.get('base', 'normal'),
                                     text[:40]))

        with tempfile.NamedTemporaryFile(suffix='.md', delete=False, mode='w',
                                         encoding='utf-8') as f2:
            out_path = f2.name
        _save(doc, out_path)
        with open(out_path, encoding='utf-8') as f2:
            print("\nExport:")
            print(f2.read())
        os.unlink(out_path)
    finally:
        os.unlink(path)


def _md_doc(text, **props):
    """A document with text (in props) for export tests."""
    from miniword.core.document import Document
    doc = Document()
    _register_styles(doc)
    doc.textmodel.insert_text(0, text)
    if props:
        doc.textmodel.set_properties(0, len(text), **props)
    return doc


def _mistune_roundtrip(doc):
    """doc saved as Markdown and loaded again."""
    return _load_mistune(_doc_to_md(doc))


def test_35():
    "export escapes Markdown characters: text comes back unchanged"
    text = 'a *b* _c_ [d](e) `f` <g> ~h~ ^i^ \\ &amp; j\n' \
           '# not a heading\n- not a list\n1. not numbered\n> no quote\n'
    doc = _mistune_roundtrip(_md_doc(text))
    assert doc.textmodel.get_text() == text
    pars = _extract_pars(doc)
    assert {(base, ptype) for base, ptype, _, _ in pars} == \
        {('body', 'normal')}
    assert not [style for *_, runs in pars for _, style in runs if style]


def test_36():
    "hard line breaks are imported as BR and exported as backslash"
    from miniword.core.texels import BR
    for md in ('one  \ntwo\n', 'one\\\ntwo\n', 'one<br>two\n'):
        doc = _load_mistune(md)
        assert doc.textmodel.get_text() == 'one\x0btwo\n', md
        assert _doc_to_md(doc) == 'one\\\ntwo\n', md
    doc = _mistune_roundtrip(_load_mistune('one  \ntwo\n'))
    assert doc.textmodel.get_text() == 'one\x0btwo\n'
    from miniword.textmodel.utils import iter_leafes
    assert any(isinstance(t, BR)
               for *_, t in iter_leafes(doc.textmodel.texel, 0))


def test_37():
    "entities are decoded on import"
    doc = _load_mistune('a &amp; b &copy; &#65;\n')
    assert doc.textmodel.get_text() == 'a & b © A\n'


def test_38():
    "an HTML block is kept as it is (RawIcon), also its entities"
    md = '<div>x <b>y</b> &amp; z</div>\n\nb\n'
    assert _doc_to_md(_load_mistune(md)) == md


def test_39():
    "inline code with backticks comes back unchanged"
    for code in ('x ` y', '`a`', 'a``b'):
        doc = _mistune_roundtrip(_md_doc(code, font_family='Courier New'))
        assert doc.textmodel.get_text() == code + '\n', code


def test_40():
    "task list items come back as task list items"
    md = '- [ ] todo\n- [x] done\n'
    assert _doc_to_md(_load_mistune(md)) == md


def test_41():
    "inline code in bold stays bold"
    pars = _parse("a **`code`** b\n")
    styles = {text: style for text, style in pars[0][3]}
    assert styles['code'].get('bold') is True
    assert styles['code'].get('font_family') == 'Courier New'


def test_42():
    "no empty paragraphs between text, code blocks and quotes"
    from miniword.textmodel.utils import iter_paragraphs
    doc = _load_mistune("Text\n\n```\nx\n```\n\n> quote\n")
    pars = [(elems[-1].parstyle.get('base'), i2 - i1)  # style, length
            for i1, i2, elems in iter_paragraphs(doc.textmodel.texel, 0)
            if elems[-1].text == '\n']
    # text, code block (its own paragraph), quote
    assert pars == [('body', 5), ('body', 4), ('quote', 6)]


def test_43():
    "nested lists: indented by the width of the marker above, one list"
    for md in ('1. a\n   - b\n2. c\n',
               '- a\n  1. b\n     - c\n- d\n'):
        doc = _load_mistune(md)
        out = _doc_to_md(doc)
        assert out == md, out
        assert _extract_pars(_load_mistune(out)) == _extract_pars(doc)
    pars = _parse('1. a\n   - b\n2. c\n')
    assert [(ptype, indent) for _, ptype, indent, _ in pars] == \
        [('numbered', 0), ('list', 1), ('numbered', 0)]


def _start_numbers(doc):
    """start_number of each paragraph that has one: [(text, number)]."""
    from miniword.textmodel.utils import iter_paragraphs
    from miniword.textmodel.texeltree import get_text
    return [(''.join(get_text(e) for e in elems[:-1]),
             elems[-1].parstyle['start_number'])
            for *_, elems in iter_paragraphs(doc.textmodel.texel, 0)
            if elems[-1].parstyle.get('start_number') is not None]


def test_44():
    "start numbers: every numbered list starts as in Markdown; roundtrip"
    md = '3. x\n4. y\n'
    doc = _load_mistune(md)
    assert _start_numbers(doc) == [('x', 3)]
    assert _doc_to_md(doc) == md  # numbered on
    md = '1. a\n2. b\n\nText\n\n1. c\n2. d\n'  # two lists
    doc = _load_mistune(md)
    assert _start_numbers(doc) == [('a', 1), ('c', 1)]
    assert _doc_to_md(doc) == md



def _column_alignments(doc):
    """The alignment of each cell of the first table, by row."""
    from miniword.tables.tables import Table
    table = next(t for t in doc.textmodel.texel.childs
                 if isinstance(t, Table))
    seps = table.childs[2::2]  # their parstyle is the cell's paragraph's
    return [[seps[r * table.ncols + c].parstyle.get('alignment')
             for c in range(table.ncols)] for r in range(table.nrows)]


def test_45():
    "column alignment: cells get it as their alignment; roundtrip"
    md = '| a | b | c | d |\n|:--|:-:|--:|---|\n| 1 | 2 | 3 | 4 |\n'
    doc = _load_mistune(md)
    assert _column_alignments(doc) == \
        [['left', 'center', 'right', None]] * 2
    out = _doc_to_md(doc)
    assert '| :-- | :-: | --: | --- |' in out, out
    assert _column_alignments(_load_mistune(out)) == \
        _column_alignments(doc)


def test_46():
    "check_md: a start number only starting a list, column alignments"
    assert _check_md(_load_mistune('3. a\n4. b\n\nx\n\n1. c\n')) == []
    # a bullet list on the same level ends the numbered one (TODO.md)
    assert _check_md(_load_mistune('1. a\n- b\n1. c\n')) == []
    doc = _load_mistune('1. a\n2. b\n')
    model = doc.textmodel
    i = model.get_text().index('b')
    model.set_parstyle(i, updated_style(model.get_parstyle(i),
                                       dict(start_number=7)))
    assert any('restart' in w for w in _check_md(doc))
    md = '| a | b |\n|:-:|---|\n| 1 | 2 |\n'
    assert _check_md(_load_mistune(md)) == []
    doc = _load_mistune(md)
    from miniword.tables.tables import Table
    table = next(t for t in doc.textmodel.texel.childs
                 if isinstance(t, Table))
    from miniword.textmodel.texeltree import Group
    doc.textmodel.texel = Group(
        [table.set_cellattr(1, 0, 1, 0, alignment='right')
         if t is table else t for t in doc.textmodel.texel.childs])
    assert any('column' in w for w in _check_md(doc))


def test_47():
    "alerts (> [!NOTE] ...) become quotes in their own style; roundtrip"
    md = '> [!WARNING]\n> Careful\n>\n> More\n'
    doc = _load_mistune(md)
    assert [(base, runs[0][0]) for base, _, _, runs in _extract_pars(doc)] \
        == [('warning', 'Careful'), ('warning', 'More')]
    assert doc.basestyles.get('warning')['role'] == 'warning'
    assert _doc_to_md(doc) == md
    assert _check_md(doc) == []
    md = '> [!NOTE] not alone on its line\n'  # no alert on GitHub
    assert _extract_pars(_load_mistune(md))[0][0] == 'quote'


def _chars(doc):
    """Each character with its Markdown-relevant style: [(char, style)]."""
    keys = ('bold', 'italic', 'strike', 'href', 'vertical_position',
            'font_family')
    return [(char, tuple((k, style.get(k)) for k in keys if style.get(k)))
            for *_, runs in _extract_pars(doc)
            for text, style in runs for char in text]


def test_48():
    "formatting over several pieces (bold over code and text) is nested"
    for md in ('**`line_spacing` bei Formeln:** rest\n',
               '~~Fehler unter `1. `~~ – erledigt\n',
               '[**a** b](https://x.org) c\n',
               '*a **b c*** d\n',
               'test_35 und \\_x\\_\n'):
        doc = _load_mistune(md)
        out = _doc_to_md(doc)
        assert out == md, out
        assert _chars(_load_mistune(out)) == _chars(doc), md


def test_49():
    "spaces at a formatting's edge go outside its marks"
    from miniword.textmodel.texeltree import T, NL, grouped
    doc = _md_doc('')
    doc.textmodel.texel = grouped([
        T('a ', Style(bold=True)), T('b '), T(' c', Style(italic=True)), NL])
    assert _doc_to_md(doc) == '**a** b  *c*\n'


def test_50():
    "test/markdown_all.md (every construct): saved unchanged, no losses"
    global _folder
    path = os.path.join(os.path.dirname(__file__), '..', '..', 'test',
                        'markdown_all.md')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    doc = _load(path)
    _folder = os.path.dirname(os.path.abspath(path))  # as _save sets it
    try:
        assert _doc_to_md(doc) == text
    finally:
        _folder = ''
    assert _check_md(doc) == []


def test_51():
    "fragment_to_md: a copied part as Markdown, with the document's styles"
    doc = _load_mistune("# Title\n\nSome **bold** text.\n\n- item\n")
    model = doc.textmodel
    i = model.get_text().index('Some')
    assert fragment_to_md(model[i:len(model)], doc) == \
        "Some **bold** text.\n\n- item\n"
    assert fragment_to_md(model[0:6], doc) == "# Title\n"


def test_52():
    "images: embedded in a file, by path or URL when copied or shown"
    from types import SimpleNamespace
    from miniword.images.images import Image as ImageTexel
    from miniword.textmodel.textmodel import TextModel
    from miniword.textmodel.texeltree import grouped, NL
    png = b'\x89PNG\r\n\x1a\nxx'
    doc = _load_mistune("x\n")
    model = TextModel('')
    model.texel = grouped([ImageTexel(png, alt='a', path='http://x/a.png'),
                           ImageTexel(png, alt='b'), NL])
    b64 = base64.b64encode(png).decode('ascii')
    assert _doc_to_md(SimpleNamespace(textmodel=model,
                                      basestyles=doc.basestyles)) == \
        '![a](data:image/png;base64,%s)![b](data:image/png;base64,%s)\n' \
        % (b64, b64)
    assert fragment_to_md(model, doc) == \
        '![a](http://x/a.png)![b](data:image/png;base64,%s)\n' % b64
    assert fragment_to_md(model, doc, 'short') == \
        '![a](http://x/a.png)![b](data:image/png;base64,\u2026)\n'


def test_53():
    "pandoc citations and wiki links are exported unchanged"
    for text in ('a [@doe2020, S. 5] b', '[@doe2020; @roe21]', '@smith21',
                 '[[Notiz]]', 'x [-@doe] y', '[@doe]'):
        assert _doc_to_md(_md_doc(text + '\n')) == text + '\n', text


def test_54():
    "brackets that would make a link are escaped, also in links and images"
    for text in ('[a](b)', '[a][b]', '[a]: b', '[a]'):
        doc = _mistune_roundtrip(_md_doc(text + '\n'))
        assert doc.textmodel.get_text() == text + '\n', text
    md = '[x\\]y](http://a) ![a\\]b](http://b/c.png)\n'
    assert _doc_to_md(_load_mistune(md)) == md


def test_55():
    "a YAML header becomes Raw Markdown; saved unchanged"
    from miniword.io.htmlexport import html_of
    header = '---\ntitle: Test\nauthor: CE\n---'
    md = header + '\n\n# Heading\n\ntext\n'
    doc = _load_mistune(md)
    assert code_texts(doc.textmodel.texel) == [('markdown', header)]
    assert _doc_to_md(doc) == md  # raw: not fenced
    assert 'author: CE' not in html_of(doc.textmodel)
    md = '--- \na: 1\n... \n\nx\n'  # ended by ..., spaces: kept
    assert _doc_to_md(_load_mistune(md)) == md
    # a blank line after ---: a rule, no header
    assert _doc_to_md(_load_mistune('---\n\nx\n')) == '---\n\nx\n'


def test_56():
    "an image in a link (a badge) keeps its link"
    md = '[![Build](http://x/b.svg)](http://x/ci) text\n'
    assert _doc_to_md(_load_mistune(md)) == md


def test_57():
    "only what would change the meaning is escaped; the rest stays as it is"
    for md in ('#tag #a/b\n', '+++\n', '- 0.2: faster\n', '{{< x >}} a > b\n',
               'id ^para1\n', 'a^2 + b^2\n', '~/notes and ~5\n', '-1 or +1\n'):
        assert _doc_to_md(_load_mistune(md)) == md, md
    text = '# h\n#\n- l\n+\n1. n\n2) n\n---\n===\n> q\n<b> <!-- c\n' \
           'a^b^ x~y~ ~~s~~ ~~~\n'
    doc = _mistune_roundtrip(_md_doc(text))
    assert doc.textmodel.get_text() == text
    doc = _md_doc('a^2 b~3\n')  # a single one next to a formatted 2, 3
    doc.textmodel.set_properties(2, 3, vertical_position='superscript')
    doc.textmodel.set_properties(6, 7, vertical_position='subscript')
    assert _doc_to_md(doc) == 'a\\^^2^ b\\~~3~\n'
    assert _mistune_roundtrip(doc).textmodel.get_text() == 'a^2 b~3\n'


def test_58():
    "test/md_corpus (files of other tools): saved again, nothing changes"
    global _folder  # what is lost: python tools/md_roundtrip.py
    import glob
    folder = os.path.join(os.path.dirname(__file__), '..', '..', 'test',
                          'md_corpus')
    paths = sorted(glob.glob(os.path.join(folder, '*.md')))
    assert paths
    for path in paths:
        doc = _load(path)
        _folder = os.path.abspath(folder)  # as _save sets it
        try:
            saved = _doc_to_md(doc)
            assert _doc_to_md(_load_mistune(saved)) == saved, path
        finally:
            _folder = ''


def test_59():
    "check_md: an indented paragraph is reported (Markdown indents only "
    "list levels), list levels and continued items are not"
    doc = _load_mistune('normal\n\n- a\n  - b\n\n    more b\n')
    assert _check_md(doc) == []
    doc.textmodel.set_indent(0, 1)  # 'normal'
    assert "indented paragraph" in _check_md(doc)


def test_60():
    "formulas: $...$ in the text, $$...$$ displayed (in a paragraph or "
    "alone in one); a \\tag the number it is counted to: counted, others a "
    "label; broken LaTeX stays text (a block: Raw Markdown)"
    from miniword.mdelements.raw import Raw
    from miniword.textmodel.utils import iter_leafes
    from miniword.formulas.texels import MathGroup, DisplayFormula, elements
    from miniword.formulas.latex import element_tex
    doc = _load_mistune('Inline $a^2+b_i^2$ and $$x\\tag{1}$$.\n\n'
                        '$$y \\tag{5}$$\n\n$$z\\tag{3}$$\n\n'
                        '$$\nx_1^\n$$\n\nIt costs $5 and $6.\n')
    found = [t for t in elements(doc.textmodel.texel)
             if isinstance(t, (MathGroup, DisplayFormula))]
    assert [element_tex(t) for t in found] == ['a^{2}+b_{i}^{2}', 'x',
                                               'y', 'z']
    assert [getattr(t, 'number', None) for t in found] \
        == [None, '', '5', '']
    raws = [t for _, _, t in iter_leafes(doc.textmodel.texel, 0)
            if isinstance(t, Raw)]
    assert [r.source for r in raws] == ['$$\nx_1^\n$$']
    assert 'It costs $5 and $6.' in doc.textmodel.get_text()


def test_61():
    "test files loaded and saved come back exactly (test_58 only checks "
    "that saving again changes nothing)"
    global _folder
    folder = os.path.join(os.path.dirname(__file__), '..', '..', 'test')
    for name in ('formulas.md', 'markdown_all.md'):
        path = os.path.join(folder, name)
        with open(path, encoding='utf-8') as f:
            source = f.read()
        doc = _load(path)
        _folder = os.path.abspath(folder)  # as _save sets it
        try:
            assert _doc_to_md(doc) == source, path
        finally:
            _folder = ''


def test_62():
    "a footnote keeps its formatting: import and export"
    from miniword.footnotes.footnotes import Footnote
    from miniword.textmodel.textmodel import TextModel
    from miniword.textmodel.utils import iter_leafes
    md = ('Hello[^1] world.\n\n[^1]: Some *italic* and **bold** text.\\\n'
          '    Second line.\n')
    doc = _load_mistune(md)
    fns = [t for *_, t in iter_leafes(doc.textmodel.texel, 0)
           if isinstance(t, Footnote)]
    assert len(fns) == 1, fns
    note = TextModel()
    note.set_xtexel(fns[0].content)
    # (the forced line break is \x0b)
    assert note.get_text() == 'Some italic and bold text.\x0bSecond line.', \
        repr(note.get_text())
    assert note.get_style(6).get('italic') is True
    assert note.get_style(17).get('bold') is True
    assert not note.get_style(0).get('italic')
    assert _doc_to_md(doc).endswith(md), _doc_to_md(doc)


def test_63():
    "pasting: \\(...\\) and \\[...\\] are formulas, unknown LaTeX stays; not "
    "in code, a link's text, after \\\\ or in a Markdown file"
    from miniword.core.document import Document
    from miniword.textmodel.textmodel import TextModel
    for md, expected in (
            ('a \\(x_1\\) und \\( y \\)', 'a $x_{1}$ und $y$\n'),
            ('Text:\n\\[\na\n- b\n= c \\tag{1}\n\\]\nmehr',
             'Text:\n\n$$a-b=c\\tag{1}$$\n\nmehr\n'),
            ('- a:\n  \\[\n  x\n  \\]\n- b', '- a: $$x$$\n- b\n'),
            ('\\[\\begin{matrix}1\\\\2\\end{matrix}\\]',
             '$$\\begin{matrix}1 \\\\ 2\\end{matrix}$$\n'),
            ('\\(\\frac{a}\\) b', '$\\frac{a}$ b\n'),
            ('`\\(a\\)` \\\\(a\\\\)', '`\\(a\\)` \\\\(a\\\\)\n'),
            ('[\\[1\\]](http://a.b) c', '[\\[1\\]](http://a.b) c\n'),
            ('\\[a\n\nb\\] \\(', '[a\n\nb] (\n')):
        document, model = Document(), TextModel()
        model.texel = md_text_to_fragment(md, document)
        result = fragment_to_md(model, document)
        assert result == expected, md
    document = _load_mistune('a \\(b\\) \\[c\\]\n')
    assert document.textmodel.get_text() == 'a (b) [c]\n'


def test_64():
    "$...$ is no formula across an HTML tag (GitHub's documentation: "
    "<code>$\\`</code> ... <code>\\`$</code>); < and > alone in a "
    "formula stay math; the export writes it back"
    from miniword.formulas.texels import MathGroup, elements
    from miniword.formulas.latex import element_tex
    md = ('start with <code>$\\`</code> and end with <code>\\`$</code>, '
          'also $a<b$ and $x>0,y<1$; $a<b>c$\n')
    doc = _load_mistune(md)
    found = [element_tex(t) for t in elements(doc.textmodel.texel)
             if isinstance(t, MathGroup)]
    assert found == ['a<b', 'x>0,y<1'], found
    assert 'start with $` and end with `$, also' \
        in doc.textmodel.get_text().replace('\ufffc', '')
    assert _doc_to_md(doc) == md, _doc_to_md(doc)


def test_65():
    "GitHub's documentation: $`...`$ is a formula, written back as $...$; "
    "a backslash ending the paragraph before $$ is dropped (an escaped "
    "one stays)"
    from miniword.formulas.texels import MathGroup, DisplayFormula, elements
    from miniword.formulas.latex import element_tex
    md = ('a $`\\sqrt{\\$4}`$ b $``x`y``$ $`ab$\n\n'
          '**Bold**\\\n$$x^2$$\n\nd\\\\\n$$y$$\n')
    doc = _load_mistune(md)
    found = [element_tex(t) for t in elements(doc.textmodel.texel)
             if isinstance(t, (MathGroup, DisplayFormula))]
    assert found == ['\\sqrt{\\$4}', 'x`y', '`ab', 'x^{2}', 'y'], found
    text = doc.textmodel.get_text().replace('\ufffc', '')
    assert 'Bold\n' in text and 'd\\\n' in text, text
    assert _doc_to_md(doc).startswith('a $\\sqrt{\\$4}$ b'), _doc_to_md(doc)
