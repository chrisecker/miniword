# -*- coding. utf-8 -*-

"""
Conceptual notes and open questions:

List values (i.e. indent_levels) are still conceptually problematic.

- Should they be treated as if there were 10 distinct values
  like indent_01, indent_02, ...?
- What constitutes an override — a single value or the entire list?

This issue arises for:
- offsets
- marker
- marker_pos
- marker_alignment
- numbering_style


This module consolidates style computation. The goal is to decouple
other modules from implementation details so the style model can be
changed easily.

A known issue with the current implementation is that text formatting
(styling) is not distinguished from paragraph layout parameters
(alignment, indent, ...). As a result, every box ends up with its own
dict containing many entries.

A cleaner approach might be to store only text formatting attributes
directly in ParStyle, and keep layout parameters in a separate
attribute.
"""

from .units import cm

n_levels = 9  # 0–8, displayed as 1–9

# vertical_position superscript/subscript: the font size scaled, the
# baseline raised/lowered by a part of that size (also an index alone in
# the text, formulas/formula.py)
VPOS_SCALE = 0.65
VPOS_RAISE = 0.3
VPOS_LOWER = 0.2

defaultbullets = ("▪", "•", "◦", "–")


text_default = {
    "font_family":  "Arial",
    "font_size":    12,
    "bold":         False,
    "italic":       False,
    "underline":    False,
    "strike":       False,
    "href":         "",
    "color":        "black",
    "bgcolor":      "white",
    # "letter_spacing":    0,        # normal
    "vertical_position": "normal",  # normal / superscript / subscript
    "mathkind":     "variable",     # in formulas: variable / name / text
    "mathvariant":  "auto",         # in formulas: auto / bold / ...
}

structure_default = {                
    "paragraph_type":  "normal",     # normal / list / numbered / continued
    "fixed_indent":    None,         # None = free, 0–8 = fixed at that level
    "indent_levels":   tuple(i * cm for i in range(n_levels)),
    "first_line_indent": 0,          # hanging indent: use negative values
    "right_indent":    0,            # distance from the right text edge
    "list_indent":      1 * cm,      # extra indent applied to list/numbered paragraphs
    "marker":          defaultbullets + ("–",) * (n_levels-len(defaultbullets)),
    "marker_pos":      (-0.8 * cm,) * n_levels,
    # "marker_alignment": ('right',) * n_levels,
    "marker_size":     (1,) * n_levels,
    "marker_color":    ("black",) * n_levels,
    "numbering_style": ("1.",) * n_levels,  # e.g. "1.", "1.1", "a."
    "start_number":    None,               # None or int (for numbered lists)
    "counter":         "item",             # item / section
}

layout_default = {
    "alignment":         "left",    # left / center / right / justify
    "space_before":      0,         # in pt
    "space_after":       0,         # in pt
    "line_spacing":      1.0,       # 1 = single spacing
    # "min_line_height": None,
    # "keep_together":   False,
    # "tab_stops":       ...,       # TODO

    "page_break_before": False,     # start on a new page
    "keep_with_next":       False,  # on the same page as the next paragraph
    # "keep_lines_together":  False, # prevent paragraph from breaking across pages
    "widow_orphan_control": True,  # no single line alone at a page break
    "hyphenate":            True,  # switch hyphenation off, e.g. headings
    # "border_top":           None,  # top border
    # "border_bottom":        None,  # bottom border
    "block_color":          None,   # paragraph background color
    # Frame of a block (consecutive paragraphs with equal block style):
    # the text stays at its indents, background and line grow outward.
    "block_offset":         0,      # distance text - background/line
    "block_border_width":   0,      # line width, 0 = no line
    "block_border_color":   "black",
    "block_border_sides":   "tblr", # lines top/bottom/left/right
    # a container's box (a code block): space above and below its row
    "block_margin":         0,
    # Quotes, independent of the style: their depth (0: no quote); per
    # level the text moves in by quote_indent, and a bar (and a ground)
    # runs along the consecutive paragraphs of that depth or deeper
    "quote_level":          0,
    "quote_indent":         0.5 * cm,
    "quote_bar_width":      3,      # 0: no bar
    "quote_bar_color":      "#d0d7de",
    "quote_color":          None,   # ground
}

other_default = {
    "role":        None,    # semantic role for export (e.g. markdown)
}


# Keys that live exclusively on individual paragraphs and must never be
# promoted to base styles or treated as style overrides (no red triangle).
PARAGRAPH_ONLY_KEYS = frozenset({'start_number'})


style_default = {
    **text_default,
    **structure_default,
    **layout_default,
    **other_default,
}


def updated(default, *styles):
    """Merges dicts by updating from left to right."""
    r = default.copy()
    for s in styles:
        r.update(s)
    return r


# The normal style of a new document (role 'normal': for paragraphs
# without base). Line spacing and the space after a paragraph follow
# LibreOffice's "Text Body" (115 %, 0.25 cm): single spacing (1.0) is the
# font's own line distance, which looks tight.
normal = updated(
    text_default,
    structure_default,
    layout_default,
    other_default,
    dict(name="Normal", role="normal", line_spacing=1.15, space_after=7),
)

h0 = updated(normal, dict(name="Heading 1", role="h1", font_size=18, bold=True,
                          page_break_before=True))
h1 = updated(normal, dict(name="Heading 2", role="h2", font_size=16, bold=True,
                          color="red"))
h2 = updated(normal, dict(name="Heading 3", role="h3", font_size=14, bold=True))
h3 = updated(normal, dict(name="Heading 4", role="h4", font_size=12, bold=True))

def test_00():
    assert (21*cm - 595.27) < 0.1
    
def test_01():
    from .stylesheet import testsheet
    assert testsheet.get('normal')['font_size'] == 12


def test_02():
    "Defaults of the paragraph and block properties as in docs/txl_format.md"
    expected = dict(
        widow_orphan_control=True, right_indent=0,
        block_color=None, block_offset=0, block_border_width=0,
        block_border_color="black", block_border_sides="tblr")
    for key, value in expected.items():
        assert style_default[key] == value, key
    assert 'block_padding' not in style_default
    assert 'widow_control' not in style_default
    assert 'orphan_control' not in style_default
