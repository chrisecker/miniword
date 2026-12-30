"""
The texels of formulas (develnotes/math_plan.md): MathGroup (a group,
also an index or limit of the atom before it), Fraction, Root, Fence,
Accent, Enclose, Delimiter, Kern, Matrix and DisplayFormula; walking
through their content.
"""

from copy import copy as shallow_copy
from ..textmodel.texeltree import Container, Single, Text, NL, NULL_TEXEL
from ..textmodel.styles import updated_style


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
    """The content framed, struck through or with other extents
    (MathML's menclose, mpadded); its notation: the LaTeX command
    (ENCLOSURES; the extents: EXTENTS), or raisebox - its text raised by
    lift, a LaTeX length ("0.5em")."""

    def __init__(self, content=None, notation='boxed', lift=None):
        self.childs = [NL, content or NULL_TEXEL, NL]
        self.notation, self.lift = notation, lift
        self.compute_weights()

    def set_notation(self, notation):  # (for editor.set_texel_attributes)
        return changed(self, 'notation', notation)

    def set_lift(self, lift):
        return changed(self, 'lift', lift)


ENCLOSURES = ('boxed', 'cancel', 'bcancel', 'xcancel', 'phantom',
              'hphantom', 'vphantom', 'smash', 'smash[t]', 'smash[b]',
              'mathllap', 'mathrlap', 'mathclap')


class Delimiter(Single):
    """A bracket of a fixed size (big ...) alone, no content: TeX's \\big/
    (side ''), \\bigl( (l), \\bigr) (r), \\bigm| (m); the side gives
    its spacing. Size auto: \\middle|, as tall as the Fence it stands
    directly in (elsewhere the plain character)."""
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


class Kern(Single):
    """A space of a LaTeX length, also negative; command: the LaTeX command
    written back (NEG_SPACES, KERNS)."""
    text = '￼'

    def __init__(self, length='-3mu', command='!', style=None):
        Single.__init__(self, style)
        self.length, self.command = length, command

    def set_length(self, length):  # (for editor.set_texel_attributes)
        return changed(self, 'length', length)


NEG_SPACES = {'!': '-3mu', 'negmedspace': '-4mu', 'negthickspace': '-5mu'}
KERNS = ('kern', 'mkern', 'hskip', 'mskip', 'hspace')  # (with a length)


# the side of a Delimiter: its atom class
SIDE_CLASSES = {'': 'ord', 'l': 'open', 'r': 'close', 'm': 'rel'}


class Accent(Container):
    """An accent: its character over or under the content (side),
    [NL, content, NL]; a character of STRETCHY as wide as the content."""

    def __init__(self, content=None, char='\u0302', side='over'):
        self.childs = [NL, content or NULL_TEXEL, NL]
        self.char, self.side = char, side
        self.compute_weights()

    # (for editor.set_texel_attributes)
    def set_char(self, char):
        return changed(self, 'char', char)

    def set_side(self, side):
        return changed(self, 'side', side)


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
    columns), display (the same, the cells in display style), small (in
    an index's size, close together) or aligned (pairs of columns,
    display style); vlines, hlines: the lines at the boundaries of the
    columns, rows (see rules). Brackets are a Fence around it."""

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
                'dcases': ('display', 'll', ('{', '')),
                'drcases': ('display', 'll', ('', '}')),
                'smallmatrix': ('small', '', None),
                'aligned': ('aligned', '', None),
                'split': ('aligned', '', None),  # (written as aligned)
                'gathered': ('aligned', 'c', None)}


def is_modulus(elem):
    """Is elem the (mod n) of \\pmod{n}: plain brackets, the name mod
    first in them?"""
    if not isinstance(elem, Fence) \
            or (elem.left, elem.right, elem.size) != ('(', ')', 'normal'):
        return False
    first = next(runs(elem.childs[1]), None)
    return isinstance(first, MathGroup) and first.kind == 'name' \
        and not (first.pos or first.variant or first.mathstyle) \
        and list(runs(first.childs[1])) == ['mod']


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
        Kern, Matrix, DisplayFormula)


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


def is_script(elem):
    """Is elem an index (with a pos)? Its base is the atom before it;
    deeper: an index in an index's content."""
    return isinstance(elem, MathGroup) and elem.pos is not None


# the level of display style (TeX: D; 0 text, 1 script, 2 scriptscript)
DISPLAY = -1
# a group's mathstyle: its content's level
MATHSTYLES = {'display': DISPLAY, 'text': 0, 'script': 1, 'scriptscript': 2}
