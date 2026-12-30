"""
The layout of formulas, from texels to boxes: characters as math atoms,
set by TeX's rules with the font's MATH constants.
"""

import unicodedata
from ..core.styles import VPOS_SCALE, VPOS_RAISE, VPOS_LOWER
from ..textmodel.texeltree import length, get_text
from ..textmodel.styles import updated_style
from ..layout.boxes import Box, HBox, TextBox
from ..mdelements.raw import RawIcon
from .texels import UP, MathGroup, Fraction, Root, Fence, Enclose, Delimiter, \
    Kern, SIDE_CLASSES, Accent, WIDE, BRACES, STRETCHY, Matrix, column_align, \
    rules, is_modulus, GROUP_DEFAULTS, group_style, colored_runs, \
    elements, is_script, DISPLAY, MATHSTYLES
from .chars import C, math_font, const, OPS, INTEGRALS, SPACES, XARROWS, \
    char_class, fixed, gap, points
from .boxes import AtomBox, SepBox, SpaceBox, RawBox, NameBox, \
    PlaceholderBox, MathList, IndexBox, FormulaBox, ScriptBox, BarBox, \
    StrokeBox, SignBox, ElementBox, place_over, place_under, SignAtomBox, \
    DisplayBox

# those with limits in display style (LaTeX)
LIMIT_NAMES = set('lim liminf limsup max min sup inf det gcd Pr'.split())


def is_space(item):
    """Is an atom (see atoms) a space of SPACES or a Kern?"""
    if isinstance(item, Kern):
        return True
    return isinstance(item, tuple) and item[0]['kind'] == 'variable' \
        and item[1] in SPACES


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
    if isinstance(item, Delimiter) and item.size == 'auto':
        return 'middle'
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
    if kind == 'name' and text == 'mod':
        return 'mod'  # (\bmod: a binary operator with its own space)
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
    return NameBox([AtomBox(char, cls, size, device, variant, color=color)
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
              before=None, middle=0, thin=False):
    """The MathList of a formula's content texel at level (0: the
    formula, 1: an index ..., DISPLAY); style: the text style around the
    formula (its font_size); foreign(texel): the box of a texel that is
    no math element (None: a placeholder); before: the class of an atom
    before it (aligned: x &= y); middle: the height of a \\middle|;
    thin: empty without width (as in LaTeX: {}, a matrix cell). Above
    level 0 no medium and thick spaces (TeX)."""
    size = style['font_size'] * scale(level)
    atom_style = updated_style(style, {'font_size': size})
    mu = size / 18
    items = []
    end = 0  # the right edge so far
    prev = before  # the class of the atom before
    base, base_x = Box(), 0  # the atom before
    left = 0  # where it and its prescripts and limits begin
    base_k = 0  # its place in items
    base_limits = False  # are its sup and sub over and under it?
    # its prescripts: the width of the columns before the last, of the
    # last; the last prescript while another may stack with it
    pre_used, pre_width, pre_last = 0, 0, None
    top, bottom = 0, 0  # how far it and its limits reach up, down
    start = 0  # where its sup and sub begin
    stacked = False
    breaks = []  # (see MathList)

    def move_base(delta):  # to the right, with all set at it so far
        nonlocal base_x, start, end
        items[base_k:] = [(b, x + delta, shift)
                          for b, x, shift in items[base_k:]]
        base_x += delta
        start += delta
        end += delta

    found = list(atoms(texel, style))
    atom_classes = iter(fixed([before] + [item_class(item, style)
                                          for item in found
                                          if not is_script(item)
                                          and not is_space(item)])[1:])
    for at, elem in enumerate(found):
        if is_space(elem):  # (TeX: glue, the atoms' gap stays)
            if isinstance(elem, Kern):
                width = points(elem.length, size) or 0
            else:
                width = SPACES[elem[1]] * size
            box = SpaceBox(width, size, device)
            items.append((box, end, 0))
            end += box.width
            continue
        if not is_script(elem):
            cls = next(atom_classes)
            x = end
            space = 0
            if prev is not None:
                space = gap(prev, cls)
            if level > 0 and space > 3 and 'mod' not in (prev, cls):
                space = 0
            if prev is not None and is_modulus(elem):  # (LaTeX's \pmod)
                space = 8
                if level == DISPLAY:
                    space = 18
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
                                            foreign, thin=True),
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
                height = middle
                if elem.size != 'auto':
                    height = FENCE_SIZES[elem.size] * size
                color = elem.style.get('color') \
                    or style.get('color', 'black')
                sign = delimiter_sign(elem.char, height, size, device,
                                      color=color)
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
            base, base_x, left = box, x, x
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
                move_base(box.width - pre_width)
                pre_width = box.width
            x = base_x - pre_used - box.width  # (right-aligned)
            shift = script_shift(base, box, up, size)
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
            if x < left:  # (wider than the base: not into the one before)
                move_base(left - x)
                x = left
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
            shift = script_shift(base, box, up, size)
            if stacked:  # keep the gap to the one before (TeX)
                shift += stack_lack(items[-1], box, shift, up, size)
        items.append((box, x, shift))
        end = max(end, x + box.width)
    if not items:
        items = [(PlaceholderBox(size, device, thin), 0, 0)]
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
    """An arrow stretched to width (\\xrightarrow)."""
    sign = SignBox(char, width, size, color, device, 'LTR')
    return SignAtomBox(sign, size, device)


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
    other, _, other_shift = other
    space = shift - box.depth - other_shift - other.height
    if not up:
        space = other_shift - other.depth - shift - box.height
    lack = const('SUB_SUPERSCRIPT_GAP_MIN', size) - space
    if lack <= 0:
        return 0
    if up:
        return lack
    return -lack


def limit_place(base, base_x, box, up, size, edge):
    """(x, shift) of a limit over (up) or under the base, centered; edge:
    how far base and the limits before reach up or down."""
    ic = 0  # (a slanted operator's limits apart; not in \overset)
    if isinstance(base, AtomBox) and base.char in OPS:
        ic = base.italic_correction() / 2
    x = base_x + (base.width - box.width) / 2
    if up:
        least = edge + const('UPPER_LIMIT_BASELINE_RISE_MIN', size)
        gap = const('UPPER_LIMIT_GAP_MIN', size)
        return x + ic, place_over(box, edge, gap, least)
    least = edge + const('LOWER_LIMIT_BASELINE_DROP_MIN', size)
    gap = const('LOWER_LIMIT_GAP_MIN', size)
    return x - ic, place_under(box, edge, gap, least)


def is_character(box):
    """Is box one character, also in groups ({x}, \\mathbf{v})? A large
    operator is none (TeX rule 13: a box; KaTeX: isCharacterBox)."""
    while isinstance(box, FormulaBox):
        items = box.childs[1].items
        if len(items) != 1:
            return False
        box = items[0][0]
    return isinstance(box, AtomBox) and box.char not in OPS


def script_shift(base, box, up, size):
    """How far the index box of base is raised (up) or lowered
    (negative), size: the base's size (TeX, the font's MATH constants);
    after a character not by its height or depth (TeX rule 18a): the 2 of
    (a+b)^2 as high as that of a^2. A deep superscript, a tall subscript
    (x^{\\frac{a}{b}}) further off (rules 18b, 18c)."""
    if up:
        least = max(const('SUPERSCRIPT_SHIFT_UP', size),
                    box.depth + const('SUPERSCRIPT_BOTTOM_MIN', size))
        by_base = base.height - const('SUPERSCRIPT_BASELINE_DROP_MAX', size)
    else:
        least = max(const('SUBSCRIPT_SHIFT_DOWN', size),
                    box.height - const('SUBSCRIPT_TOP_MAX', size))
        by_base = base.depth + const('SUBSCRIPT_BASELINE_DROP_MIN', size)
    if is_character(base):
        by_base = 0
    if up:
        return max(least, by_base)
    return -max(least, by_base)


def index_box(index, style, device, level, foreign=None):
    level = group_level(index, level)
    size = style['font_size'] * scale(level)
    return IndexBox([SepBox(size, device),
                     math_list(index.childs[1], group_style(style, index),
                               device, level, foreign),
                     SepBox(size, device)], device)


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


# the constants: numerator's shift and gap, denominator's
FRACTION = {True: ('FRACTION_NUMERATOR_DISPLAY_STYLE_SHIFT_UP',
                   'FRACTION_NUM_DISPLAY_STYLE_GAP_MIN',
                   'FRACTION_DENOMINATOR_DISPLAY_STYLE_SHIFT_DOWN',
                   'FRACTION_DENOM_DISPLAY_STYLE_GAP_MIN'),
            False: ('FRACTION_NUMERATOR_SHIFT_UP',
                    'FRACTION_NUMERATOR_GAP_MIN',
                    'FRACTION_DENOMINATOR_SHIFT_DOWN',
                    'FRACTION_DENOMINATOR_GAP_MIN')}
# without the rule: the shifts, the gap
STACK = {True: ('STACK_TOP_DISPLAY_STYLE_SHIFT_UP',
                'STACK_BOTTOM_DISPLAY_STYLE_SHIFT_DOWN',
                'STACK_DISPLAY_STYLE_GAP_MIN'),
         False: ('STACK_TOP_SHIFT_UP', 'STACK_BOTTOM_SHIFT_DOWN',
                 'STACK_GAP_MIN')}


def fraction_box(fraction, style, device, level, foreign=None):
    """Numerator and denominator over and under the rule, one level
    higher (TeX: text style)."""
    size = style['font_size'] * scale(level)
    a, b = [math_list(part, style, device, level + 1, foreign)
            for part in fraction.childs[1::2]]
    pad = 0.12 * size  # (TeX: \nulldelimiterspace)
    inner = max(a.width, b.width)
    marks = []
    if fraction.bar:
        axis = const('AXIS_HEIGHT', size)
        t = const('FRACTION_RULE_THICKNESS', size)
        up, up_gap, down, down_gap = [const(name, size)
                                      for name in FRACTION[level == DISPLAY]]
        up = place_over(a, axis + t / 2, up_gap, up)
        down = place_under(b, t / 2 - axis, down_gap, down)
        marks = [(BarBox(inner, t, 0, style.get('color', 'black'), device),
                  pad, axis - t / 2)]
    else:  # (TeX: the gap at least the minimum, both moved apart)
        up, down, gap = [const(name, size) for name in STACK[level == DISPLAY]]
        lack = max(gap - (up - a.depth) + b.height - down, 0) / 2
        up, down = up + lack, -down - lack
    size = style['font_size'] * scale(level + 1)
    return ElementBox([(a, pad + (inner - a.width) / 2, up, size),
                       (b, pad + (inner - b.width) / 2, down, size)], marks,
                      device, width=inner + 2 * pad)


def root_box(root, style, device, level, foreign=None):
    """The radical sign, the rule over the radicand (TeX, the font's
    RADICAL_* constants); the degree one level smaller (TeX's
    scriptscript is too small), its baseline at 0.6 of the sign's height
    (plain TeX; the font's constant puts it on the sign's hook)."""
    size = style['font_size'] * scale(level)
    color = style.get('color', 'black')
    radicand = math_list(root.radicand, style, device, level, foreign)
    gap = const('RADICAL_VERTICAL_GAP', size)
    if level == DISPLAY:
        gap = const('RADICAL_DISPLAY_STYLE_VERTICAL_GAP', size)
    t = const('RADICAL_RULE_THICKNESS', size)
    need = radicand.height + radicand.depth + gap + t
    sign = SignBox('\u221a', need, size, color, device)
    total = sign.height + sign.depth
    top = radicand.height + gap + t + max(total - need, 0) / 2
    sign.raised(top - sign.height)  # (extra space: half of it in the gap)
    slots, x = [], 0
    if root.degree is not None:
        inner = min(max(level, 0) + 1, 2)
        degree = math_list(root.degree, style, device, inner, foreign)
        before = const('RADICAL_KERN_BEFORE_DEGREE', size)
        slots = [(degree, before, 0.6 * top,
                  style['font_size'] * scale(inner))]
        x = max(before + degree.width
                + const('RADICAL_KERN_AFTER_DEGREE', size), 0)
    x2 = x + sign.width
    rule = BarBox(radicand.width, t, 0, color, device)
    box = ElementBox(slots + [(radicand, x2, 0, size)],
                     [(sign, x, 0), (rule, x2, top - t)], device,
                     width=x2 + radicand.width)
    box.height = max(box.height, top + const('RADICAL_EXTRA_ASCENDER', size))
    return box


# TeX's fixed sizes of brackets (\big ...): their height in em
FENCE_SIZES = {'big': 0.85, 'Big': 1.15, 'bigg': 1.45, 'Bigg': 1.75}


def fence_box(fence, style, device, level, foreign=None):
    """Brackets around the content: auto - as tall as it above and
    below the math axis (TeX: \\delimiterfactor 901, \\delimitershortfall
    5pt); fixed sizes; normal: the plain glyph, as typed."""
    size = style['font_size'] * scale(level)
    content = math_list(fence.childs[1], style, device, level, foreign)
    axis = const('AXIS_HEIGHT', size)
    delta = max(content.height - axis, content.depth + axis)
    height = max(2 * delta * 0.901, 2 * delta - 0.5 * size)
    if fence.size in FENCE_SIZES:
        height = FENCE_SIZES[fence.size] * size
    if fence.size == 'normal':
        height = 0
    if any(isinstance(elem, Delimiter) and elem.size == 'auto'
           for elem in elements(fence.childs[1])):  # (now as tall)
        content = math_list(fence.childs[1], style, device, level, foreign,
                            middle=height)
    left, right = [delimiter_sign(char, height, size, device,
                                  fence.size != 'normal',
                                  style.get('color', 'black'))
                   for char in (fence.left, fence.right)]
    return ElementBox([(content, left.width, 0, size)],
                      [(left, 0, 0), (right, left.width + content.width, 0)],
                      device)


def delimiter_sign(char, height, size, device=None, centred=True,
                   color='black'):
    """A bracket at least height tall, centred on the math axis (else
    as typed)."""
    sign = SignBox(char, height, size, color, device)
    if centred and char:
        sign.raised(const('AXIS_HEIGHT', size)
                    - (sign.height - sign.depth) / 2)
    return sign


def accent_box(accent, style, device, level, foreign=None):
    """A combining character (\\hat) as designed over the x-height,
    raised over taller content (TeX, the font's ACCENT_BASE_HEIGHT),
    others (\\overbrace) stacked with a gap; over a single character
    centred at its accent attachment."""
    size = style['font_size'] * scale(level)
    content = math_list(accent.childs[1], style, device, level, foreign)
    char = WIDE.get(accent.char, accent.char)
    need = content.width if accent.char in STRETCHY else 0
    sign = SignBox(char, need, size, style.get('color', 'black'), device,
                   'LTR')
    center = content.width / 2
    atoms = [box for box, _, _ in content.items]
    if len(atoms) == 1 and isinstance(atoms[0], AtomBox):
        font = math_font()
        center = font.get_math_glyph_top_accent_attachment(atoms[0].gid) \
            * atoms[0].size / font.face.upem
    if unicodedata.combining(char) and accent.side == 'over':
        shift = max(content.height - const('ACCENT_BASE_HEIGHT', size), 0)
    elif unicodedata.combining(char):
        shift = -content.depth
    elif accent.side == 'over':
        shift = place_over(sign, content.height,
                           const('STRETCH_STACK_GAP_BELOW_MIN', size))
    else:
        shift = place_under(sign, content.depth,
                            const('STRETCH_STACK_GAP_ABOVE_MIN', size))
    x = max(sign.width / 2 - center, 0)  # (the content right of 0)
    return ElementBox([(content, x, 0, size)],
                      [(sign, x + center - sign.width / 2, shift)], device)


# drawn?, how much of the width, height, depth counts, where the content
# starts (in widths)
EXTENTS = {'phantom': (False, 1, 1, 1, 0), 'hphantom': (False, 1, 0, 0, 0),
           'vphantom': (False, 0, 1, 1, 0), 'smash': (True, 1, 0, 0, 0),
           'smash[t]': (True, 1, 0, 1, 0), 'smash[b]': (True, 1, 1, 0, 0),
           'mathllap': (True, 0, 1, 1, -1), 'mathrlap': (True, 0, 1, 1, 0),
           'mathclap': (True, 0, 1, 1, -0.5)}


def enclose_box(enclose, style, device, level, foreign=None):
    """boxed - a frame as thick as a fraction's rule, 0.3 em around the
    content (TeX: \\fboxsep 3pt); struck through - from corner to corner;
    raisebox - raised by its lift; the others as EXTENTS says."""
    size = style['font_size'] * scale(level)
    color, notation = style.get('color', 'black'), enclose.notation
    content = math_list(enclose.childs[1], style, device, level, foreign)
    if notation == 'raisebox':
        lift = points(enclose.lift, size) or 0
        return ElementBox([(content, 0, lift, size)], (), device)
    t = const('FRACTION_RULE_THICKNESS', size)
    pad = 0.3 * size + t if notation == 'boxed' else 0
    w, h, d = content.width + 2 * pad, content.height + pad, \
        content.depth + pad
    marks = []
    if notation == 'boxed':
        for x, shift, rw, rh in ((0, h - t, w, t), (0, -d, w, t),
                                 (0, -d, t, h + d), (w - t, -d, t, h + d)):
            marks.append((BarBox(rw, rh, 0, color, device), x, shift))
    for up, names in ((True, ('cancel', 'xcancel')),
                      (False, ('bcancel', 'xcancel'))):
        if notation in names:
            stroke = StrokeBox(w, h, d, color, device)
            stroke.up = up
            marks.append((stroke, 0, 0))
    drawn, kw, kh, kd, start = EXTENTS.get(notation, (True, 1, 1, 1, 0))
    return ElementBox([(content, pad + start * w, 0, size)], marks, device,
                      width=kw * w, height=kh * h, depth=kd * d,
                      hidden=not drawn)


def matrix_box(matrix, style, device, level, foreign=None):
    """The cells in text style (aligned, display: display style; small:
    script style); columns as wide as their widest cell, 1 em between
    them (TeX: 2 \\arraycolsep; aligned: none within a pair, 2 em between
    pairs; small: 5 mu, 3 mu outside); rows at least as tall as TeX's
    strut (aligned, display: 0.3 em more between them, \\jot; small:
    0.6 em), tall ones at least 0.2 em apart (of the cells' size);
    centred on the math axis (\\vcenter). Lines between columns in the
    middle of the gap, outside 0.5 em off; as thick as a fraction's
    rule."""
    size = style['font_size'] * scale(level)
    n = matrix.ncols
    aligned = matrix.kind == 'aligned'
    inner = max(level, 0)  # (TeX: an array's cells in text style)
    column_gap, row_gap, margin = size, 0, 0
    strut = 0.84 * size, 0.36 * size
    if matrix.kind in ('aligned', 'display'):
        row_gap = 0.3 * size
        if level <= 0:
            inner = DISPLAY
    elif matrix.kind == 'small':  # (amsmath's smallmatrix)
        inner += 1
        column_gap, row_gap, margin = 5 / 18 * size, 0.15 * size, size / 6
        strut = 0.45 * size, 0
    boxes = []
    for k, cell in enumerate(matrix.childs[1::2]):
        before = 'ord' if aligned and k % n % 2 else None  # (x &= y)
        boxes.append(math_list(cell, style, device, inner, foreign, before,
                               thin=True))
    rows = [boxes[k:k + n] for k in range(0, len(boxes), n)]
    widths = [max([row[c].width for row in rows if c < len(row)] + [0])
              for c in range(n)]
    vlines = rules(matrix.vlines, n)
    hlines = rules(matrix.hlines, len(rows))
    xs, x = [], margin + 0.5 * size * (vlines[0] != ' ')
    for c in range(n):
        xs.append(x)
        gap = column_gap
        if aligned:
            gap = 2 * size * (c % 2)
        x += widths[c] + gap
    right = xs[-1] + widths[-1] + margin + 0.5 * size * (vlines[-1] != ' ')
    part_size = style['font_size'] * scale(inner)
    lines, bottoms, y = [], [], 0  # the rows' baselines, bottoms
    depth = 0  # of the row before
    for row in rows:
        height = max(box.height for box in row)
        if lines:  # (tall rows don't touch: TeX's \lineskip)
            free = max(strut[0] - height, 0) + max(strut[1] - depth, 0)
            space = max(row_gap, 0.2 * part_size - free)
            bottoms[-1] += space / 2  # (a line in the middle)
            y += space
        y += max(height, strut[0])
        lines.append(y)
        depth = max(box.depth for box in row)
        y += max(depth, strut[1])
        bottoms.append(y)
    top = const('AXIS_HEIGHT', size) + y / 2  # (above the baseline)
    slots = []
    for k, box in enumerate(boxes):
        r, c = divmod(k, n)
        free = widths[c] - box.width
        x = xs[c] + {'l': 0, 'c': free / 2, 'r': free}[
            column_align(matrix, c)]
        slots.append((box, x, top - lines[r], part_size))
    t = const('FRACTION_RULE_THICKNESS', size)
    color = style.get('color', 'black')
    edges = [0] + [(xs[c - 1] + widths[c - 1] + xs[c]) / 2
                   for c in range(1, n)] + [right]

    def bar(width, height, line):
        box = BarBox(width, height, 0, color, device)
        box.dash = 0.25 * size * (line == ':')
        return box
    marks = [(bar(t, y, line), x - t / 2, top - y)
             for x, line in zip(edges, vlines) if line != ' ']
    marks += [(bar(right, t, line), 0, top - edge - t / 2)
              for edge, line in zip([0] + bottoms, hlines) if line != ' ']
    box = ElementBox(slots, marks, device, width=right, height=top,
                     depth=y - top)
    # the first separator at the left edge
    box.items[0] = (box.items[0][0], 0, box.items[0][2])
    return box


def formula_box(formula, style, device=None, foreign=None):
    """The FormulaBox of formula; style: the text style around it."""
    size = style['font_size']
    return FormulaBox([SepBox(size, device),
                       math_list(formula.childs[1],
                                 group_style(style, formula), device,
                                 group_level(formula, 0), foreign),
                       SepBox(size, device)], device)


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


def formula_png(elem, style, device, scale=4):
    """PNG data of a math element alone in the text as printed (without
    placeholders), on a transparent ground; scale: pixels per point."""
    import io
    import cairocffi as cairo
    from ..textmodel.texeltree import grouped
    from .texels import DisplayFormula
    if isinstance(elem, DisplayFormula):
        elem = MathGroup(elem.childs[1], mathstyle='display')
    elif not isinstance(elem, MathGroup) or elem.pos:
        elem = MathGroup(grouped([elem]))
    box = formula_box(elem, style, device)
    margin = 1  # (ink may stand out a little)
    width = box.width + 2 * margin
    height = box.height + box.depth + 2 * margin
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, round(width * scale),
                                 round(height * scale))
    ctx = cairo.Context(surface)
    ctx.scale(scale, scale)
    Box.printing = True
    try:
        box.draw(margin, margin, ctx)
    finally:
        Box.printing = False
    stream = io.BytesIO()
    surface.write_to_png(stream)
    return stream.getvalue()
