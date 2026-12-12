"""
Formulas (develnotes/math_plan.md): the texels MathGroup (a group, also
an index or limit of the atom before it), Fraction, Root, Fence, Accent,
Enclose, Delimiter, Matrix and DisplayFormula, their LaTeX and layout -
characters as math atoms, set by TeX's rules with the font's MATH
constants. Metrics and glyphs come from HarfBuzz only.
"""

import re
import unicodedata
from copy import copy as shallow_copy
import uharfbuzz as hb
from ..core.respath import package_dir
from ..core.styles import VPOS_SCALE, VPOS_RAISE, VPOS_LOWER
from ..textmodel.texeltree import Container, Single, Text, NL, \
    NULL_TEXEL, length, get_text
from ..textmodel.styles import updated_style
from ..layout.boxes import Box, SingleBox, HBox, TextBox
from ..layout.rect import Rect
from ..mdelements.raw import Raw, RawIcon, RawIconBox

C = hb.OTMathConstant
FONT_PATH = package_dir() / 'fonts' / 'STIXTwoMath-Regular.otf'
_font = None


def math_font():
    """The math font (HarfBuzz; its units: upem)."""
    global _font
    if _font is None:
        _font = hb.Font(hb.Face(hb.Blob.from_file_path(str(FONT_PATH))))
    return _font


def changed(texel, key, value):
    """A copy of texel with the attribute key changed."""
    clone = shallow_copy(texel)
    setattr(clone, key, value)
    return clone


# the positions of an index (develnotes/optionen_math.md): beside the
# base (sup, sub), centred over and under it (over, under) or before it
# (presup, presub)
POSITIONS = ('sup', 'sub', 'over', 'under', 'presup', 'presub')
UP = ('sup', 'over', 'presup')  # (raised)


class MathGroup(Container):
    """A formula - a group (develnotes/math_group_concept.md): its
    content in math, each character an atom. Its pos: None, or one of
    POSITIONS - an index of the atom before it; its kind, variant
    (develnotes/math_box_concept.md) and mathstyle (MATHSTYLES), None:
    those around it; limits: its indices over and under it in display
    style (True: \\operatorname*), beside it (False: \\nolimits), None:
    as limits_of says."""

    def __init__(self, content=None, pos=None, kind=None, variant=None,
                 mathstyle=None, limits=None):
        self.childs = [NL, content or NULL_TEXEL, NL]
        self.pos = None  # (other values, e.g. from a file: none)
        if pos in POSITIONS:
            self.pos = pos
        self.kind, self.variant = kind, variant
        self.mathstyle, self.limits = mathstyle, limits
        self.compute_weights()

    @classmethod
    def from_text(cls, text):
        return cls(Text(text) if text else NULL_TEXEL)

    @property
    def tex(self):
        """The formula in LaTeX."""
        return group_tex(self)


class Fraction(Container):
    """A fraction: numerator over denominator; bar: with the rule
    (else TeX's \\atop, a binomial coefficient in brackets)."""

    def __init__(self, numerator=None, denominator=None, bar=True):
        self.childs = [NL, numerator or NULL_TEXEL, NL,
                       denominator or NULL_TEXEL, NL]
        self.bar = bar
        self.compute_weights()

    def set_bar(self, bar):  # (for editor.set_texel_attributes)
        return changed(self, 'bar', bar)


class Root(Container):
    """A root: the radicand under the radical sign, optionally with a
    degree before it: [NL, degree, NL, radicand, NL]."""

    def __init__(self, radicand=None, degree=None):
        if degree is None:
            self.childs = [NL, radicand or NULL_TEXEL, NL]
        else:
            self.childs = [NL, degree, NL, radicand or NULL_TEXEL, NL]
        self.compute_weights()

    @property
    def radicand(self):
        return self.childs[-2]

    @property
    def degree(self):
        """The degree, None: none."""
        if len(self.childs) == 5:
            return self.childs[1]
        return None


class Fence(Container):
    """Brackets around the content (develnotes/math_fence_concept.md):
    [NL, content, NL]; the brackets are attributes - left, right (a
    character, '' none) and their size (auto: as tall as the content,
    normal, big, Big, bigg, Bigg: TeX's fixed sizes)."""

    def __init__(self, content=None, left='(', right=')', size='auto'):
        self.childs = [NL, content or NULL_TEXEL, NL]
        self.left, self.right, self.size = left, right, size
        self.compute_weights()

    # (for editor.set_texel_attributes)
    def set_left(self, left):
        return changed(self, 'left', left)

    def set_right(self, right):
        return changed(self, 'right', right)

    def set_size(self, size):
        return changed(self, 'size', size)


class Enclose(Container):
    """The content framed, struck through or hidden (MathML's menclose):
    its notation is the LaTeX command - boxed, cancel (/), bcancel (\\),
    xcancel (both), phantom (its place empty), hphantom (only its
    width), vphantom (only its height)."""

    def __init__(self, content=None, notation='boxed'):
        self.childs = [NL, content or NULL_TEXEL, NL]
        self.notation = notation
        self.compute_weights()

    def set_notation(self, notation):  # (for editor.set_texel_attributes)
        return changed(self, 'notation', notation)


ENCLOSURES = ('boxed', 'cancel', 'bcancel', 'xcancel', 'phantom',
              'hphantom', 'vphantom')


class Delimiter(Single):
    """A bracket of a fixed size (big ...) alone, no content: TeX's \\big/
    (side ''), \\bigl( (l), \\bigr) (r), \\bigm| (m); the side gives
    its spacing."""
    text = '\ufffc'

    def __init__(self, char='|', size='big', side='', style=None):
        Single.__init__(self, style)
        self.char, self.size, self.side = char, size, side

    # (for editor.set_texel_attributes)
    def set_char(self, char):
        return changed(self, 'char', char)

    def set_size(self, size):
        return changed(self, 'size', size)

    def set_side(self, side):
        return changed(self, 'side', side)


# the side of a Delimiter: its atom class
SIDE_CLASSES = {'': 'ord', 'l': 'open', 'r': 'close', 'm': 'rel'}


class Accent(Container):
    """An accent: its character over or under the content (side),
    [NL, content, NL]; a character of STRETCHY as wide as the content."""

    def __init__(self, content=None, char='\u0302', side='over'):
        self.childs = [NL, content or NULL_TEXEL, NL]
        self.char, self.side = char, side
        self.compute_weights()


# the LaTeX accents over the content: their character
OVER = {'hat': '\u0302', 'check': '\u030c', 'tilde': '\u0303',
        'acute': '\u0301', 'grave': '\u0300', 'dot': '\u0307',
        'ddot': '\u0308', 'breve': '\u0306', 'bar': '\u0304',
        'vec': '\u20d7', 'mathring': '\u030a', 'widehat': '\u02c6',
        'widetilde': '\u02dc', 'widecheck': '\u02c7', 'overline': '\u0305',
        'overrightarrow': '\u2192', 'overleftarrow': '\u2190',
        'overleftrightarrow': '\u2194', 'overbrace': '\u23de'}
# all: their character and side
ACCENTS = {name: (char, 'over') for name, char in OVER.items()}
ACCENTS.update(underline=('\u0332', 'under'),
               underrightarrow=('\u2192', 'under'),
               underleftarrow=('\u2190', 'under'),
               underleftrightarrow=('\u2194', 'under'),
               underbrace=('\u23df', 'under'))
ACCENT_TEX = {accent: name for name, accent in ACCENTS.items()}
# wide accents (\widehat ...): drawn with the combining character
WIDE = {'\u02c6': '\u0302', '\u02dc': '\u0303', '\u02c7': '\u030c'}
BRACES = set('\u23de\u23df')  # (their sup and sub over and under)
STRETCHY = set(WIDE) | set('\u0305\u0332\u2192\u2190\u2194') | BRACES


class Matrix(Container):
    """Cells in rows and columns (\\begin{matrix}, aligned ...): [NL,
    cell, NL, cell ... NL], row by row, ncols cells a row; align: l, c or
    r per column (see column_align); kind: matrix (a gap between the
    columns) or aligned (pairs of columns, display style); vlines,
    hlines: the lines at the boundaries of the columns, rows (see rules).
    Brackets are a Fence around it."""

    def __init__(self, cells=(None,), ncols=1, align='', kind='matrix',
                 vlines='', hlines=''):
        self.childs = [NL]
        for cell in cells:
            self.childs += [cell or NULL_TEXEL, NL]
        self.ncols, self.align, self.kind = ncols, align, kind
        self.vlines, self.hlines = vlines, hlines
        self.compute_weights()

    def set_kind(self, kind):  # (for editor.set_texel_attributes)
        return changed(self, 'kind', kind)


def column_align(matrix, k):
    """The alignment of column k: as set, else c (aligned: r and l by
    turns)."""
    if k < len(matrix.align):
        return matrix.align[k]
    if matrix.kind == 'aligned':
        return 'rl'[k % 2]
    return 'c'


def rules(spec, n):
    """The lines of spec (a Matrix's vlines, hlines) at the n + 1
    boundaries (the first: left, top): ' ' none, '|' or '-' solid, ':'
    dashed."""
    return list(spec.ljust(n + 1)[:n + 1])


# the LaTeX environments of a Matrix: kind, align ('': all c), the
# brackets around it (a Fence; None: none)
ENVIRONMENTS = {'matrix': ('matrix', '', None),
                'pmatrix': ('matrix', '', ('(', ')')),
                'bmatrix': ('matrix', '', ('[', ']')),
                'Bmatrix': ('matrix', '', ('{', '}')),
                'vmatrix': ('matrix', '', ('|', '|')),
                'Vmatrix': ('matrix', '', ('\u2016', '\u2016')),
                'cases': ('matrix', 'll', ('{', '')),
                'rcases': ('matrix', 'll', ('', '}')),
                'aligned': ('aligned', '', None),
                'gathered': ('aligned', 'c', None)}


class DisplayFormula(Container):
    """A displayed formula (develnotes/optionen_math.md): in a row of its
    own, centred, set in display style. Its number: None (none), ''
    (counted, as footnotes are) or a label shown instead."""

    def __init__(self, content=None, number=None):
        self.childs = [NL, content or NULL_TEXEL, NL]
        self.number = number
        self.compute_weights()

    def set_number(self, number):  # (for editor.set_texel_attributes)
        return changed(self, 'number', number)


# the math elements; each can also stand alone in the text
MATH = (MathGroup, Fraction, Root, Fence, Accent, Enclose, Delimiter,
        Matrix, DisplayFormula)


def elements(texel):
    """The texts and containers in texel, in order."""
    if texel.is_group:
        for child in texel.childs:
            yield from elements(child)
    else:
        yield texel


# a group's attributes passed inwards (in the layout's style), their
# defaults
GROUP_DEFAULTS = {'kind': 'variable', 'variant': 'auto', 'mathstyle': 'auto'}


def group_style(style, group):
    """style with the group's kind and variant (if set)."""
    return updated_style(style, {key: getattr(group, key)
                                 for key in GROUP_DEFAULTS
                                 if getattr(group, key)})


def colored_runs(texel):
    """As runs, the texts as (text, color): consecutive characters of
    the same color (None: none set) joined."""
    text, color = '', None
    for elem in elements(texel):
        if elem.is_text and text and elem.style.get('color') == color:
            text += elem.text
            continue
        if text:
            yield text, color
        text = ''
        if elem.is_text:
            text, color = elem.text, elem.style.get('color')
        else:
            yield elem
    if text:
        yield text, color


def runs(texel):
    """The content of a formula: its containers and texts (consecutive
    characters joined)."""
    text = ''
    for elem in elements(texel):
        if elem.is_text:
            text += elem.text
            continue
        if text:
            yield text
        text = ''
        yield elem
    if text:
        yield text


# names LaTeX has a command for
NAMES = set('sin cos tan cot sec csc arcsin arccos arctan sinh cosh tanh '
            'coth exp log ln lg lim liminf limsup max min sup inf det dim '
            'ker deg gcd hom arg Pr'.split())
# those with limits in display style (LaTeX)
LIMIT_NAMES = set('lim liminf limsup max min sup inf det gcd Pr'.split())


# the LaTeX commands of the variants
VARIANT_TEX = {'normal': 'mathrm', 'italic': 'mathit', 'bold': 'mathbf',
               'bold-italic': 'boldsymbol', 'double-struck': 'mathbb',
               'script': 'mathcal', 'fraktur': 'mathfrak',
               'sans-serif': 'mathsf', 'monospace': 'mathtt'}


# large operators: their LaTeX commands
OPS = {'\u222b': 'int', '\u222c': 'iint', '\u222d': 'iiint',
       '\u222e': 'oint', '\u2211': 'sum', '\u220f': 'prod',
       '\u2210': 'coprod', '\u22c3': 'bigcup', '\u22c2': 'bigcap',
       '\u22c1': 'bigvee', '\u22c0': 'bigwedge', '\u2a01': 'bigoplus',
       '\u2a02': 'bigotimes'}
INTEGRALS = set('\u222b\u222c\u222d\u222e')  # (their indices beside)
# characters the export writes as commands (as OPS): dots, spaces,
# LaTeX's special characters
CHAR_TEX = {'\u2026': 'ldots', '\u22ef': 'cdots', '\u22ee': 'vdots',
            '\u22f1': 'ddots', '\u2009': ',', '\u205f': ':', '\u2004': ';',
            '\u2003': 'quad', '\u2003\u2003': 'qquad',
            '\\': 'backslash', **{char: char for char in '{}%#&$_'}}
# spaces: their width in em (TeX: \, 3mu, \: 4mu, \; 5mu, \quad 1em);
# no atoms: the space between their neighbours stays
SPACES = {'\u2009': 3 / 18, '\u205f': 4 / 18, '\u2004': 5 / 18,
          '\u2003': 1}
# arrows stretched under and over their labels: LaTeX's \xrightarrow ...
XARROWS = {'\u2192': 'xrightarrow', '\u2190': 'xleftarrow',
           '\u2194': 'xleftrightarrow', '\u21d2': 'xRightarrow',
           '\u21d0': 'xLeftarrow', '\u21d4': 'xLeftrightarrow',
           '\u21a6': 'xmapsto', '\u21aa': 'xhookrightarrow',
           '\u21a9': 'xhookleftarrow', '\u21c0': 'xrightharpoonup',
           '\u21bd': 'xleftharpoondown'}
SCRIPT_TEX = {'sup': '^', 'sub': '_', 'over': '^', 'under': '_',
              'presup': '^', 'presub': '_'}
# brackets: their LaTeX (others as characters, char_tex), none: '.'
DELIMITER_TEX = {'': '.', '\u27e8': '\\langle',
                 '\u27e9': '\\rangle', '\u2016': '\\|',
                 '\u230a': '\\lfloor', '\u230b': '\\rfloor',
                 '\u2308': '\\lceil', '\u2309': '\\rceil'}


def group_tex(group):
    """A group's content in LaTeX with its kind (\\sin,
    \\operatorname{...}, \\text{...}), variant (\\mathbf{...}) and
    mathstyle (\\displaystyle ...)."""
    text = tex(group.childs[1])
    if group.kind == 'text':
        text = '\\text{%s}' % text
    if group.kind == 'name' and text in NAMES:
        text = '\\' + text
    elif group.kind == 'name' and group.limits:
        text = '\\operatorname*{%s}' % text
    elif group.kind == 'name':
        text = '\\operatorname{%s}' % text
    if group.limits is False:
        text += '\\nolimits'
    if group.variant in VARIANT_TEX:
        text = '\\%s{%s}' % (VARIANT_TEX[group.variant], text)
    if group.mathstyle in MATHSTYLES:
        text = tex_join('\\%sstyle' % group.mathstyle, text)
    return text


def has_command(group):
    """Is a group a command in LaTeX (else: in braces)?"""
    if group.mathstyle in MATHSTYLES:
        return False  # (\displaystyle: up to the closing brace)
    if group.limits is False:
        return True  # (\sum\nolimits: no braces, else no operator)
    return group.kind in ('name', 'text') or group.variant in VARIANT_TEX


def char_tex(chars):
    """chars in LaTeX: a large operator, dots or a space as its
    command."""
    if chars in OPS:
        return '\\' + OPS[chars]
    if chars in CHAR_TEX:
        return '\\' + CHAR_TEX[chars]
    return chars


def tex(texel):
    """texel (a formula's content) in LaTeX: x_{i}^{2}, x^{a^{b}},
    \\sin x; limits: \\sum\\limits_{k} after an operator, else
    \\overset{a}{x}; prescripts: {}_{a}^{b}x."""
    result = ''
    start = 0  # where the base begins in result
    op = False  # is the base a large operator?
    scripts = ''  # ^ and _ of the base so far
    pre, pre_end = '', 0  # its prescripts' ^ and _, their end
    arrow, labels = None, {}  # an arrow base (XARROWS), its over, under
    for item in colored_runs(texel):
        color = None
        if isinstance(item, tuple):
            item, color = item
        if is_script(item):
            script = SCRIPT_TEX[item.pos]
            if item.pos in ('presup', 'presub'):
                text = '%s{%s}' % (script, group_tex(item))
                if not pre or script in pre:  # a new {}, left of the others
                    text, pre, pre_end = '{}' + text, '', start
                result = result[:pre_end] + text + result[pre_end:]
                pre, pre_end = pre + script, pre_end + len(text)
                continue
            limit = item.pos in ('over', 'under')
            if limit and arrow and item.pos not in labels:
                labels[item.pos] = group_tex(item)  # \xrightarrow[u]{o}
                text = '\\' + XARROWS[arrow]
                if 'under' in labels:
                    text += '[%s]' % labels['under']
                over = labels.get('over', '')
                result = result[:start] + text + '{%s}' % over
                continue
            if limit and not op:
                text = '\\%sset{%s}{' % (item.pos, group_tex(item))
                result = result[:start] + text + result[start:] + '}'
                pre_end += len(text)
                continue
            if limit and not scripts:  # (once, before the scripts)
                result += '\\limits'
            if script in scripts:  # a second one: on an empty base
                start, op, scripts = len(result), False, ''
                pre, pre_end = '', start
                result += '{}'
            result += '%s{%s}' % (script, group_tex(item))
            scripts += script
            continue
        if isinstance(item, MathGroup):
            text = style_fraction_tex(item)  # (\dfrac ...)
            if text is None and has_command(item):
                text = group_tex(item)
            elif text is None:
                text = '{%s}' % group_tex(item)
        elif isinstance(item, Fraction):
            text = fraction_tex(item)
        elif isinstance(item, Root) and item.degree is not None:
            text = '\\sqrt[%s]{%s}' % (tex(item.degree), tex(item.radicand))
        elif isinstance(item, Root):
            text = '\\sqrt{%s}' % tex(item.radicand)
        elif isinstance(item, Fence):
            text = fence_tex(item)
        elif isinstance(item, Accent):
            text = accent_tex(item)
        elif isinstance(item, Matrix):
            text = matrix_tex(item)
        elif isinstance(item, Enclose):
            text = '\\%s{%s}' % (item.notation, tex(item.childs[1]))
        elif isinstance(item, Delimiter):
            text = '\\%s%s%s' % (item.size, item.side,
                                 delimiter_tex(item.char))
        elif isinstance(item, (RawIcon, Raw)):  # (LaTeX we don't know)
            text = item.source
        elif isinstance(item, str):
            text = ''
            for chars in re.findall('\u2003\u2003|.', item, re.S):
                text = tex_join(text, char_tex(chars))
            if color:  # (all of it the base)
                text = '\\textcolor{%s}{%s}' % (color, text)
        else:  # foreign
            continue
        base = text
        op = isinstance(item, str) and item[-1] in OPS
        arrow, labels = None, {}
        if isinstance(item, str) and not color:  # (its last character)
            base = char_tex(item[-1])
            if item[-1] in XARROWS:
                arrow = item[-1]
        result, scripts = tex_join(result, text), ''
        start = len(result) - len(base)
        pre, pre_end = '', start
    return result


def tex_join(a, b):
    """a and b, a space between a command and a letter (\\sin x)."""
    if re.search(r'\\[a-zA-Z]+$', a) and b[:1].isalpha():
        return a + ' ' + b
    return a + b


def fraction_tex(fraction):
    """\\frac{a}{b}; without the rule {a\\atop b}."""
    numerator, denominator = tex(fraction.childs[1]), tex(fraction.childs[3])
    if fraction.bar:
        return '\\frac{%s}{%s}' % (numerator, denominator)
    return '{%s}' % tex_join(numerator + '\\atop', denominator)


def binomial(fence):
    """The fraction without the rule alone in fence, ( ) of auto size
    (\\binom), else None."""
    found = list(runs(fence.childs[1]))
    if (fence.left, fence.right, fence.size) == ('(', ')', 'auto') \
            and len(found) == 1 and isinstance(found[0], Fraction) \
            and not found[0].bar:
        return found[0]
    return None


# a group's mathstyle around a fraction: the prefix of \dfrac, \tbinom ...
STYLE_PREFIXES = {'display': 'd', 'text': 't'}


def style_fraction_tex(group):
    """\\dfrac{a}{b}, \\tbinom{a}{b} ... of a group of mathstyle display
    or text around just a fraction (or a binomial coefficient), else
    None."""
    found = list(runs(group.childs[1]))
    if group.mathstyle not in STYLE_PREFIXES or len(found) != 1 \
            or group.pos or group.kind or group.variant:
        return None
    name, fraction = 'frac', found[0]
    if isinstance(fraction, Fence):
        name, fraction = 'binom', binomial(fraction)
    if not isinstance(fraction, Fraction) \
            or name == 'frac' and not fraction.bar:
        return None
    return '\\%s%s{%s}{%s}' % (STYLE_PREFIXES[group.mathstyle], name,
                               tex(fraction.childs[1]),
                               tex(fraction.childs[3]))


def fence_tex(fence):
    """\\left( ... \\right), ( ... ) or \\bigl( ... \\bigr); a
    fraction without the rule alone in ( ): \\binom{a}{b}."""
    left, right = fence.left, fence.right
    found = list(runs(fence.childs[1]))
    if fence.size == 'auto' and len(found) == 1 \
            and isinstance(found[0], Matrix):
        text = matrix_tex(found[0], (left, right))
        if text:
            return text
    fraction = binomial(fence)
    if fraction:
        return '\\binom{%s}{%s}' % (tex(fraction.childs[1]),
                                    tex(fraction.childs[3]))
    content = tex(fence.childs[1])
    if fence.size == 'normal':
        return char_tex(left) + content + char_tex(right)
    left, right = delimiter_tex(left), delimiter_tex(right)
    before, after = '\\left', '\\right'
    if fence.size != 'auto':
        before, after = '\\%sl' % fence.size, '\\%sr' % fence.size
    return tex_join(tex_join(before + left, content), after + right)


def matrix_tex(matrix, brackets=None):
    """\\begin{name}a & b \\\\ c & d\\end{name}: the environment of
    its kind, align and brackets ((left, right) around it: pmatrix,
    cases ...; None if none fits), else array."""
    n = matrix.ncols
    columns = ''.join(column_align(matrix, k) for k in range(n))
    align = matrix.align
    if matrix.kind == 'matrix':  # (all c: '', as in ENVIRONMENTS)
        align = columns
        if set(align) == {'c'}:
            align = ''
    names = [name for name, entry in ENVIRONMENTS.items()
             if entry == (matrix.kind, align, brackets)
             and not matrix.vlines]  # (lines between columns: array)
    if not names and brackets is not None:
        return None
    vlines = rules(matrix.vlines, n)
    name, spec = 'array', '{%s}' % ''.join(
        [vlines[k].strip() + c for k, c in enumerate(columns)]
        + [vlines[n].strip()])
    if names:
        name, spec = names[0], ''
    cells = [tex(cell) for cell in matrix.childs[1::2]]
    rows = [' & '.join(cells[k:k + n]) for k in range(0, len(cells), n)]
    hlines = rules(matrix.hlines, len(rows))
    rows = [HLINES.get(line, '') + row for line, row in zip(hlines, rows)]
    if hlines[-1] in HLINES:  # (under the last row: after a \\)
        rows.append(HLINES[hlines[-1]].strip())
    return '\\begin{%s}%s%s\\end{%s}' % (name, spec, ' \\\\ '.join(rows),
                                          name)


# a Matrix's lines between rows: their LaTeX
HLINES = {'-': '\\hline ', ':': '\\hdashline '}


def delimiter_tex(char):
    """A bracket after \\left, \\bigl ... in LaTeX."""
    return DELIMITER_TEX.get(char, char_tex(char))


def accent_tex(accent):
    """\\hat{x} ...; a character LaTeX has no accent for: \\overset."""
    content = tex(accent.childs[1])
    name = ACCENT_TEX.get((accent.char, accent.side))
    if name is None:
        return '\\%sset{%s}{%s}' % (accent.side, accent.char, content)
    return '\\%s{%s}' % (name, content)


def element_tex(elem):
    """A math element (alone in the text) in LaTeX, without the $."""
    if isinstance(elem, MathGroup) and elem.pos is None:
        return elem.tex
    if isinstance(elem, DisplayFormula):
        return tex(elem.childs[1])
    return tex(elem)


def is_space(item):
    """Is an atom (see atoms) a space of SPACES?"""
    return isinstance(item, tuple) and item[0]['kind'] == 'variable' \
        and item[1] in SPACES


def is_script(elem):
    """Is elem an index (with a pos)? Its base is the atom before it;
    deeper: an index in an index's content."""
    return isinstance(elem, MathGroup) and elem.pos is not None


# Atom classes (TeX); a character not listed is an ord
BIN = set('+-\u2212\u00d7\u00b7\u00b1\u2213\u00f7\u2218\u222a\u2229'
          '\u22c5\u2216\u2227\u2228\u2295\u2297')
REL = set('=<>\u2264\u2265\u2260\u2248\u2261\u2192\u2190\u2208\u2209'
          '\u220b\u2282\u2283\u2286\u2287\u221d\u223c\u2245\u21d2'
          '\u21d4\u2194\u226a\u226b\u2243\u22a5\u2225\u2223\u21d0'
          '\u21a6\u27f9\u27fa')
OPEN, CLOSE, PUNCT = set('([{'), set(')]}'), set(',;')


def char_class(char):
    if char in OPS:
        return 'op'
    for name, chars in (('bin', BIN), ('rel', REL), ('open', OPEN),
                        ('close', CLOSE), ('punct', PUNCT)):
        if char in chars:
            return name
    parts = unicodedata.normalize('NFD', char)
    if len(parts) == 2 and parts[1] == '\u0338':  # (struck through: ≢)
        return char_class(parts[0])
    return 'ord'


def classes(text):
    """The atom classes of text's characters."""
    return fixed([char_class(char) for char in text])


def fixed(result):
    """The atom classes result, a bin at the start or the end, or after
    a bin, op, rel, open or punct, or before a rel, close or punct an ord
    (TeX: -x, =-x)."""
    for k, cls in enumerate(result):
        before = result[k - 1] if k else None
        after = result[k + 1] if k + 1 < len(result) else None
        if cls == 'bin' and (before in (None, 'bin', 'op', 'rel', 'open',
                                        'punct')
                             or after in (None, 'rel', 'close', 'punct')):
            result[k] = 'ord'
    return result


def gap(left, right):
    """The space between atoms of the classes left and right, in mu
    (TeX: thin 3, med 4, thick 5). Brackets (fence) to the left like an
    opening one, to the right like a closing one (as Word, MathML; TeX:
    inner)."""
    if left == 'fence':
        left = 'close'
    if right == 'fence':
        right = 'open'
    if 'bin' in (left, right):
        return 4
    if 'rel' in (left, right):
        return 0 if left == right else 5
    if left == 'punct':
        return 3
    if 'inner' in (left, right) and left != 'open' and right != 'close':
        return 3
    if left == 'op' and right in ('ord', 'op'):
        return 3
    if right == 'op' and left in ('ord', 'close'):
        return 3
    return 0


# Unicode math alphanumerics: the variant's A, a, 0 (None: none) ...
LATIN = {'bold': (0x1D400, 0x1D41A, 0x1D7CE),
         'italic': (0x1D434, 0x1D44E, None),
         'bold-italic': (0x1D468, 0x1D482, None),
         'script': (0x1D49C, 0x1D4B6, None),
         'fraktur': (0x1D504, 0x1D51E, None),
         'double-struck': (0x1D538, 0x1D552, 0x1D7D8),
         'sans-serif': (0x1D5A0, 0x1D5BA, 0x1D7E2),
         'monospace': (0x1D670, 0x1D68A, 0x1D7F6)}
# ... Greek: Α, α ...
GREEK = {'bold': (0x1D6A8, 0x1D6C2), 'italic': (0x1D6E2, 0x1D6FC),
         'bold-italic': (0x1D71C, 0x1D736)}
# ... and the holes, in Letterlike Symbols
HOLES = {('italic', 'h'): 0x210E}
for variant, chars, codes in (
        ('script', 'BEFHILMRego', (0x212C, 0x2130, 0x2131, 0x210B, 0x2110,
                                   0x2112, 0x2133, 0x211B, 0x212F, 0x210A,
                                   0x2134)),
        ('fraktur', 'CHIRZ', (0x212D, 0x210C, 0x2111, 0x211C, 0x2128)),
        ('double-struck', 'CHNPQRZ', (0x2102, 0x210D, 0x2115, 0x2119,
                                      0x211A, 0x211D, 0x2124))):
    HOLES.update(((variant, char), code) for char, code in zip(chars, codes))
# epsilon, theta, kappa, phi, rho, pi as symbols (their order in the
# math alphanumerics)
GREEK_SYMBOLS = '\u03f5\u03d1\u03f0\u03d5\u03f1\u03d6'


def math_char(char, variant='auto'):
    """The character as set in variant; auto: Latin
    letters and small Greek ones italic, others upright (TeX). A hyphen
    is the minus sign."""
    c = ord(char)
    if char == '-':
        return 0x2212
    small_greek = 0x3B1 <= c <= 0x3C9 or char in GREEK_SYMBOLS
    if variant == 'auto' and (char.isascii() and char.isalpha()
                              or small_greek):
        variant = 'italic'
    if (variant, char) in HOLES:
        return HOLES[variant, char]
    capital, small, digit = LATIN.get(variant, (None, None, None))
    if capital and 'A' <= char <= 'Z':
        return capital + c - ord('A')
    if small and 'a' <= char <= 'z':
        return small + c - ord('a')
    if digit and '0' <= char <= '9':
        return digit + c - ord('0')
    capital, small = GREEK.get(variant, (None, None))
    if capital and 0x391 <= c <= 0x3A9:
        return capital + c - 0x391
    if small and char in GREEK_SYMBOLS:  # (after omega and partial)
        return small + 26 + GREEK_SYMBOLS.index(char)
    if small and small_greek:
        return small + c - 0x3B1
    return c


class MathBox(SingleBox):
    """A box of one index in a formula; the cursor as high as the math
    font's line."""
    size = 12

    def get_cursorrect(self, i, x0, y0, style):
        font = math_font()
        extents = font.get_font_extents('ltr')
        s = self.size / font.face.upem
        x = x0 + (self.width if i else 0)
        base = y0 + self.height
        return Rect(x, base - extents.ascender * s, x + 1,
                    base - extents.descender * s)


class AtomBox(MathBox):
    """A character of a formula: its glyph in the math font."""

    lift = 0  # the glyph raised above the baseline

    def __init__(self, char, cls, size, device=None, variant='auto',
                 large=False, color='black'):
        if device is not None:
            self.device = device
        font = math_font()
        self.char, self.cls, self.size, self.color = char, cls, size, color
        self.gid = font.get_nominal_glyph(math_char(char, variant)) or 0
        if char in OPS and large:  # the first variant tall enough (TeX)
            least = font.get_math_constant(C.DISPLAY_OPERATOR_MIN_HEIGHT)
            for found in font.get_math_glyph_variants(self.gid, 'TTB'):
                self.gid = found.glyph
                if found.advance >= least:
                    break
        s = size / font.face.upem
        e = font.get_glyph_extents(self.gid)
        self.width = font.get_glyph_h_advance(self.gid) * s
        self.height = max(e.y_bearing, 0) * s
        self.depth = max(-(e.y_bearing + e.height), 0) * s
        if char in OPS:  # centered on the math axis (TeX)
            axis = font.get_math_constant(C.AXIS_HEIGHT) * s
            self.lift = axis - (self.height - self.depth) / 2
            self.height += self.lift
            self.depth -= self.lift

    def italic_correction(self):
        font = math_font()
        return font.get_math_glyph_italics_correction(self.gid) \
            * self.size / font.face.upem

    def draw(self, x, y, gc):
        self.device.draw_glyph(math_font(), self.gid, x,
                               y + self.height - self.lift, self.size, gc,
                               self.color)


class SepBox(MathBox):
    """A separator of a formula or its elements: no width, one
    index."""

    def __init__(self, size, device=None):
        if device is not None:
            self.device = device
        self.size = size


class SpaceBox(SepBox):
    """A space of a formula (SPACES): its width, one index."""

    def __init__(self, width, size, device=None):
        SepBox.__init__(self, size, device)
        self.width = width


class RawBox(MathBox):
    """LaTeX MiniWord doesn't know (a RawIcon): its source on one line,
    in the color of Raw; one index, as the texel."""

    def __init__(self, raw, style, device=None):
        if device is not None:
            self.device = device
        self.size = style['font_size']
        style = updated_style(style, {'color': RawIconBox.color})
        self.text = TextBox(' '.join(raw.source.split()), style, device)
        self.width = self.text.width
        self.height, self.depth = self.text.height, self.text.depth

    def draw(self, x, y, gc):
        self.text.draw(x, y, gc)


class PlaceholderBox(Box):
    """An empty place: a frame, no index."""

    def __init__(self, size, device=None):
        if device is not None:
            self.device = device
        self.width, self.height = 0.6 * size, 0.7 * size

    def __len__(self):
        return 0

    def draw(self, x, y, gc):
        self.device.draw_rect(x, y, self.width, self.height, gc)


class MathList(Box):
    """A formula's content: its boxes in text order, each at its x and
    raised by its shift (a superscript) or lowered (a subscript); breaks:
    where a line may break (the index of an item; see formula_parts)."""
    breaks = ()

    def __init__(self, items, device=None):
        if device is not None:
            self.device = device
        self.items = items  # (box, x, shift)
        self.width = max([x + box.width for box, x, _ in items] + [0])
        self.height = max([box.height + shift for box, _, shift in items]
                          + [0])
        self.depth = max([box.depth - shift for box, _, shift in items]
                         + [0])

    def __len__(self):
        return sum(len(box) for box, _, _ in self.items)

    def iter_boxes(self, i, x, y):
        j = i
        for box, dx, shift in self.items:
            top = y + self.height - shift - box.height
            yield j, j + len(box), x + dx, top, box
            j += len(box)

    def get_index(self, x, y):
        """The index in the box nearest to (x, y)."""
        found = [(Rect(x1, y1, x1 + box.width,
                       y1 + box.height + box.depth).adist(x, y), j1, x1,
                  y1, box)  # (dy², dx²)
                 for j1, _, x1, y1, box in self.iter_boxes(0, 0, 0)
                 if len(box)]
        if not found:
            return 0
        _, j1, x1, y1, box = min(found, key=lambda item: sum(item[0]))
        return j1 + box.get_index(x - x1, y - y1)


class SlotBox(HBox):
    """A content between two separators."""

    def get_index(self, x, y):
        if x < 0:
            return 0
        if x > self.width:
            return len(self)
        _, _, x1, y1, content = list(self.iter_boxes(0, 0, 0))[1]
        return 1 + content.get_index(x - x1, y - y1)


class IndexBox(SlotBox):
    """An index: its separators and content; the position before it
    belongs to its base."""

    def can_leftappend(self):
        return False


class FormulaBox(SlotBox):
    """An inline formula: its separators and content (unbroken)."""


class FormulaPart(MathList):
    """A part of an inline formula broken across lines (formula_parts):
    its boxes, the first part's with the separator before, the last
    part's with the one after; formula: the whole, parts: all."""
    break_after = True  # (the last part: False)


def formula_parts(box):
    """The parts of a FormulaBox to break across lines (TeX: after a
    relation or a binary operator on its top level), else [box]. Side by
    side they are the formula: the gap after a part belongs to it."""
    if type(box) is not FormulaBox or not box.childs[1].breaks:
        return [box]
    start, content, end = box.childs
    items = content.items
    cuts = [0] + list(content.breaks) + [len(items)]
    edges = [0] + [items[k][1] for k in content.breaks] + [content.width]
    parts = []
    for k1, k2, x1, x2 in zip(cuts, cuts[1:], edges, edges[1:]):
        part = [(b, x - x1, shift) for b, x, shift in items[k1:k2]]
        if k1 == 0:
            part.insert(0, (start, 0, 0))
        if k2 == len(items):
            part.append((end, x2 - x1, 0))
        parts.append(FormulaPart(part, box.device))
        parts[-1].width = x2 - x1
        parts[-1].formula, parts[-1].parts = box, parts
    parts[-1].break_after = False
    return parts


def joined(line):
    """line (its boxes) with the parts of a formula that are all in it
    as the formula again (not broken)."""
    result = []
    for box in line:
        result.append(box)
        if isinstance(box, FormulaPart) and box is box.parts[-1] \
                and result[-len(box.parts):] == box.parts:
            result[-len(box.parts):] = [box.formula]
    return result


def atoms(texel, style=GROUP_DEFAULTS):
    """The atoms and indices of a formula's content: (props, text) - a
    variable's character, a name, a text (kind and variant from style,
    its own color) - and containers."""
    group = {key: style.get(key, value)
             for key, value in GROUP_DEFAULTS.items()}
    for item in colored_runs(texel):
        if not isinstance(item, tuple):
            yield item
            continue
        text, color = item
        props = dict(group, color=color)  # (None: the text's around)
        if props['kind'] != 'variable':
            yield props, text
        else:
            for char in text:
                yield props, char


def item_class(item, style=GROUP_DEFAULTS):
    """The class of an atom (TeX: a fraction inner, others ord); a group
    of exactly one atom has its class (as in Word: a + b typed as
    groups); style: the kind and variant around it."""
    if isinstance(item, Fraction):
        return 'inner'
    if isinstance(item, Fence):
        return 'fence'  # (open to the left, close to the right)
    if isinstance(item, Delimiter):
        return SIDE_CLASSES[item.side]
    if isinstance(item, tuple):
        return atom_class(*item)
    if isinstance(item, MathGroup):
        found = list(atoms(item.childs[1], group_style(style, item)))
        if len(found) == 1 and not is_script(found[0]):
            return item_class(found[0])
    return 'ord'  # a root, a group of more, foreign texels


def atom_class(props, text):
    kind = props['kind']
    if kind == 'name':
        return 'op'
    if kind == 'text':
        return 'ord'
    return char_class(text)


def atom_box(props, text, cls, style, device=None, large=False):
    """The box of an atom: a glyph (large: an operator's display
    variant), a name's glyphs (auto: upright), a text in the text
    font."""
    size = style['font_size']
    kind, variant = props['kind'], props['variant']
    color = props.get('color') or style.get('color', 'black')
    if kind == 'text':
        return TextBox(text, updated_style(style, {'color': color}), device)
    if kind == 'variable':
        return AtomBox(text, cls, size, device, variant, large, color)
    if variant == 'auto':
        variant = 'normal'
    return HBox([AtomBox(char, cls, size, device, variant, color=color)
                 for char in text], device)


def foreign_box(texel, size, device=None, foreign=None):
    """A texel that is no math element: foreign(texel) (an expanded Raw),
    else (a paragraph break, an image ...) a placeholder, its indices at
    its left."""
    if foreign is not None:
        box = foreign(texel)
        if box is not None:
            return box
    return HBox([SepBox(size, device) for _ in range(length(texel))]
                + [PlaceholderBox(size, device)], device)


# the level of display style (TeX: D; 0 text, 1 script, 2 scriptscript)
DISPLAY = -1
# a group's mathstyle: its content's level
MATHSTYLES = {'display': DISPLAY, 'text': 0, 'script': 1, 'scriptscript': 2}


def group_level(group, level):
    """The level of a group's content: its mathstyle's, else level."""
    return MATHSTYLES.get(group.mathstyle, level)


def scale(level):
    """The size factor at level."""
    font = math_font()
    if level <= 0:
        return 1
    if level == 1:
        return font.get_math_constant(C.SCRIPT_PERCENT_SCALE_DOWN) / 100
    return font.get_math_constant(C.SCRIPT_SCRIPT_PERCENT_SCALE_DOWN) / 100


def math_list(texel, style, device=None, level=0, foreign=None,
              before=None):
    """The MathList of a formula's content texel at level (0: the
    formula, 1: an index ..., DISPLAY); style: the text style around the
    formula (its font_size); foreign(texel): the box of a texel that is
    no math element (None: a placeholder); before: the class of an atom
    before it (aligned: x &= y). Above level 0 no medium and thick spaces
    (TeX)."""
    size = style['font_size'] * scale(level)
    atom_style = updated_style(style, {'font_size': size})
    mu = size / 18
    items = []
    end = 0  # the right edge so far
    prev = before  # the class of the atom before
    base, base_x = Box(), 0  # the atom before
    base_k = 0  # its place in items
    base_limits = False  # are its sup and sub over and under it?
    # its prescripts: the width of the columns before the last, of the
    # last; the last prescript while another may stack with it
    pre_used, pre_width, pre_last = 0, 0, None
    top, bottom = 0, 0  # how far it and its limits reach up, down
    start = 0  # where its sup and sub begin
    stacked = False
    breaks = []  # (see MathList)
    found = list(atoms(texel, style))
    atom_classes = iter(fixed([before] + [item_class(item, style)
                                          for item in found
                                          if not is_script(item)
                                          and not is_space(item)])[1:])
    for at, elem in enumerate(found):
        if is_space(elem):  # (TeX: glue, the atoms' gap stays)
            box = SpaceBox(SPACES[elem[1]] * size, size, device)
            items.append((box, end, 0))
            end += box.width
            continue
        if not is_script(elem):
            cls = next(atom_classes)
            x = end
            space = 0
            if prev is not None:
                space = gap(prev, cls)
            if level > 0 and space > 3:
                space = 0
            x += space * mu
            if isinstance(elem, Fraction):
                box = fraction_box(elem, style, device, level, foreign)
            elif isinstance(elem, Root):
                box = root_box(elem, style, device, level, foreign)
            elif isinstance(elem, Fence):
                box = fence_box(elem, style, device, level, foreign)
            elif isinstance(elem, Accent):
                box = accent_box(elem, style, device, level, foreign)
            elif isinstance(elem, Matrix):
                box = matrix_box(elem, style, device, level, foreign)
            elif isinstance(elem, Enclose):
                box = enclose_box(elem, style, device, level, foreign)
            elif isinstance(elem, MathGroup):  # a group
                box = FormulaBox([SepBox(size, device),
                                  math_list(elem.childs[1],
                                            group_style(style, elem),
                                            device, group_level(elem, level),
                                            foreign),
                                  SepBox(size, device)], device)
            elif isinstance(elem, tuple):
                box = atom_box(*elem, cls, atom_style, device,
                               level == DISPLAY)
                labels = []  # (\xrightarrow: as wide as its labels)
                if elem[1] in XARROWS and elem[0]['kind'] == 'variable':
                    labels = labels_after(found, at)
                if labels:
                    width = 0.6 * size + max(
                        index_box(label, style, device, max(level, 0) + 1,
                                  foreign).width for label in labels)
                    stretched = arrow_box(elem[1], width, size, device,
                                          box.color)
                    # (its width the ink's: narrower than the glyph's)
                    if stretched.width > box.width:
                        box = stretched
            elif isinstance(elem, Delimiter):
                height = FENCE_SIZES[elem.size] * size
                sign = delimiter_sign(elem.char, height, size, device)
                sign.color = elem.style.get('color') \
                    or style.get('color', 'black')
                box = SignAtomBox(sign, size, device)
            elif isinstance(elem, RawIcon):
                box = RawBox(elem, atom_style, device)
            else:
                box = foreign_box(elem, size, device, foreign)
            if prev in ('rel', 'bin'):  # (a line may break after it)
                breaks.append(len(items))
            base_k = len(items)
            items.append((box, x, 0))
            end, prev = x + box.width, cls
            base, base_x = box, x
            base_limits = limits_of(elem, level)
            pre_used, pre_width, pre_last = 0, 0, None
            top, bottom = box.height, box.depth
            continue
        box = index_box(elem, style, device, max(level, 0) + 1,  # (D: S)
                        foreign)
        box.pos = elem.pos
        up = elem.pos in UP
        if elem.pos in ('presup', 'presub'):
            stack = pre_last and pre_last[0].pos != elem.pos
            if not stack:  # a new column, left of the others
                pre_used, pre_width = pre_used + pre_width, 0
            if box.width > pre_width:  # (the base moves right)
                delta = box.width - pre_width
                items[base_k:] = [(b, x + delta, shift)
                                  for b, x, shift in items[base_k:]]
                base_x += delta
                start += delta
                end += delta
                pre_width = box.width
            x = base_x - pre_used - box.width  # (right-aligned)
            shift = script_shift(base, up, size)
            if stack:  # (a pair: the next one in a new column)
                shift += stack_lack(pre_last, box, shift, up, size)
                pre_last = None
            else:
                pre_last = box, x, shift
        elif elem.pos in ('over', 'under') or base_limits:
            if up:  # over (under) the limits before
                x, shift = limit_place(base, base_x, box, up, size, top)
                top = shift + box.height
            else:
                x, shift = limit_place(base, base_x, box, up, size, bottom)
                bottom = box.depth - shift
        else:
            last = items[-1][0] if items else None
            if isinstance(last, IndexBox) and {last.pos, elem.pos} \
                    == {'sup', 'sub'} and not stacked:
                stacked = True  # under/over the one before
            else:
                stacked, start = False, end
            x = start
            if isinstance(base, AtomBox) and base.char in OPS:
                if not up:  # (OpenType MATH: the lower one left)
                    x -= base.italic_correction()
            elif up and isinstance(base, AtomBox):
                # (TeX: the upper one by the italic correction right)
                x += base.italic_correction()
            shift = script_shift(base, up, size)
            if stacked:  # keep the gap to the one before (TeX)
                shift += stack_lack(items[-1], box, shift, up, size)
        items.append((box, x, shift))
        end = max(end, x + box.width)
    if not items:
        items = [(PlaceholderBox(size, device), 0, 0)]
    box = MathList(items, device)
    box.breaks = breaks
    return box


def labels_after(found, at):
    """The limits (over, under) of the atom found[at]."""
    labels = []
    for item in found[at + 1:]:
        if not is_script(item):
            break
        if item.pos in ('over', 'under'):
            labels.append(item)
    return labels


def arrow_box(char, width, size, device=None, color='black'):
    """The SignAtomBox of an arrow stretched to width (\\xrightarrow)."""
    s = size / math_font().face.upem
    row = GlyphRow(h_stretched(char, width / s), size, device)
    row.color = color
    return SignAtomBox(row, size, device)


def limits_of(atom, level):
    """Are an atom's sup and sub over and under it (TeX: in display style
    a large operator, not an integral, or a name such as lim; always a
    brace: \\underbrace{x}_{a}); a group's limits first?"""
    if isinstance(atom, Accent):
        return atom.char in BRACES
    if level != DISPLAY:
        return False
    if isinstance(atom, MathGroup) and atom.limits is not None:
        return atom.limits
    if isinstance(atom, MathGroup) and atom.kind == 'name':
        return get_text(atom.childs[1]) in LIMIT_NAMES
    if not isinstance(atom, tuple):
        return False
    props, text = atom
    if props['kind'] == 'name':
        return text in LIMIT_NAMES
    return text in OPS and text not in INTEGRALS


def stack_lack(other, box, shift, up, size):
    """How far box (shift) is moved up (up) or down so that the gap to
    the index other (box, x, shift) stacked with it is wide enough, size:
    the base's size (SUB_SUPERSCRIPT_GAP_MIN)."""
    font = math_font()
    other, _, other_shift = other
    space = shift - box.depth - other_shift - other.height
    if not up:
        space = other_shift - other.depth - shift - box.height
    lack = font.get_math_constant(C.SUB_SUPERSCRIPT_GAP_MIN) \
        * size / font.face.upem - space
    if lack <= 0:
        return 0
    if up:
        return lack
    return -lack


def limit_place(base, base_x, box, up, size, edge):
    """(x, shift) of a limit box over (up) or under the base,
    centered, size: the base's size, edge: how far base and the limits
    before reach up or down (TeX, the font's MATH constants)."""
    font = math_font()
    s = size / font.face.upem
    ic = 0  # (a slanted operator's limits apart; not in \overset)
    if isinstance(base, AtomBox) and base.char in OPS:
        ic = base.italic_correction() / 2
    x = base_x + (base.width - box.width) / 2
    if up:
        rise = max(font.get_math_constant(C.UPPER_LIMIT_GAP_MIN) * s
                   + box.depth,
                   font.get_math_constant(C.UPPER_LIMIT_BASELINE_RISE_MIN)
                   * s)
        return x + ic, edge + rise
    drop = max(font.get_math_constant(C.LOWER_LIMIT_GAP_MIN) * s
               + box.height,
               font.get_math_constant(C.LOWER_LIMIT_BASELINE_DROP_MIN) * s)
    return x - ic, -edge - drop


def script_shift(base, up, size):
    """How far an index of base is raised (up) or lowered (negative),
    size: the base's size (TeX, the font's MATH constants)."""
    font = math_font()
    s = size / font.face.upem
    if up:
        return max(font.get_math_constant(C.SUPERSCRIPT_SHIFT_UP) * s,
                   base.height - font.get_math_constant(
                       C.SUPERSCRIPT_BASELINE_DROP_MAX) * s)
    return -max(font.get_math_constant(C.SUBSCRIPT_SHIFT_DOWN) * s,
                base.depth + font.get_math_constant(
                    C.SUBSCRIPT_BASELINE_DROP_MIN) * s)


def index_box(index, style, device, level, foreign=None):
    level = group_level(index, level)
    size = style['font_size'] * scale(level)
    return IndexBox([SepBox(size, device),
                     math_list(index.childs[1], group_style(style, index),
                               device, level, foreign),
                     SepBox(size, device)], device)


class ScriptBox(MathList):
    """An index alone in the text: raised or lowered against the text's
    baseline; the position before it belongs to the text."""

    def can_leftappend(self):
        return False


def index_alone_box(index, style, device=None, foreign=None):
    """The ScriptBox of index alone in the text: like super-/subscript
    text (vertical_position), its content in math."""
    size = style['font_size'] * VPOS_SCALE
    box = index_box(index, updated_style(style, {'font_size': size}),
                    device, 0, foreign)
    shift = VPOS_RAISE * size
    if index.pos not in UP:
        shift = -VPOS_LOWER * size
    return ScriptBox([(box, 0, shift)], device)


class FractionBox(MathList):
    """A fraction: numerator and denominator centered over and under the
    rule (on the math axis); its separators at their ends."""
    rule = (0, 0)  # the rule: its top, thickness
    pad = 0  # the space left and right of the rule
    color = 'black'  # the rule's

    def can_leftappend(self):
        return False

    def draw(self, x, y, gc):
        MathList.draw(self, x, y, gc)
        top, thickness = self.rule
        if thickness:  # (none: \atop)
            self.device.fill_rect(x + self.pad, y + top,
                                  self.width - 2 * self.pad, thickness,
                                  self.color, gc)

    def get_index(self, x, y):
        """Above the rule: in the numerator, below: in the
        denominator."""
        top, thickness = self.rule
        numerator, denominator = list(self.iter_boxes(0, 0, 0))[1:4:2]
        j1, _, x1, y1, part = numerator
        if y > top + thickness / 2:
            j1, _, x1, y1, part = denominator
        return j1 + part.get_index(x - x1, y - y1)


def fraction_box(fraction, style, device, level, foreign=None):
    """The FractionBox of fraction at level; its parts one level higher
    (TeX: text style)."""
    font = math_font()
    size = style['font_size'] * scale(level)
    s = size / font.face.upem
    numerator = math_list(fraction.childs[1], style, device, level + 1,
                          foreign)
    denominator = math_list(fraction.childs[3], style, device, level + 1,
                            foreign)
    axis = font.get_math_constant(C.AXIS_HEIGHT) * s
    thickness = 0  # (no rule: \atop)
    if fraction.bar:
        thickness = font.get_math_constant(C.FRACTION_RULE_THICKNESS) * s
        constants = (C.FRACTION_NUMERATOR_SHIFT_UP,
                     C.FRACTION_NUMERATOR_GAP_MIN,
                     C.FRACTION_DENOMINATOR_SHIFT_DOWN,
                     C.FRACTION_DENOMINATOR_GAP_MIN)
        if level == DISPLAY:
            constants = (C.FRACTION_NUMERATOR_DISPLAY_STYLE_SHIFT_UP,
                         C.FRACTION_NUM_DISPLAY_STYLE_GAP_MIN,
                         C.FRACTION_DENOMINATOR_DISPLAY_STYLE_SHIFT_DOWN,
                         C.FRACTION_DENOM_DISPLAY_STYLE_GAP_MIN)
        up_min, up_gap, down_min, down_gap = [
            font.get_math_constant(c) * s for c in constants]
        up = max(up_min, axis + thickness / 2 + numerator.depth + up_gap)
        down = max(down_min,
                   denominator.height - axis + thickness / 2 + down_gap)
    else:  # (TeX: the gap at least the minimum, both moved apart)
        constants = (C.STACK_TOP_SHIFT_UP, C.STACK_BOTTOM_SHIFT_DOWN,
                     C.STACK_GAP_MIN)
        if level == DISPLAY:
            constants = (C.STACK_TOP_DISPLAY_STYLE_SHIFT_UP,
                         C.STACK_BOTTOM_DISPLAY_STYLE_SHIFT_DOWN,
                         C.STACK_DISPLAY_STYLE_GAP_MIN)
        up, down, gap_min = [font.get_math_constant(c) * s
                             for c in constants]
        lack = gap_min - (up - numerator.depth) \
            + (denominator.height - down)
        if lack > 0:
            up, down = up + lack / 2, down + lack / 2
    pad = 0.12 * size  # (TeX: \nulldelimiterspace)
    width = max(numerator.width, denominator.width) + 2 * pad
    xn = (width - numerator.width) / 2
    xd = (width - denominator.width) / 2
    part_size = style['font_size'] * scale(level + 1)
    box = FractionBox([(SepBox(part_size, device), xn, up),
                       (numerator, xn, up),
                       (SepBox(part_size, device), xn + numerator.width, up),
                       (denominator, xd, -down),
                       (SepBox(part_size, device), xd + denominator.width,
                        -down)], device)
    box.width, box.pad = width, pad
    box.rule = (box.height - axis - thickness / 2, thickness)
    box.color = style.get('color', 'black')  # (the text's around)
    return box


class SignBox(Box):
    """A sign without an index (the radical sign): its glyphs (gid, y)
    - each raised by y font units -, the whole raised by lift."""
    color = 'black'

    def __init__(self, sign, size, lift, device=None):
        if device is not None:
            self.device = device
        glyphs, top, bottom, width = sign
        s = size / math_font().face.upem
        self.glyphs, self.size, self.lift = glyphs, size, lift
        self.width = width * s
        self.height = top * s + lift
        self.depth = -bottom * s - lift

    def __len__(self):
        return 0

    def draw(self, x, y, gc):
        font = math_font()
        s = self.size / font.face.upem
        base = y + self.height - self.lift
        for gid, raised in self.glyphs:
            self.device.draw_glyph(font, gid, x, base - raised * s,
                                   self.size, gc, self.color)


class RootBox(MathList):
    """A root: the radical sign, the rule over the radicand, the degree
    before; its separators at the ends of degree and radicand."""
    rule = (0, 0)  # the rule: its top, thickness
    rule_x = 0  # where it starts
    sign = None  # the SignBox
    color = 'black'  # the rule's

    def can_leftappend(self):
        return False

    def draw(self, x, y, gc):
        MathList.draw(self, x, y, gc)
        top, thickness = self.rule
        self.device.fill_rect(x + self.rule_x, y + top,
                              self.width - self.rule_x, thickness,
                              self.color, gc)

    def get_index(self, x, y):
        """Left of the radicand: in the degree, else in the radicand."""
        parts = [(j1, x1, y1, box) for j1, _, x1, y1, box
                 in self.iter_boxes(0, 0, 0) if isinstance(box, MathList)]
        j1, x1, y1, part = parts[-1]
        if len(parts) == 2 and x < x1:
            j1, x1, y1, part = parts[0]
        return j1 + part.get_index(x - x1, y - y1)


def radical_sign(height):
    """The radical sign at least height (font units) tall."""
    return stretched('\u221a', height)


def stretched(char, height):
    """The sign of char at least height (font units) tall: (glyphs, top,
    bottom, width) - glyphs: (gid, y). A variant of the font, or, taller,
    the assembly of its parts."""
    font = math_font()
    base = gid = font.get_nominal_glyph(ord(char))
    for variant in font.get_math_glyph_variants(base, 'TTB'):
        gid = variant.glyph
        if -font.get_glyph_extents(gid).height >= height:
            break
    glyphs = [(gid, 0)]
    parts, _ = font.get_math_glyph_assembly(base, 'TTB')
    if -font.get_glyph_extents(gid).height < height and parts:
        glyphs = assemble(parts, height)
    return sign_extents(glyphs)


def assemble(parts, height, direction='TTB'):
    """The glyphs (gid, y) of an assembly height (font units) tall, bottom
    up (LTR: (gid, x), width, from the left; MathML Core: the extenders
    as often as needed, the parts overlapping evenly)."""
    overlap = math_font().get_math_min_connector_overlap(direction)
    n = 0  # the extenders repeated
    while True:
        seq = [part for part in parts for _ in range(n if part.flags else 1)]
        full = sum(part.full_advance for part in seq)
        if full - overlap * (len(seq) - 1) >= height:
            break
        n += 1
    overlap = (full - height) / (len(seq) - 1)
    glyphs, y = [], 0
    for part in seq:
        glyphs.append((part.glyph, y))
        y += part.full_advance - overlap
    return glyphs


def sign_extents(glyphs):
    """(glyphs, top, bottom, width) of the glyphs (gid, y)."""
    font = math_font()
    tops, bottoms = [], []
    for gid, y in glyphs:
        e = font.get_glyph_extents(gid)
        tops.append(y + e.y_bearing)
        bottoms.append(y + e.y_bearing + e.height)
    width = max(font.get_glyph_h_advance(gid) for gid, _ in glyphs)
    return glyphs, max(tops), min(bottoms), width


def root_box(root, style, device, level, foreign=None):
    """The RootBox of root at level: the radicand at the same level, the
    degree in scriptscript (TeX, the font's RADICAL_* constants)."""
    font = math_font()
    size = style['font_size'] * scale(level)
    s = size / font.face.upem
    radicand = math_list(root.radicand, style, device, level, foreign)
    gap = font.get_math_constant(C.RADICAL_VERTICAL_GAP) * s
    if level == DISPLAY:
        gap = font.get_math_constant(C.RADICAL_DISPLAY_STYLE_VERTICAL_GAP) * s
    thickness = font.get_math_constant(C.RADICAL_RULE_THICKNESS) * s
    need = radicand.height + radicand.depth + gap + thickness
    sign = radical_sign(need / s)
    _, top, bottom, _ = sign
    total = (top - bottom) * s
    if total > need:  # the extra space: half of it into the gap
        gap += (total - need) / 2
    rule_top = radicand.height + gap + thickness
    sign = SignBox(sign, size, rule_top - top * s, device)
    sign.color = style.get('color', 'black')  # (the text's around)
    items = []
    sign_x = 0
    if root.degree is not None:
        degree = math_list(root.degree, style, device, 2, foreign)
        degree_size = style['font_size'] * scale(2)
        before = font.get_math_constant(C.RADICAL_KERN_BEFORE_DEGREE) * s
        after = font.get_math_constant(C.RADICAL_KERN_AFTER_DEGREE) * s
        raised = font.get_math_constant(
            C.RADICAL_DEGREE_BOTTOM_RAISE_PERCENT) / 100 * total
        shift = raised - sign.depth
        items = [(SepBox(degree_size, device), before, shift),
                 (degree, before, shift),
                 (SepBox(degree_size, device), before + degree.width,
                  shift)]
        sign_x = max(before + degree.width + after, 0)
    x = sign_x + sign.width
    if root.degree is None:
        items.append((SepBox(size, device), x, 0))
    items += [(sign, sign_x, 0), (radicand, x, 0),
              (SepBox(size, device), x + radicand.width, 0)]
    box = RootBox(items, device)
    extra = font.get_math_constant(C.RADICAL_EXTRA_ASCENDER) * s
    box.height = max(box.height, rule_top + extra)
    box.width = x + radicand.width
    box.rule = (box.height - rule_top, thickness)
    box.rule_x, box.sign = x, sign
    box.color = style.get('color', 'black')  # (the text's around)
    return box


class FenceBox(MathList):
    """Brackets: the signs left and right (SignBoxes), the content
    between; its separators at its ends."""
    left = right = None

    def can_leftappend(self):
        return False

    def get_index(self, x, y):
        """In the content."""
        for j1, _, x1, y1, box in self.iter_boxes(0, 0, 0):
            if type(box) is MathList:
                return j1 + box.get_index(x - x1, y - y1)


# TeX's fixed sizes of brackets (\big ...): their height in em
FENCE_SIZES = {'big': 0.85, 'Big': 1.15, 'bigg': 1.45, 'Bigg': 1.75}


def fence_box(fence, style, device, level, foreign=None):
    """The FenceBox of fence at level: auto - the brackets centred on
    the math axis, as tall as the content above and below it (TeX:
    \\delimiterfactor 901, \\delimitershortfall 5pt); fixed sizes the
    same; normal: the plain glyph, as typed; none: a small gap
    (\\nulldelimiterspace)."""
    font = math_font()
    size = style['font_size'] * scale(level)
    s = size / font.face.upem
    content = math_list(fence.childs[1], style, device, level, foreign)
    axis = font.get_math_constant(C.AXIS_HEIGHT) * s
    delta = max(content.height - axis, content.depth + axis)
    height = max(2 * delta * 0.901, 2 * delta - 0.5 * size)
    if fence.size in FENCE_SIZES:
        height = FENCE_SIZES[fence.size] * size
    if fence.size == 'normal':
        height = 0
    left, right = [delimiter_sign(char, height, size, device,
                                  fence.size != 'normal')
                   for char in (fence.left, fence.right)]
    left.color = right.color = style.get('color', 'black')
    x = left.width
    end = x + content.width
    box = FenceBox([(SepBox(size, device), x, 0), (left, 0, 0),
                    (content, x, 0), (SepBox(size, device), end, 0),
                    (right, end, 0)], device)
    box.left, box.right = left, right
    return box


def delimiter_sign(char, height, size, device=None, centred=True):
    """The SignBox of a bracket: char at least height tall, centred on the
    math axis (else as typed); none (''): a small gap
    (\\nulldelimiterspace)."""
    font = math_font()
    s = size / font.face.upem
    if not char:
        return SignBox(([], 0, 0, 0.12 * font.face.upem), size, 0, device)
    sign = stretched(char, height / s)
    lift = 0
    if centred:
        _, top, bottom, _ = sign
        axis = font.get_math_constant(C.AXIS_HEIGHT) * s
        lift = axis - (top + bottom) / 2 * s
    return SignBox(sign, size, lift, device)


class SignAtomBox(MathBox):
    """A sign as an atom (a Delimiter, a stretched arrow): one index, as
    the texel."""

    def __init__(self, sign, size, device=None):
        if device is not None:
            self.device = device
        self.sign, self.size, self.width = sign, size, sign.width
        self.height, self.depth = sign.height, sign.depth

    def draw(self, x, y, gc):
        self.sign.draw(x, y, gc)


class AccentBox(MathList):
    """An accent: the content, the accent over or under it; its
    separators at the content's ends."""

    def can_leftappend(self):
        return False


class GlyphRow(Box):
    """Glyphs (gid, x - font units) side by side, from their ink's left
    edge (a stretched accent); no index."""
    color = 'black'

    def __init__(self, glyphs, size, device=None):
        if device is not None:
            self.device = device
        font = math_font()
        s = size / font.face.upem
        found = [(x, font.get_glyph_extents(gid)) for gid, x in glyphs]
        self.left = min(x + e.x_bearing for x, e in found)
        right = max(x + e.x_bearing + e.width for x, e in found)
        self.glyphs, self.size = glyphs, size
        self.width = (right - self.left) * s
        self.height = max(e.y_bearing for _, e in found) * s
        self.depth = -min(e.y_bearing + e.height for _, e in found) * s

    def __len__(self):
        return 0

    def draw(self, x, y, gc):
        font = math_font()
        s = self.size / font.face.upem
        for gid, gx in self.glyphs:
            self.device.draw_glyph(font, gid, x + (gx - self.left) * s,
                                   y + self.height, self.size, gc,
                                   self.color)


def h_stretched(char, width):
    """The glyphs (gid, x) of char at least width (font units) wide: the
    glyph, wider the assembly of its parts (exactly width), without
    parts the first variant wide enough (else the widest)."""
    font = math_font()
    gid = font.get_nominal_glyph(ord(char))
    if font.get_glyph_extents(gid).width >= width:
        return [(gid, 0)]
    parts, _ = font.get_math_glyph_assembly(gid, 'LTR')
    if parts:
        return assemble(parts, width, 'LTR')
    for variant in font.get_math_glyph_variants(gid, 'LTR'):
        gid = variant.glyph
        if font.get_glyph_extents(gid).width >= width:
            break
    return [(gid, 0)]


def accent_box(accent, style, device, level, foreign=None):
    """The AccentBox of accent at level: a combining character (\\hat)
    as designed over the x-height, raised over taller content (TeX,
    the font's ACCENT_BASE_HEIGHT), others (\\overbrace) stacked with a
    gap; over a single character centred at its accent attachment."""
    font = math_font()
    size = style['font_size'] * scale(level)
    s = size / font.face.upem
    content = math_list(accent.childs[1], style, device, level, foreign)
    char = WIDE.get(accent.char, accent.char)
    glyphs = [(font.get_nominal_glyph(ord(char)) or 0, 0)]
    if accent.char in STRETCHY:
        glyphs = h_stretched(char, content.width / s)
    sign = GlyphRow(glyphs, size, device)
    sign.color = style.get('color', 'black')  # (the text's around)
    center = content.width / 2
    atoms = [box for box, _, _ in content.items]
    if len(atoms) == 1 and isinstance(atoms[0], AtomBox):
        atom = atoms[0]
        center = font.get_math_glyph_top_accent_attachment(atom.gid) \
            * atom.size / font.face.upem
    over = accent.side == 'over'
    if unicodedata.combining(char) and over:
        base = font.get_math_constant(C.ACCENT_BASE_HEIGHT) * s
        shift = max(content.height - base, 0)
    elif unicodedata.combining(char):
        shift = -content.depth
    elif over:
        gap = font.get_math_constant(C.STRETCH_STACK_GAP_BELOW_MIN) * s
        shift = content.height + gap + sign.depth
    else:
        gap = font.get_math_constant(C.STRETCH_STACK_GAP_ABOVE_MIN) * s
        shift = -content.depth - gap - sign.height
    x = max(sign.width / 2 - center, 0)  # (the content right of 0)
    return AccentBox([(SepBox(size, device), x, 0), (content, x, 0),
                     (SepBox(size, device), x + content.width, 0),
                     (sign, x + center - sign.width / 2, shift)], device)


class EncloseBox(FenceBox):
    """An Enclose: its content, the frame or strokes over it; its
    separators at the content's ends (as brackets: clicks into it)."""
    notation, thickness, color = 'boxed', 0, 'black'

    def draw(self, x, y, gc):
        if not self.notation.endswith('phantom'):
            MathList.draw(self, x, y, gc)
        w, h, t = self.width, self.height + self.depth, self.thickness
        device, color = self.device, self.color
        if self.notation == 'boxed':
            for rect in ((x, y, w, t), (x, y + h - t, w, t), (x, y, t, h),
                         (x + w - t, y, t, h)):
                device.fill_rect(*rect, color, gc)
        if self.notation in ('cancel', 'xcancel'):
            device.draw_line(x, y + h, x + w, y, 1, gc, color)
        if self.notation in ('bcancel', 'xcancel'):
            device.draw_line(x, y, x + w, y + h, 1, gc, color)


def enclose_box(enclose, style, device, level, foreign=None):
    """The EncloseBox of enclose at level: boxed - a frame as thick as a
    fraction's rule, 0.3 em around the content (TeX: \\fboxsep 3pt);
    struck through - the strokes from corner to corner of the content;
    in the colour of the text around; a phantom: not drawn, hphantom
    without height and depth, vphantom without width."""
    font = math_font()
    size = style['font_size'] * scale(level)
    content = math_list(enclose.childs[1], style, device, level, foreign)
    pad = 0
    thickness = font.get_math_constant(C.FRACTION_RULE_THICKNESS) \
        * size / font.face.upem
    if enclose.notation == 'boxed':
        pad = 0.3 * size + thickness
    end = pad + content.width
    box = EncloseBox([(SepBox(size, device), pad, 0), (content, pad, 0),
                      (SepBox(size, device), end, 0)], device)
    box.width = end + pad
    box.height, box.depth = content.height + pad, content.depth + pad
    if enclose.notation == 'hphantom':
        box.height = box.depth = 0
    elif enclose.notation == 'vphantom':
        box.width = 0
    box.notation, box.thickness = enclose.notation, thickness
    box.color = style.get('color', 'black')
    return box


class MatrixBox(MathList):
    """A Matrix: its cells in rows and columns, each followed by a
    separator (the first before them); rules: its lines (x1, y1, x2, y2,
    dash - 0: solid) from its top left."""
    rules, thickness, color = (), 0, 'black'

    def can_leftappend(self):
        return False

    def draw(self, x, y, gc):
        MathList.draw(self, x, y, gc)
        t = self.thickness
        for x1, y1, x2, y2, dash in self.rules:
            length = max(x2 - x1, y2 - y1)
            on, start = dash or length, 0  # (dashed: on, off, on ...)
            while start < length:
                piece = min(on, length - start)
                if x1 == x2:
                    self.device.fill_rect(x + x1 - t / 2, y + y1 + start,
                                          t, piece, self.color, gc)
                else:
                    self.device.fill_rect(x + x1 + start, y + y1 - t / 2,
                                          piece, t, self.color, gc)
                start += 2 * on

    def get_index(self, x, y):
        """In the nearest cell."""
        found = [(sum(Rect(x1, y1, x1 + box.width,
                           y1 + box.height + box.depth).adist(x, y)),
                  j1, x1, y1, box)
                 for j1, _, x1, y1, box in self.iter_boxes(0, 0, 0)
                 if type(box) is MathList]
        _, j1, x1, y1, box = min(found, key=lambda item: item[0])
        return j1 + box.get_index(x - x1, y - y1)


def matrix_box(matrix, style, device, level, foreign=None):
    """The MatrixBox of matrix at level: the cells in text style
    (aligned: display style); columns as wide as their widest cell, 1 em
    between them (TeX: 2 \\arraycolsep; aligned: none within a pair, 2 em
    between pairs); rows at least as tall as TeX's strut (aligned: 0.3 em
    more between them, \\jot); centred on the math axis (\\vcenter).
    Lines between columns in the middle of the gap, outside 0.5 em off;
    as thick as a fraction's rule."""
    font = math_font()
    size = style['font_size'] * scale(level)
    n = matrix.ncols
    aligned = matrix.kind == 'aligned'
    inner = max(level, 0)  # (TeX: an array's cells in text style)
    if aligned and level <= 0:
        inner = DISPLAY
    boxes = []
    for k, cell in enumerate(matrix.childs[1::2]):
        before = None
        if aligned and k % n % 2:  # (x &= y: = a relation)
            before = 'ord'
        boxes.append(math_list(cell, style, device, inner, foreign,
                               before))
    rows = [boxes[k:k + n] for k in range(0, len(boxes), n)]
    widths = [max([row[c].width for row in rows if c < len(row)] + [0])
              for c in range(n)]
    vlines, hlines = rules(matrix.vlines, n), rules(matrix.hlines, len(rows))
    xs, x = [], 0
    if vlines[0] != ' ':
        x = 0.5 * size
    for c in range(n):
        xs.append(x)
        x += widths[c]
        if not aligned:
            x += size
        elif c % 2:
            x += 2 * size
    right = xs[-1] + widths[-1]
    if vlines[-1] != ' ':
        right += 0.5 * size
    lines, bottoms, y = [], [], 0  # the rows' baselines, bottoms
    for row in rows:
        if aligned and lines:
            y += 0.3 * size
        y += max([box.height for box in row] + [0.84 * size])
        lines.append(y)
        y += max([box.depth for box in row] + [0.36 * size])
        bottoms.append(y)
    axis = font.get_math_constant(C.AXIS_HEIGHT) * size / font.face.upem
    top = axis + y / 2  # (above the baseline)
    part_size = style['font_size'] * scale(inner)
    items = [(SepBox(part_size, device), 0, top - lines[0])]
    for k, box in enumerate(boxes):
        r, c = divmod(k, n)
        free = widths[c] - box.width
        x = xs[c] + {'l': 0, 'c': free / 2, 'r': free}[
            column_align(matrix, c)]
        shift = top - lines[r]
        items += [(box, x, shift),
                  (SepBox(part_size, device), x + box.width, shift)]
    box = MatrixBox(items, device)
    box.height, box.depth = top, y - top  # (the rows, not only the cells)
    box.width = right
    dashes = {':': 0.25 * size}
    edges = [0] + [(xs[c - 1] + widths[c - 1] + xs[c]) / 2
                   for c in range(1, n)] + [right]
    box.rules = [(x, 0, x, y, dashes.get(line, 0))
                 for x, line in zip(edges, vlines) if line != ' ']
    edges = [0] + bottoms[:-1] + [y]
    box.rules += [(0, edge, right, edge, dashes.get(line, 0))
                  for edge, line in zip(edges, hlines) if line != ' ']
    box.thickness = font.get_math_constant(C.FRACTION_RULE_THICKNESS) \
        * size / font.face.upem
    box.color = style.get('color', 'black')
    return box


def place_at(box, i, x, y):
    """(x, y, place) of the innermost place (a MathList: the content of
    a formula, an index, a numerator ...) of box at (x, y) holding index
    i, or None."""
    for j1, j2, x1, y1, child in box.iter_boxes(0, x, y):
        if j1 <= i <= j2:
            found = place_at(child, i - j1, x1, y1)
            if found:
                return found
    if type(box) in (MathList, FormulaPart):  # (not a fraction or root)
        return x, y, box
    return None


def formula_box(formula, style, device=None, foreign=None):
    """The FormulaBox of formula; style: the text style around it."""
    size = style['font_size']
    return FormulaBox([SepBox(size, device),
                       math_list(formula.childs[1],
                                 group_style(style, formula), device,
                                 group_level(formula, 0), foreign),
                       SepBox(size, device)], device)


class DisplayBox(SlotBox):
    """A displayed formula: its separators and content, centred in a row
    of its own; its number at the right."""
    standalone = True
    indent = 0  # (the content centred)
    number = None  # its TextBox
    number_at = (0, 0)  # where it is drawn

    def draw(self, x, y, gc):
        SlotBox.draw(self, x, y, gc)
        if self.number:
            dx, dy = self.number_at
            self.number.draw(x + dx, y + dy, gc)

    def iter_boxes(self, i, x, y):
        return SlotBox.iter_boxes(self, i, x + self.indent, y)

    def get_index(self, x, y):
        if x < self.indent:
            return 0
        return SlotBox.get_index(self, x, y)  # (iter_boxes adds indent)


def display_box(formula, style, width, number=None, device=None,
                foreign=None):
    """The DisplayBox of formula, width: the paragraph's; style: the
    text style around it; number: the text shown at the right."""
    size = style['font_size']
    box = DisplayBox([SepBox(size, device),
                      math_list(formula.childs[1], style, device, DISPLAY,
                                foreign),
                      SepBox(size, device)], device)
    content = box.width
    box.indent = max(width - content, 0) / 2
    box.width = max(width, content)
    box.margin = 0.5 * size
    if not number:
        return box
    box.number = TextBox(number, style, device)
    space = width - box.number.width - size  # left of it, 1 em apart
    if content > space:  # as in TeX: in a row of its own below
        top = box.height + box.depth + 0.25 * size
    else:
        if box.indent + content > space:  # centred left of it
            box.indent = (space - content) / 2
        box.height = max(box.height, box.number.height)
        top = box.height - box.number.height
    box.number_at = (width - box.number.width, top)
    box.depth = max(box.depth, top + box.number.height + box.number.depth
                    - box.height)
    return box


