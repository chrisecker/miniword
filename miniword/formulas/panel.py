"""
The Math panel: inserting formulas and their elements; the path of the
math elements at the cursor (a click selects one's content) and the
settings of the innermost one - only its rows.
"""

import wx
from ..ui.sidepanel import SidePanel
from ..ui.design import make_panel, add_section, add_row, \
    flat_button, muted_button
from ..ui.flatbutton import FlatButton
from ..ui.buttonbar import ButtonBar, EVT_BUTTONBAR
from ..ui.colours import colours
from ..textmodel.utils import get_path
from .texels import MathGroup, Fraction, Root, Fence, Accent, Enclose, \
    Delimiter, Matrix, DisplayFormula, MATH
from .chars import points
from .commands import container_at, delimiter_at, sorted_selection, \
    set_pos, insert_formula, insert_integral, insert_fraction, \
    insert_root, insert_fence, insert_matrix, matrix_cell, insert_row, \
    delete_row, insert_column, delete_column, set_column_align, aligns, \
    insert_display, set_degree, set_attributes, make_group, ungroup, \
    group_value, set_group, content_selected, selected_texel

# a group's attributes: their values (the first the default)
CHOICES = {
    'kind': [('variable', "Variable"), ('name', "Name"),
             ('text', "Text")],
    'variant': [('auto', "Auto"), ('normal', "Normal"),
                ('italic', "Italic"), ('bold', "Bold"),
                ('bold-italic', "Bold italic"),
                ('double-struck', "Double-struck"),
                ('script', "Script"), ('roundhand', "Roundhand"),
                ('fraktur', "Fraktur"), ('sans-serif', "Sans-serif"),
                ('sans-serif-italic', "Sans-serif italic"),
                ('bold-script', "Bold script"),
                ('bold-roundhand', "Bold roundhand"),
                ('bold-fraktur', "Bold fraktur"),
                ('bold-sans-serif', "Bold sans-serif"),
                ('sans-serif-bold-italic', "Bold sans-serif italic"),
                ('monospace', "Monospace")],
    'mathstyle': [('auto', "Auto"), ('display', "Display"),
                  ('text', "Text"), ('script', "Script"),
                  ('scriptscript', "Scriptscript")]}

# key (icons/math_<key>.svg): caption, tooltip, insert command
INSERTS = {'formula': ("Formula", "Insert a formula", insert_formula),
           'display': ("Display", "Insert a displayed formula (the "
                       "selection becomes its content)", insert_display),
           'group': ("Group", "Make the selection a group", make_group),
           'integral': ("Integral", "Insert an integral",
                        insert_integral),
           'fraction': ("Fraction", "Insert a fraction (the selection "
                        "becomes its numerator)", insert_fraction),
           'root': ("Root", "Insert a root (the selection becomes its "
                    "radicand)", insert_root),
           'brackets': ("Brackets", "Insert brackets (the selection "
                        "becomes their content)", insert_fence),
           'matrix': ("Matrix", "Insert a 2x2 matrix (the selection "
                      "becomes its first cell)", insert_matrix)}

# the settings of brackets: attribute: label, its values (as in the
# file), shown as they are but these; each bracket on both sides (LaTeX:
# \left] ... \right[), others (from LaTeX) without a choice
OPENING, CLOSING = '([{\u27e8\u230a\u2308', ')]}\u27e9\u230b\u2309'
FENCE_CHOICES = {
    'left': ("Left", list(OPENING + '|\u2016' + CLOSING) + ['']),
    'right': ("Right", list(CLOSING + '|\u2016' + OPENING) + ['']),
    'size': ("Height", ['auto', 'normal', 'big', 'Big', 'bigg', 'Bigg'])}
LABELS = {'': "None", 'auto': "Auto", 'normal': "Normal"}
# the settings of a bracket alone (row: delimiter_<attribute>): label,
# [(value, shown)]
DELIMITER_CHOICES = {
    'char': ("Bracket", [(char, char) for char
                         in OPENING + CLOSING + '|\u2016/\\']),
    'size': ("Height", [(size, size) for size
                        in ('big', 'Big', 'bigg', 'Bigg')]),
    'side': ("Role", [('', "Ordinary"), ('l', "Opening"),
                      ('r', "Closing"), ('m', "Relation")])}

# a matrix's panel rows Row and Column (row matrix_<key>): label, their
# buttons Insert and Delete - command, tooltip
MATRIX_BUTTONS = {
    'row': ("Row", ((insert_row, "Insert a row under the cursor's"),
                    (delete_row, "Delete the cursor's row"))),
    'column': ("Column", ((insert_column, "Insert a column right of the "
                           "cursor's"),
                          (delete_column, "Delete the cursor's column")))}
ALIGNS = [('l', "Left"), ('c', "Center"), ('r', "Right")]
NOTATIONS = [('boxed', "Box"), ('cancel', "Strike /"),
             ('bcancel', "Strike \\"), ('xcancel', "Strike X"),
             ('phantom', "Phantom"), ('hphantom', "Phantom width"),
             ('vphantom', "Phantom height"), ('smash', "Smash"),
             ('smash[t]', "Smash top"), ('smash[b]', "Smash bottom"),
             ('mathllap', "Overlap left"), ('mathrlap', "Overlap right"),
             ('mathclap', "Overlap both")]
KINDS = [('matrix', "Matrix"), ('aligned', "Aligned")]
# where a group's indices go in display style (MathGroup.limits)
LIMITS = [(None, "Auto"), (True, "Over, under"), (False, "Beside")]

# a group's positions (icons/math_<pos>.svg): pos, its name; none
# pressed: on the baseline
POSITION_NAMES = {'sup': "Superscript", 'sub': "Subscript",
                  'over': "Over", 'under': "Under",
                  'presup': "Presuperscript", 'presub': "Presubscript"}

NAMES = {Fraction: "Fraction", Root: "Root", Fence: "Brackets",
         Accent: "Accent", Enclose: "Enclosure", Delimiter: "Bracket",
         Matrix: "Matrix",
         DisplayFormula: "Display"}

# the rows shown for the innermost element
ROWS = {MathGroup: ('position', 'kind', 'variant', 'mathstyle', 'limits',
                    'ungroup'),
        Fraction: ('bar',), Root: ('degree',), Fence: tuple(FENCE_CHOICES),
        Delimiter: tuple('delimiter_' + key for key in DELIMITER_CHOICES),
        Matrix: ('matrix_row', 'matrix_column', 'matrix_align',
                 'matrix_kind'),
        Enclose: ('notation', 'lift'),
        DisplayFormula: ('number', 'label')}


def group_name(group, in_math):
    """A group's name by where it is."""
    if group.pos:
        return POSITION_NAMES[group.pos]
    if in_math:
        return "Group"
    return "Formula"


def select_value(choice, values, value):
    """Select value of values in choice; another one (from LaTeX):
    none."""
    k = values.index(value) if value in values else wx.NOT_FOUND
    choice.SetSelection(k)


def math_path(editor):
    """[(i1, i2, name)] of the math elements holding the selection, the
    outermost first; last a bracket alone at it (delimiter_at)."""
    j1, j2 = sorted_selection(editor)
    path = []
    for i1, i2, node in get_path(editor.target.texel, j1):
        if not (isinstance(node, MATH) and i1 < j1 and j2 < i2):
            continue
        if isinstance(node, MathGroup):
            name = group_name(node, bool(path))
        else:
            name = NAMES[type(node)]
        path.append((i1, i2, name))
    found = delimiter_at(editor)
    if found:
        path.append((found[0], found[0] + 1, NAMES[Delimiter]))
    return path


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
        palette = wx.WrapSizer(wx.HORIZONTAL, 0)  # (not stretched)
        self.buttons = {}
        for key, (caption, tip, insert) in INSERTS.items():
            # as in the Elements panel
            button = FlatButton(self, caption, size=(dip(47), dip(50)),
                                icon='math_%s.svg' % key)
            button.icon_size = (26, 26)
            colours.set(button, 'colour_icon', 'IconGrey')
            button.SetFont(button.GetFont().Scaled(0.85))
            button.SetToolTip(tip)
            button.Bind(wx.EVT_BUTTON,
                        lambda event, f=insert: f(self.editor))
            palette.Add(button)
            self.buttons[key] = button
        sizer.Add(palette, 0, wx.TOP, dip(5))

        sizer.AddSpacer(dip(16))
        self.path = wx.WrapSizer(wx.HORIZONTAL, 0)  # (not stretched)
        sizer.Add(self.path, 0, wx.EXPAND)
        self.crumbs = []  # (separator, button), reused
        self.spans = []  # (i1, i2) of the elements in the path
        self.hint = wx.StaticText(self, label="Not in a formula")
        colours.set(self.hint, 'ForegroundColour', 'GRAYTEXT')
        sizer.Add(self.hint, 0, wx.ALL, dip(5))

        width = dip(140)  # (the choices and buttons alike)
        self.rows = {}  # key: (label, control)
        self.position = ButtonBar(self, toggle=True)
        for key, tip in POSITION_NAMES.items():
            self.position.add(key, 'math_%s.svg' % key)
            self.position.buttons[key].SetToolTip(tip)
        self.position.Bind(EVT_BUTTONBAR,
                           lambda event: self.on_position(event.name))
        label = wx.StaticText(self, label="Position")
        sizer.Add(label, 0, wx.ALL, dip(5))  # (beside it: too wide)
        sizer.Add(self.position, 0, wx.LEFT | wx.BOTTOM, dip(5))
        self.rows['position'] = label, self.position
        self.choices = {}
        for key, caption in (('kind', "Kind"), ('variant', "Variant"),
                             ('mathstyle', "Math style")):
            choice = wx.Choice(self, size=(width, -1), choices=[
                name for _, name in CHOICES[key]])
            choice.Bind(wx.EVT_CHOICE,
                        lambda event, key=key: self.on_choice(key))
            self.add_setting(sizer, key, caption, choice)
            self.choices[key] = choice
        self.limits = wx.Choice(self, size=(width, -1), choices=[
            name for _, name in LIMITS])
        self.limits.SetToolTip("Where the indices after the group go in "
                               "a displayed formula")
        self.limits.Bind(wx.EVT_CHOICE, lambda event: self.on_command(
            set_group, 'limits', LIMITS[self.limits.GetSelection()][0]))
        self.add_setting(sizer, 'limits', "Limits", self.limits)
        self.ungroup = flat_button(self, "Ungroup", (width, dip(24)))
        self.ungroup.SetToolTip("The selected group's content stays")
        self.ungroup.Bind(wx.EVT_BUTTON, lambda event: ungroup(self.editor))
        self.add_setting(sizer, 'ungroup', "", self.ungroup)
        # (off: the degree removed with its content)
        self.degree = wx.CheckBox(self)
        self.degree.Bind(wx.EVT_CHECKBOX, lambda event: set_degree(
            self.editor, self.degree.GetValue()))
        self.add_setting(sizer, 'degree', "Degree", self.degree)
        self.bar = wx.CheckBox(self)  # (off: as \atop, \binom)
        self.bar.Bind(wx.EVT_CHECKBOX, lambda event: set_attributes(
            self.editor, Fraction, bar=self.bar.GetValue()))
        self.add_setting(sizer, 'bar', "Bar", self.bar)
        self.fence_choices = {}
        for key, (caption, values) in FENCE_CHOICES.items():
            choice = wx.Choice(self, size=(width, -1), choices=[
                LABELS.get(value, value) for value in values])
            choice.Bind(wx.EVT_CHOICE,
                        lambda event, key=key: self.on_fence(key))
            self.add_setting(sizer, key, caption, choice)
            self.fence_choices[key] = choice
        self.delimiter_choices = {}
        for key, (caption, values) in DELIMITER_CHOICES.items():
            choice = wx.Choice(self, size=(width, -1), choices=[
                shown for _, shown in values])
            choice.Bind(wx.EVT_CHOICE,
                        lambda event, key=key: self.on_delimiter(key))
            self.add_setting(sizer, 'delimiter_' + key, caption, choice)
            self.delimiter_choices[key] = choice
        self.matrix_buttons = {}  # key: (insert, delete)
        for key, (caption, commands) in MATRIX_BUTTONS.items():
            pair = wx.Panel(self)  # (shown and hidden together)
            pair_sizer = wx.BoxSizer(wx.HORIZONTAL)
            buttons = []
            for label, (command, tip) in zip(("Insert", "Delete"),
                                             commands):
                button = flat_button(pair, label,
                                     ((width - dip(4)) // 2, dip(24)))
                button.SetToolTip(tip)
                button.Bind(wx.EVT_BUTTON, lambda event, f=command:
                            self.on_command(f))
                pair_sizer.Add(button, 0, wx.RIGHT, dip(4))
                buttons.append(button)
            pair.SetSizer(pair_sizer)
            self.add_setting(sizer, 'matrix_' + key, caption, pair)
            self.matrix_buttons[key] = buttons
        self.matrix_align = wx.Choice(self, size=(width, -1), choices=[
            name for _, name in ALIGNS])
        self.matrix_align.SetToolTip("The alignment of the cursor's column")
        self.matrix_align.Bind(wx.EVT_CHOICE, lambda event: self.on_command(
            set_column_align,
            ALIGNS[self.matrix_align.GetSelection()][0]))
        self.add_setting(sizer, 'matrix_align', "Align", self.matrix_align)
        self.matrix_kind = wx.Choice(self, size=(width, -1), choices=[
            name for _, name in KINDS])
        self.matrix_kind.SetToolTip("Aligned: pairs of columns, right and "
                                    "left aligned, as equations")
        self.matrix_kind.Bind(wx.EVT_CHOICE, lambda event: self.on_command(
            set_attributes, Matrix,
            kind=KINDS[self.matrix_kind.GetSelection()][0]))
        self.add_setting(sizer, 'matrix_kind', "Kind", self.matrix_kind)
        self.notation = wx.Choice(self, size=(width, -1), choices=[
            name for _, name in NOTATIONS])
        self.notation.Bind(wx.EVT_CHOICE, lambda event: self.on_command(
            set_attributes, Enclose,
            notation=NOTATIONS[self.notation.GetSelection()][0]))
        self.add_setting(sizer, 'notation', "Kind", self.notation)
        self.lift = wx.TextCtrl(self, size=(width, -1),
                                style=wx.TE_PROCESS_ENTER)
        self.lift.SetToolTip("How far the text is raised, a LaTeX length: "
                             "0.5em, 2pt, -1ex (Enter)")
        self.lift.Bind(wx.EVT_TEXT_ENTER, lambda event: self.on_lift())
        self.add_setting(sizer, 'lift', "Raise", self.lift)
        self.numbered = wx.CheckBox(self)
        self.numbered.Bind(wx.EVT_CHECKBOX, lambda event: self.on_number())
        self.add_setting(sizer, 'number', "Number", self.numbered)
        self.number_label = wx.TextCtrl(self, size=(width, -1),
                                        style=wx.TE_PROCESS_ENTER)
        self.number_label.SetHint("Counted")
        self.number_label.SetToolTip("Shown instead of the counted number "
                                     "(Enter)")
        self.number_label.Bind(wx.EVT_TEXT_ENTER,
                               lambda event: self.on_number())
        self.add_setting(sizer, 'label', "Label", self.number_label)

    def add_setting(self, sizer, key, caption, control):
        label = wx.StaticText(self, label=caption)
        add_row(sizer, label, control)
        self.rows[key] = label, control

    def update(self):
        editor = self.editor
        j1, j2 = sorted_selection(editor)
        path = math_path(editor)
        self.show_path(path)
        self.hint.Show(not path)
        found = delimiter_at(editor) or container_at(editor, MATH, j1, j2)
        elem = None
        if found:
            elem = found[1]
        shown = ROWS.get(type(elem), ())
        for key, (label, control) in self.rows.items():
            label.Show(key in shown)
            control.Show(key in shown)
        if isinstance(elem, MathGroup):
            for key, button in self.position.buttons.items():
                button.SetValue(key == elem.pos)
            for key, choice in self.choices.items():
                keys = [value for value, _ in CHOICES[key]]
                choice.SetSelection(keys.index(group_value(editor, key)))
            select_value(self.limits, [value for value, _ in LIMITS],
                         elem.limits)
            # (not the formula itself, nor an index; LaTeX has limits
            # for names only: \operatorname*)
            for control in self.rows['limits']:
                control.Show(elem.pos is None and len(path) > 1
                             and elem.kind == 'name')
        elif isinstance(elem, Fraction):
            self.bar.SetValue(elem.bar)
        elif isinstance(elem, Root):
            self.degree.SetValue(elem.degree is not None)
        elif isinstance(elem, Fence):
            for key, choice in self.fence_choices.items():
                select_value(choice, FENCE_CHOICES[key][1],
                             getattr(elem, key))
        elif isinstance(elem, Delimiter):
            for key, choice in self.delimiter_choices.items():
                values = [value for value, _ in DELIMITER_CHOICES[key][1]]
                select_value(choice, values, getattr(elem, key))
        elif isinstance(elem, Matrix):
            _, matrix, k = matrix_cell(editor)
            select_value(self.matrix_align, [value for value, _ in ALIGNS],
                         aligns(matrix)[k % matrix.ncols])
            select_value(self.matrix_kind, [value for value, _ in KINDS],
                         matrix.kind)
            rows = len(matrix.childs) // 2 // matrix.ncols
            self.matrix_buttons['row'][1].Enable(rows > 1)
            self.matrix_buttons['column'][1].Enable(matrix.ncols > 1)
        elif isinstance(elem, Enclose):
            select_value(self.notation, [value for value, _ in NOTATIONS],
                         elem.notation)
            self.lift.ChangeValue(elem.lift or '')
            for control in self.rows['lift']:  # (\raisebox only)
                control.Show(elem.notation == 'raisebox')
        elif isinstance(elem, DisplayFormula):
            self.numbered.SetValue(elem.number is not None)
            self.number_label.ChangeValue(elem.number or '')
            self.number_label.Enable(elem.number is not None)
        whole = content_selected(editor) is not None
        self.ungroup.Enable(whole)
        # Group not across container borders, nor a group's whole
        # content ({{x}})
        self.buttons['group'].Enable(bool(path) and j1 < j2 and not whole
                                     and selected_texel(editor) is not None)
        self.Layout()

    def show_path(self, path):
        """The path's names as buttons, the innermost bold."""
        while len(self.crumbs) < len(path):
            separator = wx.StaticText(self, label="\u203a")
            button = muted_button(self, "", None)
            button.Bind(wx.EVT_BUTTON, lambda event, k=len(self.crumbs):
                        self.on_crumb(k))
            self.path.Add(separator, 0, wx.ALIGN_CENTER_VERTICAL)
            self.path.Add(button, 0, wx.ALIGN_CENTER_VERTICAL)
            self.crumbs.append((separator, button))
        self.spans = [(i1, i2) for i1, i2, _ in path]
        for k, (separator, button) in enumerate(self.crumbs):
            separator.Show(0 < k < len(path))
            button.Show(k < len(path))
            if k >= len(path):
                continue
            font, colour = self.GetFont(), 'GRAYTEXT'
            if k == len(path) - 1:
                font, colour = font.Bold(), 'WINDOWTEXT'
            button.SetFont(font)
            colours.set(button, 'colour_normal_fg', colour)
            button.label = path[k][2]
            button.SetInitialSize((button.GetTextExtent(button.label)[0]
                                   + self.FromDIP(6), self.FromDIP(24)))
            button.Refresh()

    def on_crumb(self, k):
        """Select the element's content: its settings are shown."""
        i1, i2 = self.spans[k]
        self.editor.set_index(i2 - 1)
        self.editor.selection = i1 + 1, i2 - 1
        self.update()

    def on_position(self, key):
        pos = None  # (released)
        if self.position.buttons[key].GetValue():
            pos = key
        set_pos(self.editor, pos)
        self.update()

    def on_choice(self, key):
        value = CHOICES[key][self.choices[key].GetSelection()][0]
        set_group(self.editor, key, value)
        self.update()

    def on_fence(self, key):
        values = FENCE_CHOICES[key][1]
        choice = self.fence_choices[key]
        set_attributes(self.editor, Fence,
                       **{key: values[choice.GetSelection()]})
        self.update()

    def on_delimiter(self, key):
        values = DELIMITER_CHOICES[key][1]
        value = values[self.delimiter_choices[key].GetSelection()][0]
        set_attributes(self.editor, Delimiter, **{key: value})
        self.update()

    def on_command(self, command, *args, **kw):
        command(self.editor, *args, **kw)
        self.update()

    def on_lift(self):
        """Set the lift if it is a length (else the old one is shown)."""
        lift = self.lift.GetValue().strip()
        if points(lift, 1) is not None:
            set_attributes(self.editor, Enclose, lift=lift)
        self.update()

    def on_number(self):
        number = None
        if self.numbered.GetValue():
            number = self.number_label.GetValue()
        set_attributes(self.editor, DisplayFormula, number=number)
        self.update()
