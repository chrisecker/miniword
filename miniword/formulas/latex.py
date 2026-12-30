"""
Formulas to LaTeX (tex, group_tex, element_tex) and LaTeX to formulas
(formula, display_formula), for Markdown's $...$ and $$...$$. The import
reads what the export writes and the symbols Tab completes
(symbols.SYMBOLS). Other commands, environments, & and ~ become RawIcons
(their source; the braces after a command stay groups), so the export
writes them back. Anything else gives None: the source stays text.
"""

import re
import unicodedata
from ..textmodel.texeltree import Text, NULL_TEXEL, grouped, length
from ..textmodel.styles import set_properties
from .texels import MathGroup, Fraction, Root, Fence, Accent, Enclose, \
    ENCLOSURES, Delimiter, Matrix, DisplayFormula, MATHSTYLES, ACCENTS, \
    ACCENT_TEX, ENVIRONMENTS, is_script, Kern, NEG_SPACES, KERNS, runs, \
    colored_runs, column_align, rules, is_modulus, elements
from .chars import OPS, XARROWS, points
from .symbols import SYMBOLS, DOTS_SPACES, CHAR_TEX
from ..mdelements.raw import Raw, RawIcon

# names LaTeX has a command for
NAMES = set('sin cos tan cot sec csc arcsin arccos arctan sinh cosh tanh '
            'coth exp log ln lg lim liminf limsup max min sup inf det dim '
            'ker deg gcd hom arg Pr'.split())
# the LaTeX commands of the variants
VARIANT_TEX = {'normal': 'mathrm', 'italic': 'mathit', 'bold': 'mathbf',
               'bold-italic': 'boldsymbol', 'double-struck': 'mathbb',
               'script': 'mathcal', 'roundhand': 'mathscr',
               'fraktur': 'mathfrak', 'sans-serif': 'mathsf',
               'sans-serif-italic': 'mathsfit', 'monospace': 'mathtt'}
# the bold forms: LaTeX \boldsymbol{\mathfrak{...}} (its bold math fonts)
BOLD_VARIANTS = {'bold-script': 'script', 'bold-roundhand': 'roundhand',
                 'bold-fraktur': 'fraktur', 'bold-sans-serif': 'sans-serif',
                 'sans-serif-bold-italic': 'sans-serif-italic'}
SCRIPT_TEX = {'sup': '^', 'sub': '_', 'over': '^', 'under': '_',
              'presup': '^', 'presub': '_'}
# the bars of a Fence of the plain glyphs: their LaTeX (opening, closing)
BAR_TEX = {'|': ('\\lvert', '\\rvert'), '\u2016': ('\\lVert', '\\rVert')}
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
    elif group.kind == 'name' and text == 'mod' \
            and group.limits is None:
        text = '\\bmod'
    elif group.kind == 'name' and group.limits:
        text = '\\operatorname*{%s}' % text
    elif group.kind == 'name':
        text = '\\operatorname{%s}' % text
    if group.variant in BOLD_VARIANTS:
        text = '\\boldsymbol{\\%s{%s}}' % (
            VARIANT_TEX[BOLD_VARIANTS[group.variant]], text)
    elif group.variant in VARIANT_TEX:
        text = '\\%s{%s}' % (VARIANT_TEX[group.variant], text)
    if group.limits is False:  # (after \mathbf{...}: else lost)
        text += '\\nolimits'
    if group.mathstyle in MATHSTYLES:
        text = tex_join('\\%sstyle' % group.mathstyle, text)
    return text


def has_command(group):
    """Is a group a command in LaTeX (else: in braces)?"""
    if group.mathstyle in MATHSTYLES:
        return False  # (\displaystyle: up to the closing brace)
    if group.limits is False:
        return True  # (\sum\nolimits: no braces, else no operator)
    return group.kind in ('name', 'text') or group.variant in VARIANT_TEX \
        or group.variant in BOLD_VARIANTS


def char_tex(chars):
    """chars in LaTeX: a large operator, dots or a space as its
    command."""
    if chars in OPS:
        return '\\' + OPS[chars]
    if chars in CHAR_TEX:
        return '\\' + CHAR_TEX[chars]
    return chars


def tex(texel, middle=False):
    """texel (a formula's content) in LaTeX: x_{i}^{2}, x^{a^{b}},
    \\sin x; limits: \\sum\\limits_{k} after an operator, else
    \\overset{a}{x}; prescripts: {}_{a}^{b}x. middle: directly in \\left
    ... \\right, the only place for \\middle."""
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
        elif isinstance(item, Enclose) and item.notation == 'raisebox':
            text = '\\raisebox{%s}{%s}' % (item.lift, raisebox_text(item))
        elif isinstance(item, Enclose):
            text = '\\%s{%s}' % (item.notation, tex(item.childs[1]))
            if text == '\\vphantom{(}':
                text = '\\mathstrut'  # (its definition)
        elif isinstance(item, Kern) and item.command in NEG_SPACES:
            text = '\\' + item.command
        elif isinstance(item, Kern) and item.command == 'hspace':
            text = '\\hspace{%s}' % item.length
        elif isinstance(item, Kern):
            text = '\\%s%s' % (item.command, item.length)
        elif isinstance(item, Delimiter) and item.size == 'auto':
            text = char_tex(item.char)
            if middle:
                text = '\\middle' + delimiter_tex(item.char)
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


def raisebox_text(enclose):
    """The content of \\raisebox{...}{...}: the text of the text group in
    it (else as it is)."""
    found = list(runs(enclose.childs[1]))
    if len(found) == 1 and isinstance(found[0], MathGroup) \
            and found[0].kind == 'text':
        return tex(found[0].childs[1])
    return tex(enclose.childs[1])


def tex_join(a, b):
    """a and b, a space between a command (or \\kern2pt) and a letter
    (\\sin x)."""
    if re.search(r'\\[a-zA-Z]+([-+.\d]+[a-z]{2})?$', a) and b[:1].isalpha():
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
    content = tex(fence.childs[1], fence.size == 'auto')
    if is_modulus(fence) and content.startswith('\\bmod'):  # (no color)
        return '\\pmod{%s}' % content[len('\\bmod'):].lstrip()
    if fence.size == 'normal' and left in BAR_TEX and right in BAR_TEX:
        return tex_join(tex_join(BAR_TEX[left][0], content),
                        BAR_TEX[right][1])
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
    if matrix.kind != 'aligned':  # (all c: '', as in ENVIRONMENTS)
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
    if not names and matrix.kind in CELL_STYLES:
        cells = [cell and tex_join(CELL_STYLES[matrix.kind], cell)
                 for cell in cells]
    rows = [' & '.join(cells[k:k + n]) for k in range(0, len(cells), n)]
    hlines = rules(matrix.hlines, len(rows))
    rows = [HLINES.get(line, '') + row for line, row in zip(hlines, rows)]
    if hlines[-1] in HLINES:  # (under the last row: after a \\)
        rows.append(HLINES[hlines[-1]].strip())
    return '\\begin{%s}%s%s\\end{%s}' % (name, spec, ' \\\\ '.join(rows),
                                          name)


# the style of the cells of a Matrix's kind, written in an array
CELL_STYLES = {'display': '\\displaystyle', 'small': '\\scriptstyle'}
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
        return group_tex(elem)
    if isinstance(elem, DisplayFormula):
        return tex(elem.childs[1])
    return tex(elem)


def math_source(elem):
    """A math element as the source of a Raw TeX: with its $ or $$, its
    number as \\tag (counted: empty)."""
    source = element_tex(elem)
    if not isinstance(elem, DisplayFormula):
        return '$%s$' % source
    if elem.number is not None:
        source += '\\tag{%s}' % elem.number
    return '$$%s$$' % source


def split_math(source):
    """(LaTeX, displayed) of the source of a Raw TeX: without its $, $$,
    \\(...\\) or \\[...\\]; without any it is a formula in the text."""
    source = source.strip()
    for left, right, display in (('$$', '$$', True), ('\\[', '\\]', True),
                                 ('$', '$', False), ('\\(', '\\)', False)):
        if source.startswith(left) and source.endswith(right) \
                and len(source) >= len(left + right):
            return source[len(left):-len(right)], display
    return source, False


# the import
TOKEN = re.compile(r'\\[a-zA-Z]+|\\.|\s+|.', re.S)
TAG = re.compile(r'\\tag\*?\{([^{}]*)\}')
EQNO = re.compile(r'\\l?eqno\s*\(([^()\\]*)\)\s*$')  # (plain TeX's \tag)
VARIANTS = {'\\' + command: variant for variant, command
            in VARIANT_TEX.items()}
VARIANTS.update({'\\bm': 'bold-italic', '\\pmb': 'bold-italic'})
# \boldsymbol{\mathfrak{...}}: the variant in it made bold
BOLD_FORMS = {'normal': 'bold', 'italic': 'bold-italic',
              **{variant: bold for bold, variant in BOLD_VARIANTS.items()}}
STYLES = {'\\%sstyle' % name: name for name in MATHSTYLES}
# plain TeX's fonts (up to the end of the group): their variant
FONTS = {'\\rm': 'normal', '\\bf': 'bold', '\\it': 'italic',
         '\\cal': 'script', '\\sf': 'sans-serif', '\\tt': 'monospace'}
TEXTS = ('\\text', '\\mbox', '\\hbox')  # (written as \text)
NUMBER = set('+-.0123456789')
LAPS = ('\\llap', '\\rlap', '\\clap')  # (written as \mathllap ...)
# plain TeX's fractions, numerator \over denominator: the rule, the
# brackets around
INFIX = {'\\over': (True, ''), '\\atop': (False, ''),
         '\\choose': (False, '()'), '\\brace': (False, '{}'),
         '\\brack': (False, '[]')}
DELIMITERS = {command: char for char, command in DELIMITER_TEX.items()}
XARROW_CHARS = {name: char for char, name in XARROWS.items()}
# \dfrac ...: the mathstyle, a binomial coefficient?
STYLED_FRACTIONS = {'dfrac': ('display', False), 'tfrac': ('text', False),
                    'dbinom': ('display', True), 'tbinom': ('text', True)}
RULES = {'\\hline': '-', '\\hdashline': ':'}  # (in a matrix)
PLAIN_MATRICES = {'\\matrix': 'matrix', '\\pmatrix': 'pmatrix'}
# environments with numbers per row: read as the ones without (a Matrix
# has no numbers per row)
NUMBERED = {'align': 'aligned', 'align*': 'aligned',
            'gather': 'gathered', 'gather*': 'gathered'}
SIZES = ('big', 'Big', 'bigg', 'Bigg')
OPEN_BARS = {left: char for char, (left, _) in BAR_TEX.items()}
CLOSE_BARS = {right: char for char, (_, right) in BAR_TEX.items()}
# what the import knows beyond the commands of math (for the completion
# in a Raw TeX; without plain TeX's forms)
LATEX_NAMES = {'end', 'left', 'right', 'middle', 'limits', 'nolimits', 'not',
               'color', 'textcolor', 'raisebox', 'mathstrut', 'strut', 'hline',
               'hdashline', 'tag', *XARROW_CHARS, *KERNS,
               *(size + side for size in SIZES for side in ('', 'l', 'r'))}
LATEX_NAMES |= {command[1:] for command in DELIMITERS
                if command[1:].isalpha()}
SPECIAL = set('&#%~$')  # (alignment, macros ...: not ours)
RAW = set('&~')  # (in the list: kept as RawIcons)
ATTRIBUTES = ('pos', 'kind', 'variant', 'mathstyle', 'limits')


class Unknown(Exception):
    """LaTeX the import doesn't know."""


def formula(source):
    """The formula (a MathGroup) of source ($...$ without the $), or
    None."""
    try:
        return MathGroup(parse(source))
    except Unknown:
        return None


def display_formula(source):
    """The DisplayFormula of source ($$...$$ without the $$), its \\tag
    (or \\eqno (n), \\leqno (n)) as its number (None: none), or None."""
    tag = TAG.search(source) or EQNO.search(source)
    if re.search(r'\\begin\{(?:align|gather)\*?\}', source):
        tag = None  # (one of a row: see drop_numbering)
    number = None
    if tag:
        number = tag.group(1)
        source = source[:tag.start()] + source[tag.end():]
    try:
        return DisplayFormula(parse(source), number)
    except Unknown:
        return None


def parse(source):
    """The content texel of LaTeX source (None: empty)."""
    tokens = TOKEN.findall(source)[::-1]  # (popped from the end)
    items = parse_list(tokens, (None,))
    return content(items)


def peek(tokens):
    """The next token, spaces skipped; None at the end."""
    while tokens and tokens[-1].isspace():
        tokens.pop()
    if tokens:
        return tokens[-1]
    return None


def take(tokens, expected=None):
    """The next token (expected: it must be that one)."""
    token = peek(tokens)
    if token is None or expected is not None and token != expected:
        raise Unknown(expected)
    return tokens.pop()


def content(items):
    """The texel of items (characters as str), None: none."""
    texels = []
    for item in items:
        if isinstance(item, str) and texels and texels[-1].is_text \
                and not texels[-1].style:  # (not into a colored one)
            texels[-1] = Text(texels[-1].text + item)
        elif isinstance(item, str):
            texels.append(Text(item))
        else:
            texels.append(item)
    if not texels:
        return None
    return grouped(texels)


def count_bases(items):
    """How many atoms items have, indices not counted."""
    count = 0
    for elem in elements(content(items) or NULL_TEXEL):
        if elem.is_text:
            count += len(elem.text)
        elif not is_script(elem):
            count += 1
    return count


def group(items, **attributes):
    """A MathGroup of items; a group alone in them takes the attributes
    itself, its own first (\\mathbf{\\sin} is one group)."""
    if len(items) == 1 and isinstance(items[0], MathGroup) \
            and items[0].pos is None:
        inner = items[0]
        own = {key: getattr(inner, key) for key in ATTRIBUTES}
        attributes = {key: attributes.get(key) if own[key] is None
                      else own[key] for key in ATTRIBUTES}  # (False counts)
        return MathGroup(inner.childs[1], **attributes)
    return MathGroup(content(items), **attributes)


def argument(tokens):
    """The items of a command's argument: {...}, a character or a
    symbol."""
    token = take(tokens)
    if token == '{':
        items = parse_list(tokens, ('}',))
        take(tokens, '}')
        return items
    if token[1:] in SYMBOLS:
        return [SYMBOLS[token[1:]]]
    if token.startswith('\\') or token in SPECIAL or token in '}^_':
        raise Unknown(token)
    return [token]


def raw_argument(tokens):
    """The text of {...} as it is (\\end{...})."""
    take(tokens, '{')
    text = ''
    while tokens and tokens[-1] != '}':
        token = tokens.pop()
        if token.startswith('\\') or token == '{':
            raise Unknown(token)
        text += token
    take(tokens, '}')
    return text


def length_argument(tokens, braced):
    """The length after \\kern ... (braced: in braces, \\hspace{1em});
    None: no length, also glue (\\hskip 1em plus 1fil)."""
    if braced:
        take(tokens, '{')
    text = ''
    while peek(tokens) in NUMBER:
        text += take(tokens)
    text += take(tokens) + take(tokens)  # (the unit)
    if braced:
        take(tokens, '}')
    glue = ''.join(tokens[:-8:-1]).lstrip().startswith(('plus', 'minus'))
    if points(text, 1) is None or glue:
        return None
    return text


def text_argument(tokens):
    """The text of {...} after \\text: characters, dots, spaces, special
    characters (\\%); None (nothing taken): other LaTeX."""
    if peek(tokens) != '{':
        return None
    text, k = '', len(tokens) - 2
    while k >= 0 and tokens[k] != '}':
        token = tokens[k]
        if token == '\\ ':
            token = ' '
        elif token[1:] in DOTS_SPACES:
            token = DOTS_SPACES[token[1:]]
        elif token.startswith('\\') or token in SPECIAL or token == '{':
            return None  # (\text{$x$}: math in it)
        text += token
        k -= 1
    if k < 0:
        return None
    del tokens[k:]
    return text


def delimiter(tokens):
    """The bracket after \\left, \\right, \\bigl ...; '': none."""
    token = take(tokens)
    if token in DELIMITERS:
        return DELIMITERS[token]
    if token[1:] in SYMBOLS:  # (\{, \vert, \uparrow ...)
        return SYMBOLS[token[1:]]
    if token.startswith('\\') or token in '{}':
        raise Unknown(token)
    return token


def environment(tokens):
    """The source of \\begin{..} ... \\end{..} (\\begin taken)."""
    source, depth = '\\begin', 1
    while depth:
        if not tokens:
            raise Unknown('\\end')
        token = tokens.pop()
        depth += {'\\begin': 1, '\\end': -1}.get(token, 0)
        source += token
    return source + '{%s}' % raw_argument(tokens)


def colored(items, color):
    """The texel of items (not none), its characters in color
    (\\textcolor)."""
    texel = content(items)
    return grouped(set_properties(texel, 0, length(texel),
                                  {'color': color}))


def negated(token):
    """The character of token (a symbol's) struck through, as one
    character (\\not\\equiv: ≢), else None."""
    char = token
    if token and token[1:] in SYMBOLS:
        char = SYMBOLS[token[1:]]
    if not char or len(char) != 1:
        return None
    struck = unicodedata.normalize('NFC', char + '\u0338')
    if len(struck) == 1:
        return struck
    return None


def skip_row_space(tokens):
    """Drop [2pt] directly after \\\\ (a Matrix has no space between
    rows); other brackets are content."""
    found = re.match(r'\[([^\[\]]*)\]', ''.join(tokens[:-12:-1]))
    if found and points(found.group(1).strip(), 1) is not None:
        while tokens.pop() != ']':
            pass


def drop_numbering(tokens):
    """Drop \\notag and \\nonumber up to the environment's \\end: a Matrix
    has no numbers per row (Markdown readers show none either); with a
    \\tag or \\label in it, Unknown (it stays as it is)."""
    k, depth = len(tokens), 0
    while k:
        k -= 1
        token = tokens[k]
        if token in ('\\tag', '\\label'):
            raise Unknown(token)
        if token == '\\begin':
            depth += 1
        elif token == '\\end':
            if not depth:
                break
            depth -= 1
    tokens[k:] = [token for token in tokens[k:]
                  if token not in ('\\notag', '\\nonumber')]


def matrix(token, tokens):
    """The Matrix (in its brackets a Fence) of \\begin{name} ...
    \\end{name} (token \\begin, taken) or plain TeX's \\matrix{...},
    \\pmatrix{...}."""
    if token in PLAIN_MATRICES:
        name, end = PLAIN_MATRICES[token], '}'
        take(tokens, '{')
    else:
        name, end = raw_argument(tokens), '\\end'
    vlines = ' '
    if name == 'array':  # {l|c:r}: alignments, lines between them
        kind, align, brackets = 'matrix', '', None
        for char in raw_argument(tokens):
            if char in 'lcr':
                align, vlines = align + char, vlines + ' '
            elif char in '|:':
                vlines = vlines[:-1] + char
            else:
                raise Unknown(char)
        if not align:
            raise Unknown(name)
    elif name in ENVIRONMENTS:
        kind, align, brackets = ENVIRONMENTS[name]
    elif name in NUMBERED:
        kind, align, brackets = ENVIRONMENTS[NUMBERED[name]]
        drop_numbering(tokens)
    else:
        raise Unknown(name)
    rows, row, hlines = [], [], ''
    while True:  # cells up to &, rows up to \\ (plain TeX: \cr)
        if not row:  # (a line over the row: \hline, \hdashline)
            line = ' '
            while peek(tokens) in RULES:
                line = RULES[take(tokens)]
            hlines += line
        row.append(content(parse_list(tokens, ('&', '\\\\', '\\cr', end))))
        token = take(tokens)
        if token == '\\\\':
            skip_row_space(tokens)
        if token != '&':
            rows.append(row)
            row = []
        if token == end:
            break
    if len(rows) > 1 and rows[-1] == [None]:  # (after a last \\)
        rows.pop()
    if end == '\\end' and raw_argument(tokens) != name:
        raise Unknown(name)
    n = max(len(row) for row in rows)
    vlines, hlines = vlines.strip() and vlines, hlines.strip() and hlines
    texel = Matrix([cell for row in rows
                    for cell in row + [None] * (n - len(row))],
                   n, align, kind, vlines, hlines)
    if brackets:
        texel = Fence(texel, *brackets)
    return texel


def parse_list(tokens, ends, spaces=False):
    """The items (texels, characters as str) up to one of ends (not
    taken; None: the end of tokens); spaces: kept (text in \\hbox{...})."""
    items = []
    columns = []  # prescripts waiting for their base, a list each
    limits = False  # after \limits: ^ and _ are over and under
    after_script = False  # {} after an index: more indices of its base
    after_raw = False  # {...} after a RawIcon: maybe its argument

    def add(item):  # a base, its waiting prescripts after it
        nonlocal limits, after_script, after_raw
        items.append(item)
        for column in reversed(columns):  # (the leftmost the last)
            items.extend(column)
        columns.clear()
        limits = after_script = False
        after_raw = isinstance(item, RawIcon)

    def script(token, pre=False):
        pos = {'^': 'sup', '_': 'sub'}[token]
        if pre:
            pos = 'pre' + pos
        elif limits:
            pos = {'sup': 'over', 'sub': 'under'}[pos]
        return group(argument(tokens), pos=pos)

    while True:
        if spaces and tokens and tokens[-1].isspace():
            tokens.pop()
            items.append(' ')
            continue
        if peek(tokens) in ends:
            break
        token = take(tokens)
        if token in ('^', '_'):
            items.append(script(token))
            after_script = True
        elif token == '{':
            inner = parse_list(tokens, ('}',), spaces or after_raw)
            take(tokens, '}')
            alone = len(inner) == 1 and isinstance(inner[0], MathGroup)
            if after_raw and alone and inner[0].mathstyle:
                add(inner[0])  # (its export writes the braces)
            elif after_raw:  # (as it is: \foo{\mathbf{a}} stays)
                add(MathGroup(content(inner)))
            elif len(inner) == 1 and isinstance(inner[0], (Fraction, Fence)):
                add(inner[0])  # ({a \over b}: the braces its syntax)
            elif inner or peek(tokens) not in ('^', '_'):
                add(group(inner))
            elif not after_script:  # {}_{a}^{b}x: prescripts of x
                column = []
                while peek(tokens) in ('^', '_'):
                    column.append(script(take(tokens), pre=True))
                columns.append(column)
            # (else x_{a}{}_{b}: another index of x)
        elif token == '\\limits':
            limits = True
        elif token == '\\nolimits' and items and not is_script(items[-1]):
            base = items[-1]  # (a character: in a group of its own)
            if not isinstance(base, MathGroup):
                base = items[-1] = MathGroup(content([base]))
            base.limits = False
        elif token in STYLES:  # up to the end of the group (or \over)
            rest = parse_list(tokens, ends + tuple(INFIX), spaces)
            add(group(rest, mathstyle=STYLES[token]))
        elif token in FONTS:  # (the same)
            rest = parse_list(tokens, ends + tuple(INFIX), spaces)
            add(group(rest, variant=FONTS[token]))
        elif token in ('\\color', '\\textcolor'):  # (\color: the same)
            color = raw_argument(tokens)
            if token == '\\color':
                inner = parse_list(tokens, ends + tuple(INFIX), spaces)
            else:
                inner = argument(tokens)
            if inner:
                add(colored(inner, color))
        elif token == '\\frac':
            add(Fraction(content(argument(tokens)),
                         content(argument(tokens))))
        elif token[1:] in STYLED_FRACTIONS:  # \dfrac ...: a group's style
            mathstyle, binom = STYLED_FRACTIONS[token[1:]]
            fraction = Fraction(content(argument(tokens)),
                                content(argument(tokens)), not binom)
            if binom:
                fraction = Fence(fraction)
            add(MathGroup(fraction, mathstyle=mathstyle))
        elif token == '\\binom':
            add(Fence(Fraction(content(argument(tokens)),
                               content(argument(tokens)), False)))
        elif token == '\\not' and negated(peek(tokens)):
            add(negated(take(tokens)))
        elif token in INFIX:  # (all before it the numerator)
            for column in reversed(columns):
                items.extend(column)
            columns.clear()
            numerator = content(items)
            items.clear()
            bar, brackets = INFIX[token]
            fraction = Fraction(numerator,
                                content(parse_list(tokens, ends, spaces)),
                                bar)
            if brackets:
                fraction = Fence(fraction, *brackets)
            add(fraction)
        elif token == '\\root':  # (plain TeX: \root n \of x)
            degree = content(parse_list(tokens, ('\\of',) + ends))
            take(tokens, '\\of')
            add(Root(content(argument(tokens)), degree))
        elif token == '\\sqrt':
            degree = None
            if peek(tokens) == '[':
                take(tokens)
                degree = content(parse_list(tokens, (']',)))
                take(tokens, ']')
            add(Root(content(argument(tokens)), degree))
        elif token in ('\\overset', '\\underset'):
            limit, base = argument(tokens), argument(tokens)
            if count_bases(base) > 1:  # (over all of them)
                base = [MathGroup(content(base))]
            if base:  # (waiting prescripts: before its limits)
                k = 0
                while k < len(base) and not (is_script(base[k]) and
                                             base[k].pos in ('over', 'under')):
                    k += 1
                for column in columns:
                    base[k:k] = column
                columns.clear()
            items.extend(base)
            items.append(group(limit, pos=token[1:-3]))
            limits = after_script = after_raw = False
        elif token == '\\left':
            left = delimiter(tokens)
            inner = parse_list(tokens, ('\\right',))
            take(tokens)
            add(Fence(content(inner), left, delimiter(tokens)))
        elif token == '\\middle':
            add(Delimiter(delimiter(tokens), 'auto'))
        elif token[1:] in SIZES or token[1:-1] in SIZES \
                and token[-1] in 'lrm':
            size = token[1:].rstrip('lrm')
            side, char = token[len(size) + 1:], delimiter(tokens)
            closing = '\\%sr' % size
            inner = []  # (\bigl( without \bigr: alone, its content after)
            if side == 'l':
                inner = parse_list(tokens, (closing,) + ends)
            if side == 'l' and peek(tokens) == closing:
                take(tokens)
                add(Fence(content(inner), char, delimiter(tokens), size))
            else:
                add(Delimiter(char, size, side))
                items.extend(inner)
        elif token in OPEN_BARS:  # \lvert -x\rvert: -x a sign, as (-x)
            inner = parse_list(tokens, tuple(CLOSE_BARS) + ends)
            if peek(tokens) in CLOSE_BARS:
                right = CLOSE_BARS[take(tokens)]
                add(Fence(content(inner), OPEN_BARS[token], right, 'normal'))
            else:
                add(OPEN_BARS[token])
                items.extend(inner)
        elif token[1:] in XARROW_CHARS:  # \xrightarrow[under]{over}
            under = []
            if peek(tokens) == '[':
                take(tokens)
                under = parse_list(tokens, (']',))
                take(tokens, ']')
            over = argument(tokens)
            add(XARROW_CHARS[token[1:]])
            for label, pos in ((over, 'over'), (under, 'under')):
                if label:
                    items.append(group(label, pos=pos))
        elif token == '\\smash' and peek(tokens) == '[':  # \smash[t]
            name = 'smash' + take(tokens) + take(tokens) + take(tokens, ']')
            if name not in ENCLOSURES:
                raise Unknown(name)
            add(Enclose(content(argument(tokens)), name))
        elif token[1:] in NEG_SPACES:  # \!
            add(Kern(NEG_SPACES[token[1:]], token[1:]))
        elif token[1:] in KERNS:  # \kern-3mu, \hspace{1em}; else as it is
            saved = tokens[:]
            try:
                length = length_argument(tokens, token == '\\hspace')
            except Unknown:
                length = None
            if length is None:
                tokens[:] = saved
                add(RawIcon(token, 'tex'))
            else:
                add(Kern(length, token[1:]))
        elif token in ('\\mathstrut', '\\strut'):  # (\vphantom{(}; \strut
            # is a little taller, written back as \mathstrut)
            add(Enclose(Text('('), 'vphantom'))
        elif token[1:] in ENCLOSURES:  # \boxed, \cancel ...
            add(Enclose(content(argument(tokens)), token[1:]))
        elif token == '\\raisebox':  # (text in it; else as it is)
            saved = tokens[:]
            try:
                lift, text = raw_argument(tokens), text_argument(tokens)
            except Unknown:  # (\height ...)
                lift = text = None
            if text is None or points(lift, 1) is None:
                tokens[:] = saved
                add(RawIcon(token, 'tex'))
            else:
                add(Enclose(content([MathGroup(Text(text), kind='text')]),
                            'raisebox', lift.strip()))
        elif token in LAPS:  # (text in it, as \text)
            text = text_argument(tokens)
            if text is None:  # (math in it)
                inner = argument(tokens)
            else:
                inner = [MathGroup(Text(text), kind='text')]
            add(Enclose(content(inner), 'math' + token[1:]))
        elif token[1:] in ACCENTS:
            add(Accent(content(argument(tokens)), *ACCENTS[token[1:]]))
        elif token in TEXTS:
            text = text_argument(tokens)
            if text is None:  # (other LaTeX in it: kept)
                add(RawIcon(token, 'tex'))
            else:
                add(MathGroup(Text(text), kind='text'))
        elif token == '\\operatorname':
            star = peek(tokens) == '*'  # (limits like \\lim)
            if star:
                take(tokens)
            add(group(argument(tokens), kind='name', limits=star or None))
        elif token == '\\bmod':
            add(MathGroup(Text('mod'), kind='name'))
        elif token == '\\pmod':  # (mod n)
            inner = [MathGroup(Text('mod'), kind='name')] + argument(tokens)
            add(Fence(content(inner), size='normal'))
        elif token[1:] in NAMES:
            add(MathGroup(Text(token[1:]), kind='name'))
        elif token in VARIANTS:
            arg = argument(tokens)
            inner = arg[0] if len(arg) == 1 else None
            if VARIANTS[token] == 'bold-italic' \
                    and isinstance(inner, MathGroup) \
                    and inner.variant in BOLD_FORMS:  # \bm{\mathfrak{A}}
                inner.variant = BOLD_FORMS[inner.variant]
            add(group(arg, variant=VARIANTS[token]))
        elif token[1:] in SYMBOLS:
            add(SYMBOLS[token[1:]])
        elif token in DELIMITERS and token != '.':  # \{, \langle ...
            add(DELIMITERS[token])
        elif token == '\\begin' or token in PLAIN_MATRICES:
            saved = tokens[:]
            try:
                add(matrix(token, tokens))
            except Unknown:  # (as it is)
                tokens[:] = saved
                if token == '\\begin':
                    token = environment(tokens)
                add(RawIcon(token, 'tex'))
        elif token.startswith('\\') or token in RAW:
            add(RawIcon(token, 'tex'))
        elif token in SPECIAL or token == '}':
            raise Unknown(token)
        else:
            add(token)
    for column in reversed(columns):  # (no base after them)
        items.extend(column)
    return items
