"""
The Math panel (develnotes/math_properties_concept.md): inserting
formulas and their elements; the math box at the cursor (the innermost
group: its index level, ungrouping) and the properties of the selection
(kind, variant, an operator's limits and size); the element at the
cursor (the innermost fraction, root or brackets: a root's degree,
the brackets' characters and height, shown only there). The rows of the
math box stay, disabled where they don't apply.
"""

import wx
from ..ui.sidepanel import SidePanel
from ..ui.design import make_panel, add_section, add_row, \
    flat_button, section_label
from ..ui.flatbutton import FlatButton
from ..ui.colours import colours
from ..textmodel.utils import iter_leafes, get_path
from ..textmodel.styles import updated_style
from .formula import MathGroup, Fraction, Root, Fence, MATH, is_script, \
    GROUP_DEFAULTS
from .commands import container_at, step_index, index_target, \
    insert_formula, insert_integral, insert_fraction, insert_root, \
    insert_fence, set_degree, set_fence, make_group, ungroup, group_value, \
    set_group, content_selected, selected_texel

# the choices: a group's attribute (kind, variant) or a character
# property (limits, opsize), its values (the first the default)
CHOICES = {
    'kind': [('variable', "Variable"), ('name', "Name"),
             ('text', "Text")],
    'variant': [('auto', "Auto"), ('normal', "Normal"),
                ('italic', "Italic"), ('bold', "Bold"),
                ('bold-italic', "Bold italic"),
                ('double-struck', "Double-struck"),
                ('script', "Script"), ('fraktur', "Fraktur"),
                ('sans-serif', "Sans-serif"), ('monospace', "Monospace")],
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
                    "radicand)", insert_root),
           'brackets': ("Brackets", "Insert brackets (the selection "
                        "becomes their content)", insert_fence)}

# the settings of brackets: attribute: label, its values (as in the
# file), shown as they are but these
FENCE_CHOICES = {
    'left': ("Left", list('([{\u27e8|\u2016\u230a\u2308') + ['']),
    'right': ("Right", list(')]}\u27e9|\u2016\u230b\u2309') + ['']),
    'size': ("Height", ['auto', 'normal', 'big', 'Big', 'bigg', 'Bigg'])}
LABELS = {'': "None", 'auto': "Auto", 'normal': "Normal"}

NAMES = {Fraction: "Fraction", Root: "Root", Fence: "Brackets"}
ELEMENTS = tuple(NAMES)
NONE = "<None>"


def group_name(group, in_math):
    """A group's name by where it is."""
    if group.level > 0:
        return "Superscript"
    if group.level < 0:
        return "Subscript"
    if in_math:
        return "Group"
    return "Formula"


def names_at(editor, j1, j2):
    """The names of the math box (the innermost group) and of the
    element (the innermost fraction, root or brackets) holding [j1, j2];
    NONE: none."""
    box = element = NONE
    in_math = False
    for i1, i2, node in get_path(editor.target.texel, j1):
        if not (isinstance(node, MATH) and i1 < j1 and j2 < i2):
            continue
        if isinstance(node, MathGroup):
            box = group_name(node, in_math)
        else:
            element = NAMES[type(node)]
        in_math = True
    return box, element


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

        # the math box at the cursor; range properties: on the
        # selection, in a formula only (math_properties_concept.md)
        sizer.AddSpacer(dip(6))
        self.box_heading = section_label("", self)
        sizer.Add(self.box_heading, 0, wx.EXPAND | wx.TOP, dip(10))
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
        # Group: the selection; Ungroup: a group's whole content selected
        label = wx.StaticText(self, label="Group")
        self.group = flat_button(self, "Group", (dip(70), dip(24)))
        self.group.Bind(wx.EVT_BUTTON,
                        lambda event: make_group(self.editor))
        self.ungroup = flat_button(self, "Ungroup", (dip(70), dip(24)))
        self.ungroup.Bind(wx.EVT_BUTTON,
                          lambda event: ungroup(self.editor))
        add_row(sizer, label, self.group, self.ungroup)
        self.format_controls.append(label)
        # the box's kind: variable (italic), name (sin: upright, one
        # atom), text; its variant: the glyphs (bold, double-struck ...);
        # an operator's limits and size
        self.choices = {}
        for key, caption in (('kind', "Kind"), ('variant', "Variant"),
                             ('limits', "Limits"), ('opsize', "Size")):
            label = wx.StaticText(self, label=caption)
            choice = wx.Choice(self, choices=[name for _, name
                                              in CHOICES[key]])
            choice.Bind(wx.EVT_CHOICE,
                        lambda event, key=key: self.on_choice(key))
            add_row(sizer, label, choice)
            self.choices[key] = choice
            self.format_controls += [label, choice]

        # the element at the cursor: a root's degree on or off (off:
        # removed with its content)
        sizer.AddSpacer(dip(6))
        self.element_heading = section_label("", self)
        sizer.Add(self.element_heading, 0, wx.EXPAND | wx.TOP, dip(10))
        self.degree_label = wx.StaticText(self, label="Degree")
        self.degree = wx.CheckBox(self)
        self.degree.Bind(wx.EVT_CHECKBOX, lambda event: set_degree(
            self.editor, self.degree.GetValue()))
        add_row(sizer, self.degree_label, self.degree)
        # brackets: left, right, height
        self.fence_rows = {}  # key: (label, choice)
        for key, (caption, values) in FENCE_CHOICES.items():
            label = wx.StaticText(self, label=caption)
            choice = wx.Choice(self, choices=[LABELS.get(value, value)
                                              for value in values])
            choice.Bind(wx.EVT_CHOICE,
                        lambda event, key=key: self.on_fence(key))
            add_row(sizer, label, choice)
            self.fence_rows[key] = label, choice

    def update(self):
        editor = self.editor
        j1, j2 = sorted(editor.selection)
        in_formula = container_at(editor, MATH, j1, j2) is not None
        group = container_at(editor, MathGroup, j1, j2)
        box, element = names_at(editor, j1, j2)
        self.box_heading.SetLabel("Math box: " + box)
        self.element_heading.SetLabel("Element: " + element)
        found = container_at(editor, ELEMENTS, j1, j2)
        elem = None
        if found:
            elem = found[1]
        is_root, is_fence = isinstance(elem, Root), isinstance(elem, Fence)
        self.degree.SetValue(is_root and elem.degree is not None)
        self.degree.Show(is_root)
        self.degree_label.Show(is_root)
        for key, (label, choice) in self.fence_rows.items():
            label.Show(is_fence)
            choice.Show(is_fence)
            if is_fence:
                values = FENCE_CHOICES[key][1]
                choice.SetSelection(values.index(getattr(elem, key)))
        if group and is_script(group[1]):
            self.level.ChangeValue(group_name(group[1], True))
        elif in_formula:
            self.level.ChangeValue("None")
        else:
            self.level.ChangeValue('')
        for key, choice in self.choices.items():
            if key in GROUP_DEFAULTS:
                values = {group_value(editor, key)}
            else:
                values = selected_values(editor, key)
            choice.SetSelection(wx.NOT_FOUND)  # mixed
            if len(values) == 1 and in_formula:
                keys = [value for value, _ in CHOICES[key]]
                choice.SetSelection(keys.index(values.pop()))
        for control in self.format_controls:
            control.Enable(in_formula)
        # Group not across container borders, nor a group's whole
        # content ({{x}})
        whole = content_selected(editor) is not None
        self.group.Enable(in_formula and j1 < j2 and not whole
                          and selected_texel(editor) is not None)
        self.ungroup.Enable(whole)
        target = index_target(editor)  # (its level at the limit)
        if target and target[1].level > 0:
            self.up.Enable(False)
        if target and target[1].level < 0:
            self.down.Enable(False)
        self.Layout()

    def on_choice(self, key):
        value = CHOICES[key][self.choices[key].GetSelection()][0]
        editor = self.editor
        if key in GROUP_DEFAULTS:
            set_group(editor, key, value)
        elif editor.has_selection():
            editor.set_properties(**{key: value})
        else:  # the next input
            editor.current_style = updated_style(
                editor.get_current_style(), {key: value})
        self.update()

    def on_fence(self, key):
        values = FENCE_CHOICES[key][1]
        choice = self.fence_rows[key][1]
        set_fence(self.editor, **{key: values[choice.GetSelection()]})
        self.update()

    def on_level(self, delta):
        step_index(self.editor, delta)
        self.update()
