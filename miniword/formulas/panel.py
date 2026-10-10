"""
The Math panel (develnotes/math_properties_concept.md): inserting
formulas and their elements; Format: the properties of the selection
(index level, kind, variant, an operator's limits and size); below, the
element at the cursor and its settings (a root's degree).
"""

import wx
from ..ui.sidepanel import SidePanel
from ..ui.design import make_panel, add_section, add_row, \
    flat_button, Card
from ..ui.flatbutton import FlatButton
from ..ui.colours import colours
from ..mdelements.panel import hint
from ..textmodel.utils import iter_leafes, get_path
from .formula import MathGroup, Fraction, Root, MATH, is_script
from .commands import container_at, step_index, index_target, \
    insert_formula, insert_integral, insert_fraction, insert_root, \
    set_degree, ungroup

# the choices of Format: property, its values (the first the default)
CHOICES = {
    'mathkind': [('variable', "Variable"), ('name', "Name"),
                 ('text', "Text")],
    'mathvariant': [('auto', "Auto"), ('normal', "Normal"),
                    ('italic', "Italic"), ('bold', "Bold"),
                    ('bold-italic', "Bold italic"),
                    ('double-struck', "Double-struck"),
                    ('script', "Script"), ('fraktur', "Fraktur"),
                    ('sans-serif', "Sans-serif"),
                    ('monospace', "Monospace")],
    'limits': [('auto', "Auto"), ('beside', "Beside"),
               ('over', "Over/under")],
    'opsize': [('normal', "Normal"), ('large', "Large")]}

# key (icons/math_<key>.svg): caption, tooltip, insert command
INSERTS = {'formula': ("Formula", "Insert a formula", insert_formula),
           'integral': ("Integral", "Insert an integral",
                        insert_integral),
           'fraction': ("Fraction", "Insert a fraction (the selection "
                        "becomes its numerator)", insert_fraction),
           'root': ("Root", "Insert a root (the selection becomes its "
                    "radicand)", insert_root)}

NAMES = {Fraction: "Fraction", Root: "Root"}


def group_name(group, in_math):
    """A group's name by where it is."""
    if group.level > 0:
        return "Superscript"
    if group.level < 0:
        return "Subscript"
    if in_math:
        return "Group"
    return "Formula"


def element_name(editor, j1, j2):
    """The name of the innermost element holding [j1, j2], or None."""
    name = None
    for i1, i2, node in get_path(editor.target.texel, j1):
        if not (isinstance(node, MATH) and i1 < j1 and j2 < i2):
            continue
        if isinstance(node, MathGroup):
            name = group_name(node, name is not None)
        else:
            name = NAMES[type(node)]
    return name


def selected_values(editor, key):
    """The values of the character property key in the selection;
    without one: of the next input."""
    default = CHOICES[key][0][0]
    j1, j2 = sorted(editor.selection)
    if j1 == j2:
        return {editor.get_current_style().get(key, default)}
    values = set()  # (the selection may cross container borders)
    for i1, i2, elem in iter_leafes(editor.target.texel, j1, True):
        if i1 >= j2:
            break
        if elem.is_text:
            values.add(elem.style.get(key, default))
    return values


class MathPanel(SidePanel):

    def __init__(self, parent, frame):
        SidePanel.__init__(self, parent)
        self.editor = frame.editor
        self.add_model(self.editor)
        self.create()

    def create(self):
        sizer = make_panel(self, "MATH")
        dip = self.FromDIP
        add_section("Insert", self, sizer)
        palette = wx.WrapSizer(wx.HORIZONTAL)
        self.buttons = {}
        for key, (caption, tip, insert) in INSERTS.items():
            # as in the Elements panel
            button = FlatButton(self, caption, size=(dip(50), dip(50)),
                                icon='math_%s.svg' % key)
            button.icon_size = (26, 26)
            colours.set(button, 'colour_icon', 'IconGrey')
            button.SetFont(button.GetFont().Scaled(0.85))
            button.SetToolTip(tip)
            button.Bind(wx.EVT_BUTTON,
                        lambda event, f=insert: f(self.editor))
            palette.Add(button, 0, wx.ALL, dip(2))
            self.buttons[key] = button
        sizer.Add(palette, 0, wx.TOP, dip(5))

        # range properties: on the selection, in a formula only
        # (develnotes/math_properties_concept.md)
        sizer.AddSpacer(dip(16))
        add_section("Format", self, sizer)
        # the index position; the arrows also wrap a selection
        label = wx.StaticText(self, label="Index")
        self.level = wx.TextCtrl(self, size=(100, -1))
        self.level.SetEditable(False)
        self.down = flat_button(self, "\u2193", (dip(24), dip(24)))
        self.up = flat_button(self, "\u2191", (dip(24), dip(24)))
        self.down.SetToolTip("Lower: subscript")
        self.up.SetToolTip("Raise: superscript")
        self.down.Bind(wx.EVT_BUTTON, lambda event: self.on_level(-1))
        self.up.Bind(wx.EVT_BUTTON, lambda event: self.on_level(1))
        add_row(sizer, label, self.level, self.down, self.up)
        self.format_controls = [label, self.level, self.down, self.up]
        # kind: variable (italic), name (sin: upright, one atom), text;
        # variant: the glyphs (bold, double-struck ...); an operator's
        # limits and size
        self.choices = {}
        for key, caption in (('mathkind', "Kind"),
                             ('mathvariant', "Variant"),
                             ('limits', "Limits"), ('opsize', "Size")):
            label = wx.StaticText(self, label=caption)
            choice = wx.Choice(self, choices=[name for _, name
                                              in CHOICES[key]])
            choice.Bind(wx.EVT_CHOICE,
                        lambda event, key=key: self.on_choice(key))
            add_row(sizer, label, choice)
            self.choices[key] = choice
            self.format_controls += [label, choice]

        sizer.AddSpacer(dip(16))
        add_section("Configure current element", self, sizer)
        sizer.AddSpacer(dip(4))
        card = self.card = Card(self)
        sizer.Add(card, 0, wx.EXPAND | wx.TOP | wx.LEFT | wx.RIGHT, dip(2))
        content = card.sizer
        self.current = wx.StaticText(card)
        self.current.SetFont(self.current.GetFont().Bold())
        content.Add(self.current, 0, wx.BOTTOM, dip(6))
        content.Add(wx.StaticLine(card), 0, wx.EXPAND | wx.BOTTOM, dip(6))
        # a root: its degree on or off (off: removed with its content)
        self.degree_row = wx.BoxSizer(wx.HORIZONTAL)
        self.degree = wx.CheckBox(card)
        self.degree.Bind(wx.EVT_CHECKBOX, lambda event: set_degree(
            self.editor, self.degree.GetValue()))
        self.degree_row.Add(wx.StaticText(card, label="Degree"), 1,
                            wx.ALIGN_CENTER_VERTICAL)
        self.degree_row.Add(self.degree, 0, wx.ALIGN_CENTER_VERTICAL)
        content.Add(self.degree_row, 0, wx.EXPAND)
        # a group: ungrouped, its content stays
        self.ungroup = flat_button(card, "Ungroup", size=(-1, dip(24)))
        self.ungroup.Bind(wx.EVT_BUTTON,
                          lambda event: ungroup(self.editor))
        content.Add(self.ungroup, 0, wx.EXPAND)
        self.no_settings = hint(card, "No settings.")
        content.Add(self.no_settings, 0)
        self.hint = hint(card, "Place the cursor in a formula or a math "
                         "element to see it here, with its settings.")
        content.Add(self.hint, 0)

    def update(self):
        editor = self.editor
        j1, j2 = sorted(editor.selection)
        in_formula = container_at(editor, MATH, j1, j2) is not None
        group = container_at(editor, MathGroup, j1, j2)
        name = element_name(editor, j1, j2)
        self.current.SetLabel(name or "\u2013")
        root = container_at(editor, Root, j1, j2)
        if root:
            self.degree.SetValue(root[1].degree is not None)
        self.degree_row.ShowItems(name == "Root")
        innermost = container_at(editor, MATH, j1, j2)
        is_group = innermost is not None \
            and isinstance(innermost[1], MathGroup)
        self.ungroup.Show(is_group)
        if group and is_script(group[1]):
            self.level.ChangeValue(group_name(group[1], True))
        elif in_formula:
            self.level.ChangeValue("None")
        else:
            self.level.ChangeValue('')
        for key, choice in self.choices.items():
            values = selected_values(editor, key)
            choice.SetSelection(wx.NOT_FOUND)  # mixed
            if len(values) == 1 and in_formula:
                keys = [value for value, _ in CHOICES[key]]
                choice.SetSelection(keys.index(values.pop()))
        for control in self.format_controls:
            control.Enable(in_formula)
        target = index_target(editor)  # (its level at the limit)
        if target and target[1].level > 0:
            self.up.Enable(False)
        if target and target[1].level < 0:
            self.down.Enable(False)
        self.no_settings.Show(in_formula and name == "Fraction")
        self.hint.Show(not in_formula)
        self.card.Layout()
        self.Layout()

    def on_choice(self, key):
        value = CHOICES[key][self.choices[key].GetSelection()][0]
        editor = self.editor
        if editor.has_selection():
            editor.set_properties(**{key: value})
        else:  # the next input
            editor.current_style = dict(editor.get_current_style(),
                                        **{key: value})
        self.update()

    def on_level(self, delta):
        step_index(self.editor, delta)
        self.update()
