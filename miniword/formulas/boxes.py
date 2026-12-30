"""
The boxes of formulas, made by layout.py; breaking a formula across
lines.
"""

from ..textmodel.styles import updated_style
from ..layout.boxes import Box, SingleBox, HBox, TextBox
from ..layout.rect import Rect
from ..mdelements.raw import RawIconBox
from .chars import C, math_font, const, OPS, ROUNDHAND, math_char, \
    stylistic_glyph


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
        code = math_char(char, variant)
        self.gid = font.get_nominal_glyph(code) or 0
        if variant in ROUNDHAND and code != ord(char):
            self.gid = stylistic_glyph(code)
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
            axis = const('AXIS_HEIGHT', size)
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


class NameBox(HBox):
    """A name's characters (sin)."""

    def selected_span(self, i1, i2):
        widths = [box.width for box in self.childs]
        return sum(widths[:max(0, i1)]), sum(widths[:i2])


class PlaceholderBox(Box):
    """An empty place: a frame, no index; thin: a line, no width."""

    def __init__(self, size, device=None, thin=False):
        if device is not None:
            self.device = device
        self.width, self.height = 0.6 * size, 0.7 * size
        if thin:
            self.width = 0

    def __len__(self):
        return 0

    def draw(self, x, y, gc):
        # an aid for editing, not printed; its width stays, so that print
        # and screen have the same layout
        if self.printing:
            return
        if self.width:
            self.device.draw_rect(x, y, self.width, self.height, gc)
        else:
            self.device.draw_line(x, y, x, y + self.height, 0.5, gc,
                                  '#909090')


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

    def draw_selection(self, i1, i2, x, y, gc):
        """A band as tall as the content, at least as the cursor."""
        top, bottom = y, y + self.height + self.depth
        for _, _, x1, y1, box in self.iter_boxes(0, x, y):
            if isinstance(box, MathBox):
                rect = box.get_cursorrect(0, x1, y1, None)
                top, bottom = min(top, rect.y1), max(bottom, rect.y2)
        self.draw_band(i1, i2, x, y, top, bottom, gc)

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


class ScriptBox(MathList):
    """An index alone in the text: raised or lowered against the text's
    baseline; the position before it belongs to the text."""

    def can_leftappend(self):
        return False


class MarkBox(Box):
    """A box without an index."""

    def __init__(self, width, height, depth=0, color='black', device=None):
        if device is not None:
            self.device = device
        self.width, self.height, self.depth = width, height, depth
        self.color = color

    def __len__(self):
        return 0


class BarBox(MarkBox):
    """A filled rectangle; dash: the length of its dashes (0: solid)."""
    dash = 0

    def draw(self, x, y, gc):
        w, h = self.width, self.height
        on, start = self.dash or max(w, h), 0
        while start < max(w, h):  # (dashed: on, off, on ...)
            if w >= h:
                rect = x + start, y, min(on, w - start), h
            else:
                rect = x, y + start, w, min(on, h - start)
            self.device.fill_rect(*rect, self.color, gc)
            start += 2 * on


class StrokeBox(MarkBox):
    """A diagonal, up: from bottom left to top right."""
    up = True

    def draw(self, x, y, gc):
        y1, y2 = y, y + self.height + self.depth
        if self.up:
            y1, y2 = y2, y1
        self.device.draw_line(x, y1, x + self.width, y2, 1, gc, self.color)


class SignBox(MarkBox):
    """char stretched to at least need upwards (TTB) or sideways (LTR:
    as wide as its ink), the whole raised by lift; none (''): a small gap
    (\\nulldelimiterspace)."""
    lift = 0

    def __init__(self, char, need, size, color, device, direction='TTB'):
        MarkBox.__init__(self, 0.12 * size, 0, 0, color, device)
        self.size, self.glyphs = size, []
        if not char:
            return
        font = math_font()
        s = size / font.face.upem
        for gid, at in stretch(char, need / s, direction):
            x, y = (0, at) if direction == 'TTB' else (at, 0)
            self.glyphs.append((gid, x * s, y * s))
        inks = [(x, y, font.get_glyph_extents(gid))
                for gid, x, y in self.glyphs]
        self.height = max(y + e.y_bearing * s for _, y, e in inks)
        self.depth = -min(y + (e.y_bearing + e.height) * s
                          for _, y, e in inks)
        self.width = max(font.get_glyph_h_advance(gid) * s
                         for gid, _, _ in self.glyphs)
        if direction == 'LTR':
            left = min(x + e.x_bearing * s for x, _, e in inks)
            self.width = max(x + (e.x_bearing + e.width) * s
                             for x, _, e in inks) - left
            self.glyphs = [(gid, x - left, y) for gid, x, y in self.glyphs]

    def raised(self, lift):
        self.lift += lift
        self.height += lift
        self.depth -= lift

    def draw(self, x, y, gc):
        base = y + self.height - self.lift
        for gid, dx, dy in self.glyphs:
            self.device.draw_glyph(math_font(), gid, x + dx, base - dy,
                                   self.size, gc, self.color)


def stretch(char, need, direction):
    """The glyphs (gid, position) of char at least need (font units)
    tall or wide: the first variant that is, else the assembly of its
    parts (sideways before the variants: exactly as wide)."""
    font = math_font()
    gid = font.get_nominal_glyph(ord(char)) or 0
    parts, _ = font.get_math_glyph_assembly(gid, direction)
    gids = [gid]
    if direction == 'TTB' or not parts:
        gids += [v.glyph for v in font.get_math_glyph_variants(gid, direction)]
    for gid in gids:
        e = font.get_glyph_extents(gid)
        extent = -e.height if direction == 'TTB' else e.width
        if extent >= need:
            break
    if extent < need and parts:
        return assemble(parts, need, direction)
    return [(gid, 0)]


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


class ElementBox(MathList):
    """An element: its contents (slots), each followed by a separator,
    one before the first; marks: its signs and rules. Its width, height
    and depth may differ from the boxes'."""
    hidden = False

    def __init__(self, slots, marks=(), device=None, **extents):
        box, x, shift, size = slots[0]
        items = [(SepBox(size, device), x, shift)]
        for box, x, shift, size in slots:
            items += [(box, x, shift),
                      (SepBox(size, device), x + box.width, shift)]
        self.marks = list(marks)
        MathList.__init__(self, items + self.marks, device)
        for key, value in extents.items():
            setattr(self, key, value)

    def can_leftappend(self):
        return False

    def draw_selection(self, i1, i2, x, y, gc):
        Box.draw_selection(self, i1, i2, x, y, gc)  # (no band)

    def selected_span(self, i1, i2):
        if i1 > 0 or i2 < len(self):
            return None
        # (\mathrlap: wider than its width)
        return min([0] + [x for _, x, _ in self.items]), \
            max([self.width] + [x + box.width for box, x, _ in self.items])

    def draw(self, x, y, gc):
        if not self.hidden:
            MathList.draw(self, x, y, gc)

    def get_index(self, x, y):
        """In the nearest content."""
        found = [(sum(Rect(x1, y1, x1 + box.width,
                           y1 + box.height + box.depth).adist(x, y)),
                  j1, x1, y1, box)
                 for j1, _, x1, y1, box in self.iter_boxes(0, 0, 0)
                 if type(box) is MathList]
        _, j1, x1, y1, box = min(found, key=lambda item: item[0])
        return j1 + box.get_index(x - x1, y - y1)


def place_over(box, edge, gap, least=0):
    """The shift of box at least gap over edge."""
    return max(least, edge + gap + box.depth)


def place_under(box, edge, gap, least=0):
    """The shift of box at least gap under edge (both downwards)."""
    return -max(least, edge + gap + box.height)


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
