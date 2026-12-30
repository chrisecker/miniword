"""
The table of all the Math panel offers (develnotes/math_gui_concept.md):
sections (title, kind, tiles), a tile (LaTeX, name, words to find it by).
The LaTeX is inserted by the import (commands.insert_tile) and drawn by
the formula layout (tilegrid.py; some as another LaTeX: picture), so a new
element needs a line here, no icon. Kinds: 'wide' (elements), 'small'
(characters), 'name', 'word' (the tiles' names, long ones: no pictures).
"""

import re
import unicodedata
from ..ui.charpanel import ENTRIES
from .symbols import GREEK, RELATIONS, ARROWS, BINARY, OTHERS, \
    DELIMITER_SYMBOLS

# what characters look like on the keyboard, beside those the Characters
# panel knows (ENTRIES)
LOOKS = {'\u2192': '->', '\u2190': '<-', '\u2194': '<->',
         '\u21d2': '=>', '\u21d4': '<=>', '\u21a6': '|->',
         '\u2264': '<=', '\u2265': '>=', '\u2260': '!= /= =/',
         '\u2248': '~= ~~', '\u2261': '== ===', '\u223c': '~',
         '\u226a': '<<', '\u226b': '>>', '\u00b1': '+-',
         '\u2213': '-+', '\u00d7': '* x', '\u22c5': '*',
         '\u2026': '...', '\u22ef': '...', '\u2225': '||',
         '\u2227': '/\\', '\u2228': '\\/', '\u221e': 'oo'}


def char_name(char):
    """A character's name: "Alpha", "Capital gamma", "Less-than or equal
    to"."""
    name = unicodedata.name(char, '').lower()
    name = name.replace('greek small letter ', '')
    return name.replace('greek capital letter ', 'capital ').capitalize()


def chars(table):
    """The tiles of a table of symbols ({name: character}), each
    character once."""
    tiles = {}
    for name, char in table.items():
        _, look, words = ENTRIES.get(char, ('', '', ''))
        tiles.setdefault(char, ('\\' + name, char_name(char), ' '.join(
            (name, LOOKS.get(char, ''), look, words))))
    return list(tiles.values())


def commands(pattern, words, *entries):
    """Tiles of (command, name, words), their LaTeX by pattern; words:
    for all of them."""
    return [(pattern % command, name, words + ' ' + more)
            for command, name, more in entries]


def environments(cells, *entries):
    return [('\\begin{%s}%s\\end{%s}' % (name, cells, name), title,
             'matrix ' + words) for name, title, words in entries]


def names(words, text):
    return [('\\' + name, name, words) for name in text.split()]


FRACTIONS = "Fractions", 'wide', [
    (r'\frac{}{}', "Fraction", 'over divide'),
    (r'\dfrac{}{}', "Large fraction", 'display'),
    (r'\tfrac{}{}', "Small fraction", 'text'),
    (r'\binom{}{}', "Binomial coefficient", 'choose brackets'),
    (r'{\atop}', "Stack (no bar)", 'atop over')]
ROOTS = "Roots", 'wide', [
    (r'\sqrt{}', "Square root", 'radical'),
    (r'\sqrt[3]{}', "Cube root", 'radical'),
    (r'\sqrt[{}]{}', "Root with degree", 'nth radical')]
INDICES = "Indices", 'wide', [  # (x: the base, only in the picture)
    (r'x^{}', "Superscript", 'power exponent index'),
    (r'x_{}', "Subscript", 'index'),
    (r'x_{}^{}', "Sub- and superscript", 'index'),
    (r'x^{′}', "Prime", 'derivative index'),
    (r'{}^{}x', "Presuperscript", 'index isotope'),
    (r'{}_{}x', "Presubscript", 'index isotope'),
    (r'{}_{}^{}x', "Both before", 'index isotope'),
    (r'\overset{}{x}', "Over", 'limit stack'),
    (r'\underset{}{x}', "Under", 'limit stack')]
SUMS = "Sums and products", 'wide', commands(
    r'\%s_{}^{}', 'operator limits',
    ('sum', "Sum", 'sigma'), ('prod', "Product", 'pi'),
    ('coprod', "Coproduct", ''))
INTEGRALS = "Integrals", 'wide', commands(
    r'\%s_{}^{}', 'operator limits',
    ('int', "Integral", ''), ('iint', "Double integral", ''),
    ('iiint', "Triple integral", 'volume'),
    ('oint', "Contour integral", 'closed line'))
OPERATORS = "Others", 'wide', commands(
    r'\%s_{}^{}', 'large operator limits',
    ('bigcup', "Union", 'set'), ('bigcap', "Intersection", 'set'),
    ('bigvee', "Or", 'logic'), ('bigwedge', "And", 'logic'),
    ('bigoplus', "Direct sum", ''), ('bigotimes', "Tensor product", ''))
BRACKETS = "Brackets", 'wide', [
    (r'\left(\right)', "Parentheses", 'round brackets'),
    (r'\left[\right]', "Square brackets", ''),
    (r'\left\{\right\}', "Braces", 'curly set brackets'),
    (r'\left\langle\right\rangle', "Angle brackets", 'mean'),
    (r'\left|\right|', "Absolute value", 'bars norm brackets'),
    (r'\left\|\right\|', "Norm", 'double bars brackets'),
    (r'\left\lfloor\right\rfloor', "Floor", 'round down brackets'),
    (r'\left\lceil\right\rceil', "Ceiling", 'round up brackets'),
    (r'\left\{\right.', "Left brace", 'system bracket'),
    (r'\left.\right\}', "Right brace", 'bracket'),
    (r'\left.\right|', "Evaluated at", 'bar bracket')]
SINGLE_BRACKETS = "Brackets", 'wide', [
    (r'\big(', "Single bracket", 'fixed delimiter'),
    (r'\bigm|', "Separator", 'mid such that delimiter'),
    (r'\big/', "Large slash", 'quotient delimiter'),
    (r'\left({}\middle|{}\right)', "Brackets with a middle bar",
     'conditional such that bra ket')]
MATRICES = "Matrices", 'wide', environments(
    r'&\\&', ('matrix', "Matrix", 'table'),
    ('pmatrix', "Matrix in parentheses", ''),
    ('bmatrix', "Matrix in square brackets", ''),
    ('Bmatrix', "Matrix in braces", ''), ('vmatrix', "Determinant", ''),
    ('Vmatrix', "Matrix in double bars", 'norm'),
    ('smallmatrix', "Small matrix", 'inline text'),
    ('cases', "Cases", 'piecewise brace'),
    ('rcases', "Cases, brace right", 'piecewise'),
    ('dcases', "Large cases", 'piecewise display'),
    ('drcases', "Large cases, brace right", 'piecewise display')) + [
    (r'\begin{array}{c|c}&\\\hline&\end{array}', "Matrix with lines",
     'array table rules')] + environments(
    r'&=\\&=', ('aligned', "Aligned equations", 'align lines')) \
    + environments(r'{}\\{}', ('gathered', "Centred lines", 'gather'))
ACCENTS = None, 'wide', commands(
    r'\%s{}', 'accent', ('hat', "Hat", 'circumflex'), ('bar', "Bar", 'mean'),
    ('vec', "Vector", 'arrow'), ('dot', "Dot", 'derivative'),
    ('ddot', "Two dots", 'derivative'), ('tilde', "Tilde", ''),
    ('check', "Check", 'caron'), ('breve', "Breve", ''),
    ('acute', "Acute", ''), ('grave', "Grave", ''),
    ('mathring', "Ring", ''))
WIDE_ACCENTS = "As wide as the content", 'wide', commands(
    r'\%s{}', 'accent wide', ('overline', "Line over", 'conjugate'),
    ('underline', "Line under", ''), ('widehat', "Wide hat", ''),
    ('widetilde', "Wide tilde", ''), ('widecheck', "Wide check", ''),
    ('overrightarrow', "Arrow over", 'vector'),
    ('overleftarrow', "Left arrow over", ''),
    ('overleftrightarrow', "Double arrow over", ''),
    ('underrightarrow', "Arrow under", ''),
    ('underleftarrow', "Left arrow under", ''),
    ('underleftrightarrow', "Double arrow under", ''),
    ('overbrace', "Brace over", ''), ('underbrace', "Brace under", ''))
LABELLED_BRACES = "Braces with a label", 'wide', [
    (r'\overbrace{}^{}', "Brace over with a label", 'accent'),
    (r'\underbrace{}_{}', "Brace under with a label", 'accent')]
FUNCTIONS = "Function", 'name', names(
    'function', 'sin cos tan cot sec csc arcsin arccos arctan sinh cosh '
    'tanh coth exp log ln lg ker dim deg hom arg') + names(
    'function limit', 'lim max min sup inf liminf limsup det gcd Pr')
MODULO = "Modulo", 'name', [(r'\bmod', "mod", 'modulo remainder'),
                            (r'\pmod{}', "(mod n)", 'modulo congruent')]
TEXTS = "Own name or text", 'word', [
    (r'\operatorname{}', "Own function name", 'upright operator'),
    (r'\operatorname*{}', "Own name with limits", 'operator'),
    (r'\text{}', "Text", 'words upright')]
LETTERS = "Letters", 'wide', [
    (r'\mathrm{}', "Upright", 'roman normal letters'),
    (r'\mathit{}', "Italic", 'letters'),
    (r'\mathbf{}', "Bold", 'letters vector'),
    (r'\boldsymbol{}', "Bold italic", 'letters vector'),
    (r'\mathbb{}', "Double-struck", 'blackboard letters sets'),
    (r'\mathcal{}', "Script", 'calligraphic letters'),
    (r'\mathscr{}', "Roundhand", 'script letters'),
    (r'\mathfrak{}', "Fraktur", 'letters'),
    (r'\mathsf{}', "Sans-serif", 'letters'),
    (r'\mathsfit{}', "Sans-serif italic", 'letters'),
    (r'\mathtt{}', "Monospace", 'typewriter letters'),
    (r'\boldsymbol{\mathcal{}}', "Bold script", 'letters'),
    (r'\boldsymbol{\mathscr{}}', "Bold roundhand", 'letters'),
    (r'\boldsymbol{\mathfrak{}}', "Bold fraktur", 'letters'),
    (r'\boldsymbol{\mathsf{}}', "Bold sans-serif", 'letters'),
    (r'\boldsymbol{\mathsfit{}}', "Bold sans-serif italic", 'letters')]
SIZES = "Size", 'word', [
    (r'{\displaystyle }', "Display size", 'style large'),
    (r'{\textstyle }', "Text size", 'style'),
    (r'{\scriptstyle }', "Index size", 'style small'),
    (r'{\scriptscriptstyle }', "Small index size", 'style')]
FRAMES = "Frame", 'wide', [
    (r'\boxed{}', "Frame", 'box border'),
    (r'\cancel{}', "Strike out", 'cancel'),
    (r'\bcancel{}', "Strike out, falling", 'cancel'),
    (r'\xcancel{}', "Cross out", 'cancel')]
SPACES = "Space", 'word', [
    (r'\,', "Thin space", 'gap'), (r'\:', "Medium space", 'gap'),
    (r'\;', "Thick space", 'gap'), (r'\ ', "Word space", 'gap blank'),
    (r'\quad', "Quad", 'space gap em'),
    (r'\!', "Negative thin", 'space closer'),
    (r'\negmedspace', "Negative medium", 'space closer'),
    (r'\negthickspace', "Negative thick", 'space closer'),
    (r'\hspace{1em}', "Any width", 'space kern')]
# (two characters: none of the tiles a space can become)
ALL_SPACES = "Space", 'word', SPACES[2] + [
    (r'\qquad', "Two quads", 'space gap')]
INVISIBLE = "Invisible", 'word', [
    (r'\phantom{}', "Phantom", 'invisible space'),
    (r'\hphantom{}', "Phantom, width", 'invisible'),
    (r'\vphantom{}', "Phantom, height", 'invisible strut'),
    (r'\smash{}', "No height", 'smash'),
    (r'\smash[t]{}', "No height above", 'smash'),
    (r'\smash[b]{}', "No depth", 'smash'),
    (r'\mathllap{}', "Overlap left", 'lap'),
    (r'\mathrlap{}', "Overlap right", 'lap'),
    (r'\mathclap{}', "Overlap both", 'lap')]
ALL_INVISIBLE = "Invisible", 'word', INVISIBLE[2] + [
    (r'\raisebox{0.5em}{}', "Raised text", 'lift')]
SMALL_GREEK = "Small", 'small', chars(
    {name: char for name, char in GREEK.items() if name[0].islower()})
CAPITAL_GREEK = "Capital", 'small', chars(
    {name: char for name, char in GREEK.items() if name[0].isupper()})
RELATION_CHARS = "Relations", 'small', chars(RELATIONS)
BINARY_CHARS = "Operators", 'small', chars(BINARY)
ARROW_CHARS = "Arrows", 'small', chars(ARROWS)
LABELLED_ARROWS = "Arrow", 'wide', commands(
    r'\%s{}', 'label long', ('xrightarrow', "Arrow right", ''),
    ('xleftarrow', "Arrow left", ''),
    ('xleftrightarrow', "Arrow both ways", ''),
    ('xRightarrow', "Double arrow right", ''),
    ('xLeftarrow', "Double arrow left", ''),
    ('xLeftrightarrow', "Double arrow both ways", ''),
    ('xmapsto', "Maps to", 'arrow'),
    ('xhookrightarrow', "Hook arrow right", ''),
    ('xhookleftarrow', "Hook arrow left", ''),
    ('xrightharpoonup', "Harpoon right", 'arrow'),
    ('xleftharpoondown', "Harpoon left", 'arrow'))
OTHER_CHARS = "Others", 'small', chars(OTHERS)
DOTS = "Dots", 'small', chars({'ldots': '…', 'cdots': '⋯', 'vdots': '⋮',
                               'ddots': '⋱'})
BRACKET_PARTS = "Bracket parts", 'small', chars(DELIMITER_SYMBOLS)

SECTIONS = [FRACTIONS, ROOTS, INDICES, SUMS, INTEGRALS, OPERATORS, BRACKETS,
            SINGLE_BRACKETS, MATRICES, ACCENTS, WIDE_ACCENTS,
            LABELLED_BRACES, FUNCTIONS, MODULO, TEXTS, LETTERS, SIZES,
            FRAMES, ALL_SPACES, ALL_INVISIBLE, SMALL_GREEK, CAPITAL_GREEK,
            RELATION_CHARS, BINARY_CHARS, ARROW_CHARS, LABELLED_ARROWS,
            OTHER_CHARS, DOTS, BRACKET_PARTS]

# no elements: an element's setting to the default letters, a matrix
# without brackets
DEFAULT = 'default', "Default", ''
NO_BRACKETS = 'none', "No brackets", ''

# the pictures of what is invisible: a space between two bars; extents
# kept (arrows) or dropped (struck out); ...
PICTURES = {latex: '|%s|' % latex for latex, _, _ in ALL_SPACES[2]}
PICTURES.update({
    'symbols': r'\alpha\leq', 'more': r'\cdots',  # (panel.py's buttons)
    DEFAULT[0]: 'x1', NO_BRACKETS[0]: r'\begin{matrix}&\\&\end{matrix}',
    r'\phantom{}': r'\leftrightarrow\updownarrow',
    r'\hphantom{}': r'\leftrightarrow', r'\vphantom{}': r'\updownarrow',
    r'\smash{}': r'\cancel{\updownarrow}',
    r'\smash[t]{}': r'\cancel{\uparrow}',
    r'\smash[b]{}': r'\cancel{\downarrow}',
    r'\mathllap{}': r'\leftarrow|', r'\mathrlap{}': r'|\rightarrow',
    r'\mathclap{}': r'\leftarrow|\rightarrow',
    r'\raisebox{0.5em}{}': r'\uparrow\text{a}'})
# ... and of the sections whose empty places would say nothing: what is
# in them
CONTENTS = ((ACCENTS, 'a'), (WIDE_ACCENTS, 'ab'), (LETTERS, 'Ab'),
            (FRAMES, 'a'), (LABELLED_ARROWS, 'f'), (TEXTS, 'Ab'))
for (_, _, tiles), content in CONTENTS:
    PICTURES.update((latex, latex.replace('{}', '{%s}' % content))
                    for latex, _, _ in tiles)
for _, _, tiles in (SUMS, INTEGRALS, OPERATORS):  # (without limits)
    PICTURES.update((latex, latex[:-len('_{}^{}')]) for latex, _, _ in tiles)


def picture(latex):
    """The LaTeX drawn for a tile."""
    return PICTURES.get(latex, latex)


def command(latex):
    """A tile's LaTeX as shown: the command without its empty places."""
    found = re.match(r'\\begin\{\w+\}', latex)
    if found:
        return found.group(0)
    if latex.startswith('{') and latex.endswith('}'):
        latex = latex[1:-1]  # ({\displaystyle }, {\atop})
    latex = latex.replace('{}', '').strip()
    if latex.startswith('\\'):
        latex = latex.rstrip('_^')
    return latex


def rank(query, tile, kind):
    """How well tile matches query (lower case), 0 the best; None: not
    at all. Plain characters go before elements with the same word."""
    latex, name, words = tile
    name = name.lower()
    if not query.isalnum():  # (what it looks like; \vec, \left\{)
        if query in words.split():
            return 0
        if query in latex.lower():
            return 1
        return None
    first = command(latex).lstrip('\\').lower()
    if query in (first, name):
        return 0
    if len(query) == 1:  # (too much contains it)
        return None
    if kind == 'small' and query in name.split():
        return 1
    if first.startswith(query) or name.startswith(query):
        return 2
    if any(word.startswith(query) for word in (name + ' ' + words).split()):
        return 3
    return None


def search(query):
    """The tiles matching query - a name, a word, LaTeX, or what a
    character looks like on the keyboard (->) -, the best first: [(tile,
    kind)]."""
    query = query.strip().lower()
    if not query:
        return []
    found = []
    for section in SECTIONS:
        _, kind, tiles = section
        for tile in tiles:
            value = rank(query, tile, kind)
            if value is not None:
                # (rarely meant)
                found.append((value, section is BRACKET_PARTS, tile, kind))
    found.sort(key=lambda entry: entry[:2])
    return [(tile, kind) for _, _, tile, kind in found]


def test_00():
    "the table offers every element the model and the import know: "
    "accents, enclosures, operators, arrows, environments, variants, "
    "styles, positions, names, characters; each tile's LaTeX and picture "
    "are read, without a rest of raw LaTeX"
    from .latex import formula, NAMES, VARIANT_TEX, BOLD_VARIANTS
    from .chars import OPS, XARROWS
    from .symbols import SYMBOLS, CHAR_TEX
    from . import texels
    from ..mdelements.raw import RawIcon

    def walk(texel):
        yield texel
        for child in getattr(texel, 'childs', ()):
            yield from walk(child)
    made, text = [], ''
    tiles = [tile for _, _, tiles in SECTIONS for tile in tiles]
    assert len({latex for latex, _, _ in tiles}) == len(tiles)
    for latex, _, _ in tiles:
        for source in (latex, picture(latex)):
            found = list(walk(formula(source)))
            assert not any(isinstance(t, RawIcon) for t in found), source
        found = list(walk(formula(latex)))
        made += found
        text += ''.join(t.text for t in found if t.is_text)

    def values(cls, key):
        return {getattr(t, key) for t in made if isinstance(t, cls)}
    accents = {(t.char, t.side) for t in made
               if isinstance(t, texels.Accent)}
    assert accents == set(texels.ACCENTS.values())
    assert values(texels.Enclose, 'notation') \
        == {*texels.ENCLOSURES, 'raisebox'}
    assert {*VARIANT_TEX, *BOLD_VARIANTS} \
        <= values(texels.MathGroup, 'variant')
    assert set(texels.MATHSTYLES) <= values(texels.MathGroup, 'mathstyle')
    assert set(texels.POSITIONS) <= values(texels.MathGroup, 'pos')
    latex = {latex for latex, _, _ in tiles}
    assert {'\\' + name for name in NAMES} <= latex
    assert {command(source) for source in latex} >= {
        '\\begin{%s}' % name for name in texels.ENVIRONMENTS
        if name != 'split'}  # (written as aligned)
    for char in {*OPS, *XARROWS, *SYMBOLS.values()}:
        # (typed: \ { } % # & $ _)
        assert char in text or CHAR_TEX.get(char) == char \
            or char == '\\', char


def test_01():
    "search: names, words, LaTeX, what a character looks like; plain "
    "characters first"
    def found(query):
        return [tile[0] for tile, _ in search(query)]
    assert found('vec')[0] == found('\\vec')[0] == '\\vec{}'
    assert found('less')[0] == found('<=')[0] == '\\leq'
    assert found('->') == ['\\to']
    assert found('arrow')[0] == '\\to' and '\\xrightarrow{}' in found('arrow')
    assert found('integral')[0] == '\\int_{}^{}'
    assert found('nonsense') == found(' ') == []
    assert command('\\frac{}{}') == '\\frac'
    assert command('\\sum_{}^{}') == '\\sum'
