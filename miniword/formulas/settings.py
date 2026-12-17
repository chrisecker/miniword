"""
The settings of the math element at the cursor, for the Math panel: what
it is and the tiles it can become (develnotes/math_gui_concept.md). Large
operators, labelled arrows and spaces are characters in the model; they
are found at the cursor here.
"""

from functools import lru_cache
from ..textmodel.texeltree import Text, length, grouped
from ..textmodel.utils import get_path
from . import tiles
from .tiles import DEFAULT, NO_BRACKETS
from .chars import OPS, XARROWS, SPACES
from .commands import sorted_selection, container_at, delimiter_at, \
    set_attributes, set_group, replace, select
from .latex import parse, binomial, style_fraction_tex
from .texels import MathGroup, Fraction, Root, Fence, Accent, Enclose, \
    Delimiter, Kern, Matrix, DisplayFormula, MATH, is_script, elements

# a group's positions (icons/math_<pos>.svg) and their names
POSITION_NAMES = {'sup': "Superscript", 'sub': "Subscript",
                  'over': "Over", 'under': "Under",
                  'presup': "Presuperscript", 'presub': "Presubscript"}
NAMES = {Fraction: "Fraction", Root: "Root", Fence: "Brackets",
         Accent: "Accent", Enclose: "Frame", Delimiter: "Bracket",
         Matrix: "Matrix", DisplayFormula: "Display"}

OPERATORS = [tiles.SUMS, tiles.INTEGRALS, tiles.OPERATORS]
ARROWS = [tiles.LABELLED_ARROWS]
SPACE = [tiles.SPACES]
FUNCTIONS = [tiles.FUNCTIONS]
FRACTIONS = [tiles.FRACTIONS]
LETTERS = [('Letters', 'wide', [DEFAULT] + tiles.LETTERS[2])]
BRACKETS = [tiles.BRACKETS]
MATRIX_BRACKETS = [('Brackets', 'wide', [NO_BRACKETS] + tiles.BRACKETS[2])]
ACCENTS = [tiles.ACCENTS, tiles.WIDE_ACCENTS]
FRAMES = [tiles.FRAMES]
INVISIBLE = [tiles.INVISIBLE]
# what makes the tile of an element: these attributes
ATTRIBUTES = {Accent: ('char', 'side'), Enclose: ('notation',),
              Fence: ('left', 'right')}


@lru_cache(maxsize=None)
def made(latex):
    """The element a tile makes."""
    return parse(latex)


def chars_of(texel):
    """The characters directly in texel (not those of its indices)."""
    return ''.join(elem.text for elem in elements(texel) if elem.is_text)


def tile_of(sections, matches):
    """The LaTeX of the first tile in sections whose element matches, or
    None."""
    for _, _, entries in sections:
        for latex, _, _ in entries:
            if latex not in (DEFAULT[0], NO_BRACKETS[0]) \
                    and matches(made(latex)):
                return latex
    return None


def name_of(sections, latex):
    """The name of a tile in sections."""
    return [tile[1] for _, _, entries in sections for tile in entries
            if tile[0] == latex][0]


def base_of(editor, i):
    """The index of the character before the index (group) at i, over
    other indices."""
    while True:
        before = [i1 for i1, i2, node in get_path(editor.target.texel, i - 1)
                  if i2 == i and is_script(node)]
        if not before:
            return i - 1
        i = before[0]


def character_at(editor):
    """(index, character or Kern, its tiles) of the operator, arrow or
    space at the cursor: selected, directly before it, or the base of
    the index it is in; or None."""
    j1, j2 = sorted_selection(editor)
    found = container_at(editor, MATH, j1, j2)
    if found is None or j2 > j1 + 1:
        return None
    places = [j1]
    if j1 == j2:
        places = [j1 - 1]
        if is_script(found[1]):
            places.append(base_of(editor, found[0]))
    for k in places:
        texel = get_path(editor.target.texel, k)[-1][2]
        if isinstance(texel, Kern):
            return k, texel, SPACE
        char = editor.target.get_text(k, k + 1)
        if char in OPS:
            return k, char, OPERATORS
        if char in XARROWS and k != j1 - 1:  # (with a label, or selected)
            return k, char, ARROWS
        if char in SPACES:
            return k, char, SPACE
    return None


def name_at(editor):
    """(index, group) of the function name around or directly before the
    cursor, or None."""
    j1, j2 = sorted_selection(editor)
    found = container_at(editor, MathGroup, j1, j2)
    places = []
    if found:
        places = [found]
    if j1 == j2 > 0:
        places += [(i1, node) for i1, i2, node
                   in get_path(editor.target.texel, j1 - 1) if i2 == j1]
    for i, node in places:
        if isinstance(node, MathGroup) and node.kind == 'name' \
                and not is_script(node):
            return i, node
    return None


def whole_fraction(editor, i, fraction):
    """(index, texel) of the fraction at i with the brackets of a
    binomial coefficient or the group of its size (\\dfrac) around it."""
    for i1, _, node in get_path(editor.target.texel, i):
        if i1 == i - 1 and (
                isinstance(node, Fence) and binomial(node)
                or isinstance(node, MathGroup) and style_fraction_tex(node)):
            return i1, node
    return i, fraction


def fraction_tile(editor, i, fraction):
    _, whole = whole_fraction(editor, i, fraction)
    if isinstance(whole, Fence):
        return r'\binom{}{}'
    if isinstance(whole, MathGroup):
        return {'display': r'\dfrac{}{}',
                'text': r'\tfrac{}{}'}[whole.mathstyle]
    if fraction.bar:
        return r'\frac{}{}'
    return r'{\atop}'


def fence_around(editor, i, matrix):
    """(index, fence) of the brackets just around the matrix at i, or
    None."""
    found = container_at(editor, Fence, i, i + length(matrix))
    if found and length(found[1]) == length(matrix) + 2:
        return found
    return None


def element_tile(sections, elem):
    """The tile that makes an element of elem's ATTRIBUTES."""
    cls = type(elem)
    return tile_of(sections, lambda new: isinstance(new, cls) and all(
        getattr(new, key) == getattr(elem, key) for key in ATTRIBUTES[cls]))


def settings_at(editor):
    """(index, element, sections of tiles it can become, the LaTeX of the
    tile it is or None) at the cursor (the selection); the element: a
    character, or a texel. None: not in math."""
    j1, j2 = sorted_selection(editor)
    found = character_at(editor)
    if found:
        k, elem, sections = found
        if isinstance(elem, Kern):
            latex = tile_of(sections, lambda new: isinstance(new, Kern)
                            and new.command == elem.command)
        else:
            latex = tile_of(sections, lambda new: chars_of(new) == elem)
        return k, elem, sections, latex
    found = name_at(editor)
    if found:
        text = chars_of(found[1].childs[1])
        return *found, FUNCTIONS, tile_of(
            FUNCTIONS, lambda new: chars_of(new.childs[1]) == text)
    found = delimiter_at(editor) or container_at(editor, MATH, j1, j2)
    if not found:
        return None
    i, elem = found
    sections, latex = [], None
    if isinstance(elem, MathGroup) and elem.kind != 'text':
        sections = LETTERS
        variant = elem.variant or 'auto'
        latex = DEFAULT[0]
        if variant != 'auto':
            latex = tile_of(LETTERS, lambda new: new.variant == variant)
    elif isinstance(elem, Fraction):
        sections, latex = FRACTIONS, fraction_tile(editor, i, elem)
    elif isinstance(elem, Matrix):
        sections, latex = MATRIX_BRACKETS, NO_BRACKETS[0]
        fence = fence_around(editor, i, elem)
        if fence:
            latex = element_tile(BRACKETS, fence[1])
    elif isinstance(elem, (Accent, Fence)):
        sections = ACCENTS if isinstance(elem, Accent) else BRACKETS
        latex = element_tile(sections, elem)
    elif isinstance(elem, Enclose) and elem.notation != 'raisebox':
        sections, latex = FRAMES, element_tile(FRAMES, elem)
        if latex is None:
            sections, latex = INVISIBLE, element_tile(INVISIBLE, elem)
    return i, elem, sections, latex


def name_in_path(elem, path):
    """An element's name; a group's by where it is: path, the elements
    around it."""
    if not isinstance(elem, MathGroup):
        return NAMES[type(elem)]
    if elem.pos:
        return POSITION_NAMES[elem.pos]
    if path:
        return "Group"
    return "Formula"


def path_at(editor, found):
    """[(i1, i2, name)] of the math elements around the cursor (the
    selection), the outermost first, the last one that of found
    (settings_at)."""
    if found is None:
        return []
    i, elem, sections, latex = found
    path = []
    for i1, i2, node in get_path(editor.target.texel, i):
        if isinstance(node, MATH) and i1 < i < i2:
            path.append((i1, i2, name_in_path(node, path)))
    n = 1
    if not isinstance(elem, (str, Kern)):
        n = length(elem)
    if sections is SPACE:
        name = "Space"
    elif sections is FUNCTIONS:
        name = "Function"
    elif latex and sections in (OPERATORS, ARROWS, INVISIBLE):
        name = name_of(sections, latex)
    else:
        name = name_in_path(elem, path)
    return path + [(i, i + n, name)]


def change_character(editor, k, latex):
    """The character or space at k becomes the tile's; its indices
    stay."""
    j1, j2 = sorted_selection(editor)
    new = grouped([elem for elem in elements(made(latex))
                   if not is_script(elem)])
    if new.is_text:
        new = Text(new.text, editor.target.get_style(k))
    with editor.atomic():
        editor.remove_range(k, k + 1)
        editor.set_index(k)
        editor.insert_texel(new)
    select(editor, j1, j2)


def change_name(editor, i, group, latex):
    """The function name at i becomes the tile's; the cursor goes after
    it."""
    new = MathGroup(made(latex).childs[1], variant=group.variant,
                    kind='name', mathstyle=group.mathstyle)
    with editor.atomic():
        replace(editor, i, group, new)
    editor.set_index(i + length(new))


def change_fraction(editor, i, fraction, latex):
    """The fraction at i, with what belongs to it (whole_fraction),
    becomes one as the tile's; the selection stays."""
    j1, j2 = sorted_selection(editor)
    at, whole = whole_fraction(editor, i, fraction)
    model = made(latex)
    bar = latex not in (r'\binom{}{}', r'{\atop}')
    new, shift = Fraction(fraction.childs[1], fraction.childs[3], bar), at - i
    if isinstance(model, Fence):
        new, shift = Fence(new), shift + 1
    elif isinstance(model, MathGroup) and model.mathstyle:
        new, shift = MathGroup(new, mathstyle=model.mathstyle), shift + 1
    with editor.atomic():
        replace(editor, at, whole, new)
    select(editor, j1 + shift, j2 + shift)


def change_matrix(editor, i, matrix, latex):
    """The matrix at i gets the tile's brackets, or none; the selection
    stays."""
    j1, j2 = sorted_selection(editor)
    found = fence_around(editor, i, matrix)
    if latex == NO_BRACKETS[0]:
        if found:
            with editor.atomic():
                replace(editor, *found, matrix)
            select(editor, j1 - 1, j2 - 1)
        return
    left, right = made(latex).left, made(latex).right
    if found:
        set_attributes(editor, Fence, left=left, right=right)
        return
    with editor.atomic():
        replace(editor, i, matrix, Fence(matrix, left, right))
    select(editor, j1 + 1, j2 + 1)


def change(editor, found, latex):
    """The element found (settings_at) becomes the tile's, its content
    kept, in one undo step."""
    i, elem, sections, _ = found
    if isinstance(elem, (str, Kern)):
        change_character(editor, i, latex)
    elif sections is FUNCTIONS:
        change_name(editor, i, elem, latex)
    elif isinstance(elem, MathGroup):
        variant = 'auto'
        if latex != DEFAULT[0]:
            variant = made(latex).variant
        set_group(editor, 'variant', variant)
    elif isinstance(elem, Fraction):
        change_fraction(editor, i, elem, latex)
    elif isinstance(elem, Matrix):
        change_matrix(editor, i, elem, latex)
    else:
        set_attributes(editor, type(elem), **{
            key: getattr(made(latex), key) for key in ATTRIBUTES[type(elem)]})
