"""
The commands of the Math panel: inserting formulas and their elements;
raising and lowering (develnotes/math_group_concept.md) wrap the
selection into a group or change a group's position (pos); ungrouping; a root's
degree on and off; completing and replacing \\name (Tab, Shift-Tab);
converting a formula to LaTeX and back (Ctrl+L).
"""

import os
import re
from functools import partial
from ..textmodel.utils import get_path
from ..textmodel.texeltree import Text, NewLine, NULL_TEXEL, length, grouped, \
    get_text
from .texels import MathGroup, Fraction, Root, Fence, Accent, Enclose, \
    ENCLOSURES, ENVIRONMENTS, Delimiter, Matrix, DisplayFormula, MATH, \
    MATHSTYLES, is_script, GROUP_DEFAULTS, ACCENTS, changed, column_align, \
    rules, elements
from .latex import NAMES, VARIANT_TEX, LATEX_NAMES, math_source, \
    split_math, formula, display_formula, parse
from .symbols import SYMBOLS
from .chars import XARROWS
from ..mdelements import texel_at
from ..mdelements.code import code_at
from ..mdelements.raw import Raw, any_raw_at


def sorted_selection(editor):
    """(j1, j2) of the selection, sorted; without one (also before the
    first, just after loading): the cursor's index twice."""
    if not editor.has_selection():
        return editor.index, editor.index
    return tuple(sorted(editor.selection))


def container_at(editor, cls, j1, j2):
    """(index, texel) of the innermost container of class cls whose
    content holds [j1, j2], or None."""
    found = None
    for i1, i2, node in get_path(editor.target.texel, j1):
        if isinstance(node, cls) and i1 < j1 and j2 < i2:
            found = i1, node
    return found


def delimiter_at(editor):
    """(index, texel) of the Delimiter selected, or without a selection
    at the cursor (before or after it), or None."""
    j1, j2 = sorted_selection(editor)
    found = texel_at(editor, j1, Delimiter)
    if j1 == j2 or found and found[0] == j1 == j2 - 1:
        return found
    return None


def replace(editor, i, texel, new):
    """Replace texel at i by new (a texel or None)."""
    editor.remove_range(i, i + length(texel))
    if new is not None and length(new):
        editor.insert_texel(new)


def selected_texel(editor):
    """A copy of the selection; None if it crosses container borders."""
    j1, j2 = sorted_selection(editor)
    try:
        return editor.target.copy(j1, j2).texel
    except IndexError:
        return None


def insert_math(editor, texel, offset):
    """Insert texel at the cursor, replacing the selection; outside math
    in a new formula, unless it is a fraction, a root or brackets (alone
    in the text). The cursor goes to offset in it."""
    with editor.atomic():
        editor.remove()
        i = editor.index
        if not isinstance(texel, (Fraction, Root, Fence, Accent, Enclose)) \
                and container_at(editor, MATH, i, i) is None:
            texel, offset = MathGroup(texel), offset + 1
        editor.insert_texel(texel)
    editor.set_index(i + offset)


def select(editor, j1, j2):
    editor.set_index(j1)
    editor.set_index(j2, extend=True)


def content_selected(editor):
    """(index, group) whose whole content is selected (an empty group:
    the cursor in it), or None."""
    j1, j2 = sorted_selection(editor)
    found = container_at(editor, MathGroup, j1, j2)
    if found is None or (j1, j2) != (found[0] + 1,
                                     found[0] + length(found[1]) - 1):
        return None
    return found


def index_target(editor):
    """(index, texel) of the group raising and lowering change: the one
    whose content is selected, or without a selection the innermost
    raised or lowered one around the cursor; None: they wrap the
    selection into a new one."""
    j1, j2 = sorted_selection(editor)
    if j1 < j2:
        return content_selected(editor)
    found = None
    for i1, i2, node in get_path(editor.target.texel, j1):
        if is_script(node) and i1 < j1 < i2:
            found = i1, node
    return found


def group_value(editor, key):
    """The kind or variant (key) at the cursor (the selection): of the
    innermost group holding it that sets it, else the default."""
    j1, j2 = sorted_selection(editor)
    value = GROUP_DEFAULTS[key]
    for i1, i2, node in get_path(editor.target.texel, j1):
        if isinstance(node, MathGroup) and i1 < j1 and j2 < i2 \
                and getattr(node, key):
            value = getattr(node, key)
    return value


def set_group(editor, key, value):
    """Set the kind or variant (key) of the box at the cursor - the
    innermost group around it, or the one whose content is selected; any
    other selection becomes a new group with it, still selected
    (develnotes/math_box_concept.md)."""
    j1, j2 = sorted_selection(editor)
    if j1 == j2:
        found = container_at(editor, MathGroup, j1, j2)
        if found:
            i, group = found
            with editor.atomic():
                replace(editor, i, group, changed(group, key, value))
            editor.set_index(j1)
        return
    found = index_target(editor)  # (the group whose content is selected)
    content = selected_texel(editor)
    if found is None and content is None:
        return  # (across container borders)
    with editor.atomic():
        if found is None:
            editor.remove_range(j1, j2)
            editor.insert_texel(MathGroup(content, **{key: value}))
            i = j1
        else:
            i, group = found
            replace(editor, i, group, changed(group, key, value))
    select(editor, i + 1, i + 1 + j2 - j1)


# raising (1) and lowering (-1): pos before: pos after
STEP_POS = {1: {None: 'sup', 'sub': None, 'under': None, 'presub': None},
            -1: {None: 'sub', 'sup': None, 'over': None, 'presup': None}}


def step_index(editor, delta):
    """Raise (delta 1) or lower (-1): change the index_target's pos
    (STEP_POS; on the baseline the group stays); without one wrap the
    selection into a new group (an empty one at the cursor). Its content
    is selected afterwards."""
    found = index_target(editor)
    pos = None
    if found is not None:
        pos = found[1].pos
    if pos not in STEP_POS[delta]:
        return  # (deeper: an index in the index)
    change_pos(editor, found, STEP_POS[delta][pos])


def set_pos(editor, pos):
    """The Position buttons: the group at the cursor (or whose content
    is selected) gets pos; another selection becomes a new group with
    it."""
    j1, j2 = sorted_selection(editor)
    if j1 < j2:
        found = content_selected(editor)
    else:
        found = container_at(editor, MathGroup, j1, j2)
    change_pos(editor, found, pos)


def change_pos(editor, found, pos):
    """found (index, group) gets pos; None: the selection becomes a new
    group with it. Its content is selected afterwards."""
    j1, j2 = sorted_selection(editor)
    content = selected_texel(editor)
    if found is None and content is None:
        return  # (across container borders)
    with editor.atomic():
        if found is None:
            editor.remove_range(j1, j2)
            editor.insert_texel(MathGroup(content, pos))
            i, n = j1, j2 - j1
        else:
            i, group = found
            replace(editor, i, group, changed(group, 'pos', pos))
            n = length(group.childs[1])
    select(editor, i + 1, i + 1 + n)


def ungroup(editor, cls=MathGroup):
    """Ungroup the innermost group (or other container of class cls)
    holding the cursor (the selection): it is replaced by its content
    (selected) - an empty one deleted."""
    j1, j2 = sorted_selection(editor)
    found = container_at(editor, cls, j1, j2)
    if found is None:
        return
    i, group = found
    content = group.childs[1]
    with editor.atomic():
        replace(editor, i, group, content)
    select(editor, i, i + length(content))


def leave_group(editor):
    """Space in math (develnotes/math_group_concept.md): in an inner
    group (an index, a group in math) a new empty group after it, the
    cursor in it; in an empty group, directly in a formula or in a
    fraction's or root's place nothing (as in LaTeX)."""
    j = editor.index
    path = get_path(editor.target.texel, j)
    found = [(i1, i2, node) for i1, i2, node in path
             if isinstance(node, MATH) and i1 < j < i2]
    if len(found) < 2 or not isinstance(found[-1][2], MathGroup):
        return  # (not an inner group)
    i1, i2, group = found[-1]
    if length(group.childs[1]) == 0:
        return
    with editor.atomic():
        editor.set_index(i2)
        editor.insert_texel(MathGroup())
    editor.set_index(i2 + 1)


def make_group(editor):
    """The button Group: the selection becomes a new group, still
    selected (the panel enables it only for a suitable selection)."""
    j1, j2 = sorted_selection(editor)
    content = selected_texel(editor)
    with editor.atomic():
        editor.remove_range(j1, j2)
        editor.insert_texel(MathGroup(content))
    select(editor, j1 + 1, j2 + 1)


def insert_display(editor):
    """Insert a displayed formula, the selection its content (not in
    math); the cursor goes to its end."""
    j1, j2 = sorted_selection(editor)
    content = selected_texel(editor)
    if content is None or container_at(editor, MATH, j1, j2):
        return
    with editor.atomic():
        editor.remove()
        editor.insert_texel(DisplayFormula(content))
    editor.set_index(j2 + 1)


def insert_formula(editor):
    """Insert an empty formula at the cursor (it replaces the selection);
    the cursor goes into it."""
    with editor.atomic():
        editor.remove()
        i = editor.index
        editor.insert_texel(MathGroup())
    editor.set_index(i + 1)


def insert_fraction(editor):
    """Insert a fraction (outside math alone in the text): the selection
    becomes its numerator, the cursor goes into the denominator; without
    a selection into the numerator."""
    numerator = selected_texel(editor)
    if numerator is None:
        return  # (across container borders)
    n = length(numerator)
    if n == 0:
        insert_math(editor, Fraction(), 1)
    else:
        insert_math(editor, Fraction(numerator), n + 2)


def insert_root(editor):
    """Insert a square root (outside math alone in the text): the
    selection becomes its radicand, the cursor goes after it; without a
    selection into the empty radicand."""
    radicand = selected_texel(editor)
    if radicand is None:
        return  # (across container borders)
    n = length(radicand)
    insert_math(editor, Root(radicand if n else None), 1 + n)


def insert_around(editor, make):
    """Insert make(content) - brackets, an accent ... (outside math alone
    in the text): the selection becomes its content, the cursor goes
    after it."""
    content = selected_texel(editor)
    if content is None:
        return  # (across container borders)
    n = length(content)
    insert_math(editor, make(content if n else None), 1 + n)


def insert_template(editor, source, offset):
    """Insert the LaTeX source as an element, the cursor at offset in it."""
    insert_math(editor, parse(source), offset)


def insert_environment(editor, name):
    """Insert the empty matrix (two rows) of \\begin{name}, the cursor in
    its first cell."""
    if name == 'array':
        name = 'matrix'
    kind, align, brackets = ENVIRONMENTS[name]
    ncols = 1 if align == 'c' else 2
    texel, offset = Matrix([None] * 2 * ncols, ncols, align, kind), 1
    if brackets:
        texel, offset = Fence(texel, *brackets), offset + 1
    insert_math(editor, texel, offset)


def empty_places(texel, i=0):
    """The indices of the empty places in texel (at i): the empty
    contents of its elements."""
    childs = getattr(texel, 'childs', None) or ()
    places = []
    for k, child in enumerate(childs):
        if length(child) == 0 and k % 2 and not texel.is_group:
            places.append(i)
        else:
            places += empty_places(child, i)
        i += length(child)
    return places


def tex_at(editor):
    """(index, texel) of the expanded Raw TeX holding the cursor and the
    selection, or None."""
    found = container_at(editor, Raw, *sorted_selection(editor))
    if found is None or found[1].lang != 'tex':
        return None
    return found


# an empty place in a tile's LaTeX: {} (not the base of a prescript),
# before \right, & of the first cell, \atop, the end of {\textstyle }
PLACE = re.compile(r'(?<=.\{)(?=\})|(?=\\right(?![a-z]))|(?<=\})(?=&)'
                   r'|(?=\\atop)|(?<= )(?=\})')


def insert_source(editor, latex):
    """Insert a tile's LaTeX as text in a Raw TeX; cursor and selection as
    insert_latex."""
    latex = re.sub(r'(?<![\\A-Za-z])x', '', latex)
    places = [found.start() for found in PLACE.finditer(latex)]
    j1, j2 = sorted_selection(editor)
    with editor.atomic():
        if not places:
            if latex[-1].isalpha():
                latex += ' '  # (the command ends here)
            editor.remove()
            editor.insert_text(latex)
            return
        k = places[0]
        editor.set_index(j2)
        editor.insert_text(latex[k:])
        editor.set_index(j1)
        editor.insert_text(latex[:k])
    if j1 < j2 and len(places) > 1:
        k = places[1]
    editor.set_index(j2 + k)


def insert_latex(editor, latex):
    """Insert the element of a tile (tiles.py; outside math as
    insert_math): the selection goes into its first empty place (a root:
    the radicand), the cursor into the next one, else after the
    selection; without an empty place after the element, in brackets to
    their end. In a Raw TeX its LaTeX, in other code nothing."""
    if tex_at(editor):
        insert_source(editor, latex)
        return
    if code_at(editor, editor.index):
        return
    selected = selected_texel(editor)
    if selected is None:
        return  # (across container borders)
    # (x: the base of an index, only in the tile's picture)
    texel = grouped([elem for elem in elements(parse(latex))
                     if not (elem.is_text and elem.text == 'x')])
    if texel.is_text and texel.text in XARROWS and latex.endswith('{}'):
        # (the import drops the empty label of \xrightarrow{})
        texel = grouped([texel, MathGroup(None, 'over')])
    if latex == r'\sqrt[{}]{}':
        texel = Root(degree=NULL_TEXEL)  # (the import: a group in it)
    places = empty_places(texel)
    if isinstance(texel, Root):
        places.reverse()
    if not places and isinstance(texel, Fence):  # (\pmod{})
        places = [length(texel) - 1]
    elif not places:
        places = [length(texel)]
        selected = NULL_TEXEL  # (replaced, as by a typed character)
    n = length(selected)
    with editor.atomic():
        insert_math(editor, texel, places[0])
        if n:
            editor.insert_texel(selected)
    if n and len(places) > 1:
        j = editor.index - n + places[1] - places[0]
        if places[1] > places[0]:
            j += n
        editor.set_index(j)


def matrix_cell(editor):
    """(index, matrix, k) of the innermost matrix at the cursor and its
    cell k holding the cursor, or None."""
    j = sorted_selection(editor)[0]
    found = container_at(editor, Matrix, j, j)
    if found is None:
        return None
    i, matrix = found
    start = i + 1
    for k, cell in enumerate(matrix.childs[1::2]):
        if start <= j <= start + length(cell):
            return i, matrix, k
        start += length(cell) + 1


def aligns(matrix):
    """The alignment of each column of matrix."""
    return [column_align(matrix, c) for c in range(matrix.ncols)]


def replace_matrix(editor, i, matrix, cells, ncols, columns, k,
                   vlines=None, hlines=None):
    """Replace matrix at i by one of cells, ncols a row, columns the
    alignment of each column, its lines (lists, see rules; None: as they
    are), in one undo step; the cursor goes into cell k."""
    align = ''.join(columns)
    if columns == aligns(Matrix([], ncols, '', matrix.kind)):
        align = ''  # (the default of its kind)
    vlines = matrix.vlines if vlines is None else ''.join(vlines).rstrip()
    hlines = matrix.hlines if hlines is None else ''.join(hlines).rstrip()
    new = Matrix(cells, ncols, align, matrix.kind, vlines, hlines)
    editor.replace_texel(editor.abs_idx(i), matrix, new)
    editor.set_index(i + 1 + sum(length(cell) + 1
                                 for cell in new.childs[1:2 * k:2]))


def insert_row(editor):
    """Insert an empty row under the cursor's (in a matrix)."""
    found = matrix_cell(editor)
    if found is None:
        return
    i, matrix, k = found
    n, cells = matrix.ncols, matrix.childs[1::2]
    at = (k // n + 1) * n
    hlines = rules(matrix.hlines, len(cells) // n)
    hlines.insert(k // n + 2, ' ')  # (under the new row: none)
    replace_matrix(editor, i, matrix, cells[:at] + [None] * n + cells[at:],
                   n, aligns(matrix), at + k % n, hlines=hlines)


def delete_row(editor):
    """Delete the cursor's row (not the last one)."""
    found = matrix_cell(editor)
    if found is None:
        return
    i, matrix, k = found
    n, cells = matrix.ncols, matrix.childs[1::2]
    if len(cells) == n:
        return  # (the last row)
    r = k // n
    rows = len(cells) // n
    hlines = rules(matrix.hlines, rows)
    del hlines[r + 1 if r + 1 < rows else r]  # (under it; the last: over)
    replace_matrix(editor, i, matrix, cells[:r * n] + cells[r * n + n:],
                   n, aligns(matrix), min(r, rows - 2) * n + k % n,
                   hlines=hlines)


def insert_column(editor):
    """Insert an empty column right of the cursor's (in a matrix)."""
    found = matrix_cell(editor)
    if found is None:
        return
    i, matrix, k = found
    n, cells = matrix.ncols, matrix.childs[1::2]
    r, c = divmod(k, n)
    new = []
    for x in range(0, len(cells), n):
        new += cells[x:x + c + 1] + [None] + cells[x + c + 1:x + n]
    columns = aligns(matrix)
    # the new column aligned as is the default of its kind there
    columns.insert(c + 1, column_align(Matrix(kind=matrix.kind), c + 1))
    vlines = rules(matrix.vlines, n)
    vlines.insert(c + 2, ' ')  # (right of the new column: none)
    replace_matrix(editor, i, matrix, new, n + 1, columns,
                   r * (n + 1) + c + 1, vlines=vlines)


def delete_column(editor):
    """Delete the cursor's column (not the last one)."""
    found = matrix_cell(editor)
    if found is None or found[1].ncols == 1:
        return  # (none, the last column)
    i, matrix, k = found
    n, cells = matrix.ncols, matrix.childs[1::2]
    r, c = divmod(k, n)
    new = [cell for x, cell in enumerate(cells) if x % n != c]
    columns = aligns(matrix)
    del columns[c]
    vlines = rules(matrix.vlines, n)
    del vlines[c + 1 if c + 1 < n else c]  # (right of it; the last: left)
    replace_matrix(editor, i, matrix, new, n - 1, columns,
                   r * (n - 1) + min(c, n - 2), vlines=vlines)


def set_column_align(editor, align):
    """The cursor's column gets align (l, c or r)."""
    found = matrix_cell(editor)
    if found is None:
        return
    i, matrix, k = found
    columns = aligns(matrix)
    columns[k % matrix.ncols] = align
    replace_matrix(editor, i, matrix, matrix.childs[1::2], matrix.ncols,
                   columns, k)


def cell_lines(matrix, k):
    """{side: (its list of lines, the line's index there)} of cell k of
    matrix."""
    r, c = divmod(k, matrix.ncols)
    vlines = rules(matrix.vlines, matrix.ncols)
    hlines = rules(matrix.hlines, len(matrix.childs) // 2 // matrix.ncols)
    return {'left': (vlines, c), 'right': (vlines, c + 1),
            'top': (hlines, r), 'bottom': (hlines, r + 1)}


def toggle_line(editor, side):
    """The line at a side of the cursor's cell - along its whole column
    or row - on (solid) or off."""
    found = matrix_cell(editor)
    if found is None:
        return
    i, matrix, k = found
    lines, at = cell_lines(matrix, k)[side]
    key, line = 'vlines', '|'
    if side in ('top', 'bottom'):
        key, line = 'hlines', '-'
    lines[at] = line if lines[at] == ' ' else ' '
    replace_matrix(editor, i, matrix, matrix.childs[1::2], matrix.ncols,
                   aligns(matrix), k, **{key: lines})


def set_attributes(editor, cls, **attributes):
    """Change the attributes of the innermost element of class cls at
    the cursor (brackets: left, right, size; a bracket alone: char,
    size, side; a displayed formula: its number), in one undo step; the
    selection stays."""
    j1, j2 = editor.selection or (editor.index, editor.index)
    if cls is Delimiter:
        found = delimiter_at(editor)
    else:
        found = container_at(editor, cls, *sorted_selection(editor))
    if found is None:
        return
    i, texel = found
    editor.set_texel_attributes(editor.abs_idx(i), texel, **attributes)
    select(editor, j1, j2)


def set_degree(editor, on):
    """Add (on) or remove the degree of the root at the cursor - with
    its content (undo brings it back). Adding, the cursor goes into the
    degree, removing into the radicand."""
    j = editor.index
    found = container_at(editor, Root, j, j)
    if found is None or (found[1].degree is not None) == on:
        return
    i, root = found
    degree = None
    if on:
        degree = NULL_TEXEL
    with editor.atomic():
        replace(editor, i, root, Root(root.radicand, degree))
    editor.set_index(i + 1)


# commands inserting an element
STRUCTURES = {'frac': insert_fraction, 'sqrt': insert_root}
STRUCTURES.update((name, partial(insert_around, make=partial(
    Accent, char=char, side=side))) for name, (char, side) in ACCENTS.items())
STRUCTURES.update((name, partial(insert_around, make=partial(
    Enclose, notation=name))) for name in ENCLOSURES if name.isalpha())
# (the cursor in the first place; \overset: in the base)
STRUCTURES.update((name, partial(insert_template, source=source,
                                 offset=offset)) for name, source, offset in (
    ('dfrac', '\\dfrac{}{}', 2), ('tfrac', '\\tfrac{}{}', 2),
    ('binom', '\\binom{}{}', 2), ('dbinom', '\\dbinom{}{}', 3),
    ('tbinom', '\\tbinom{}{}', 3), ('overset', '\\overset{}{{}}', 1),
    ('underset', '\\underset{}{{}}', 1), ('bmod', '\\bmod', 5),
    ('pmod', '\\pmod{}', 6)))

# commands inserting an empty group with an attribute: key, value
GROUPS = {command: ('variant', variant)
          for variant, command in VARIANT_TEX.items()}
GROUPS.update(text=('kind', 'text'), operatorname=('kind', 'name'))
GROUPS.update(('%sstyle' % style, ('mathstyle', style))
              for style in MATHSTYLES)


def command_names():
    return sorted(set(SYMBOLS) | NAMES | set(STRUCTURES) | set(GROUPS)
                  | {'begin'})


def command_before(editor):
    """(index, name) of \\name directly before the cursor, or None."""
    j = editor.index
    text = editor.target.get_text(max(0, j - 30), j)
    # (an even number of \ before: \\ ends a row)
    found = re.search(r'(?<!\\)(?:\\\\)*\\([A-Za-z]*)$', text)
    if found is None:
        return None
    return j - len(found.group(1)) - 1, found.group(1)


def matching(editor, prefix):
    """The commands starting with prefix; in a Raw TeX all of LaTeX the
    import knows."""
    names = command_names()
    if code_at(editor, editor.index):
        names = sorted(LATEX_NAMES.union(names))
    return [name for name in names if name.startswith(prefix)]


def complete(editor):
    """Tab: complete \\name before the cursor as far as unique (as in
    Bash). Did it?"""
    found = command_before(editor)
    if found is None or editor.has_selection():
        return False
    prefix = found[1]
    common = os.path.commonprefix(matching(editor, prefix))
    if len(common) <= len(prefix):
        return False
    editor.insert_text(common[len(prefix):])
    return True


def completions(editor):
    """The commands matching \\name before the cursor if Tab completes
    nothing and there are several (for the list), else []."""
    found = command_before(editor)
    if found is None or editor.has_selection():
        return []
    prefix = found[1]
    names = matching(editor, prefix)
    if len(names) < 2 or os.path.commonprefix(names) != prefix:
        return []
    return names


def environment_before(editor):
    """(command, name, brace, names) of \\begin{name or \\end{name before
    the cursor, brace: its '}' or '', names: the environments starting
    with name; or None."""
    j = editor.index
    found = re.search(r'(?<!\\)(?:\\\\)*\\(begin|end)\{([A-Za-z]*)(\}?)$',
                      editor.target.get_text(max(0, j - 30), j))
    if found is None:
        return None
    command, prefix, brace = found.groups()
    names = [name for name in sorted([*ENVIRONMENTS, 'array'])
             if name.startswith(prefix)]
    return command, prefix, brace, names


def complete_environment(editor):
    """Tab after \\begin{name or \\end{name: complete the name as far as
    unique; in a Raw TeX a whole one is closed, \\begin with its \\end,
    the cursor before it (array: in its columns). The names to list, or
    None: not there."""
    found = environment_before(editor)
    if found is None or found[2]:
        return None
    j = editor.index
    command, prefix, _, names = found
    common = os.path.commonprefix(names)
    text, n = common[len(prefix):], len(common) - len(prefix)
    if len(names) == 1 and code_at(editor, j) \
            and editor.target.get_text(j, j + 1) != '}':
        text, n = text + '}', n + 1
        if command == 'begin':
            if common == 'array':
                text, n = text + '{}', n + 1
            text += '\\end{%s}' % common
    if text:
        editor.insert_text(text)
        editor.set_index(j + n)
        return []
    if len(names) < 2:
        return []
    return names


def replace_command(editor):
    """Shift-Tab: replace \\name before the cursor - a command or the
    start of only one - by its character (in the name's style), a
    function name (a group of the kind name), an element (a fraction,
    a root ...), an empty group with a variant or kind (\\mathbf, \\text:
    the cursor in it); \\begin{name by an empty matrix."""
    if editor.has_selection():
        return
    found = environment_before(editor)
    if found:
        command, name, brace, names = found
        if command == 'begin' and len(names) == 1:
            i = editor.index - len('\\begin{' + name + brace)
            with editor.atomic():
                editor.remove_range(i, editor.index)
                editor.set_index(i)
                insert_environment(editor, names[0])
        return
    found = command_before(editor)
    if found is None:
        return
    i, name = found
    names = matching(editor, name)
    if name not in names:
        if len(names) != 1:
            return
        name = names[0]
    if name == 'begin':  # (without an environment)
        return
    style = editor.target.get_style(i)
    with editor.atomic():
        editor.remove_range(i, editor.index)
        editor.set_index(i)
        if name in STRUCTURES:
            STRUCTURES[name](editor)
            return
        if name in GROUPS:
            key, value = GROUPS[name]
            editor.insert_texel(MathGroup(**{key: value}))
            n = 1
        elif name in SYMBOLS:
            editor.insert_texel(Text(SYMBOLS[name], style))
            n = 1
        else:  # a name: one atom
            editor.insert_texel(MathGroup(Text(name, style), kind='name'))
            n = len(name) + 2
    editor.set_index(i + n)


def formula_at(editor):
    """(index, texel) of the outermost math element around the cursor or
    the selection, or selected itself, or None."""
    j1, j2 = sorted_selection(editor)
    for i1, i2, node in get_path(editor.target.texel, j1):
        if isinstance(node, MATH) and (i1 < j1 and j2 < i2
                                       or (i1, i2) == (j1, j2)):
            return i1, node
    return None


def math_of(source):
    """The formula of the source of a Raw TeX, or None."""
    source, display = split_math(source)
    if display:
        return display_formula(source)
    return formula(source)


def toggle_latex(editor):
    """Ctrl+L: a formula becomes a Raw TeX, a Raw TeX or selected LaTeX a
    formula; elsewhere insert an empty Raw TeX. The cursor goes to the end
    of the content. False: not possible (LaTeX with an error)."""
    j1, j2 = sorted_selection(editor)
    found = formula_at(editor)
    raw = any_raw_at(editor, editor.index)
    if found:
        new = Raw.from_text(math_source(found[1]), 'tex')
    elif raw and raw[1].lang == 'tex' and j1 >= raw[0] \
            and j2 <= raw[0] + length(raw[1]):
        found = raw
        new = math_of(raw[1].source)
    elif code_at(editor, j1):
        return False
    elif j1 == j2:
        new = Raw.from_text('$$', 'tex')
    else:
        content = selected_texel(editor)
        if content is None or not all(isinstance(texel, (Text, NewLine))
                                      for texel in elements(content)):
            return False
        source = get_text(content)
        j2 -= len(source) - len(source.rstrip('\n'))  # (the paragraph stays)
        new = math_of(source)
    if new is None:
        return False
    if found:
        j1, texel = found
        editor.replace_texel(editor.abs_idx(j1), texel, new)
    else:
        with editor.atomic():
            editor.remove_range(j1, j2)
            editor.set_index(j1)
            editor.insert_texel(new)
    end = j1 + length(new) - 1
    if isinstance(new, Raw):  # before the closing $ or $$
        source = new.source
        end -= 2 if source.startswith('$$') and len(source) > 2 else 1
    editor.set_index(end)
    return True
