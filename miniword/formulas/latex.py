"""
LaTeX to formulas, for Markdown's $...$ and $$...$$: what the export
writes (formula.tex) and the symbols Tab completes (symbols.SYMBOLS).
Other commands, environments, & and ~ become RawIcons (their source; the
braces after a command stay groups), so the export writes them back.
Anything else gives None: the source stays text.
"""

import re
import unicodedata
from ..textmodel.texeltree import Text, grouped, length
from ..textmodel.styles import set_properties
from .formula import MathGroup, Fraction, Root, Fence, Accent, \
    Enclose, ENCLOSURES, Delimiter, Matrix, DisplayFormula, NAMES, \
    VARIANT_TEX, BOLD_VARIANTS, MATHSTYLES, DELIMITER_TEX, ACCENTS, \
    ENVIRONMENTS, XARROWS, is_script, points, Kern, NEG_SPACES, KERNS
from .symbols import SYMBOLS, DOTS_SPACES
from ..mdelements.raw import RawIcon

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
SIZES = ('big', 'Big', 'bigg', 'Bigg')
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
        if token[1:] in DOTS_SPACES:
            token = DOTS_SPACES[token[1:]]
        elif token == '\\ ':
            token = ' '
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
            limit = argument(tokens)
            items.extend(argument(tokens))  # (its base and indices)
            items.append(group(limit, pos=token[1:-3]))
        elif token == '\\left':
            left = delimiter(tokens)
            inner = parse_list(tokens, ('\\right',))
            take(tokens)
            add(Fence(content(inner), left, delimiter(tokens)))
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
        elif token == '\\mathstrut':  # (LaTeX: \vphantom{(})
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
