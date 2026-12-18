"""
The Math panel (develnotes/math_gui_concept.md): the button TeX (the
formula as LaTeX, and back); a card inserting elements - the search, below
it a button for each kind or what the search found - and a card with the
settings of the element at the cursor: its name, the elements around it (a
click selects one's content), the tiles it can become (settings.py) and
its rows.
"""

import wx
from wx.lib.scrolledpanel import ScrolledPanel
from ..ui.sidepanel import SidePanel
from ..ui.design import make_panel, section_label, muted_button, RoundCard
from ..ui.segments import Segments
from ..ui.colours import colours
from . import tiles
from .tiles import search, command
from .tilegrid import TileGrid
from .settings import settings_at, path_at, change, POSITION_NAMES, \
    FUNCTIONS
from .texels import MathGroup, Fence, Enclose, Delimiter, Kern, Matrix, \
    Root, DisplayFormula, MATH, KERNS, is_script
from .chars import points
from ..mdelements.code import code_at
from .commands import container_at, sorted_selection, set_pos, \
    insert_formula, insert_display, insert_latex, matrix_cell, insert_row, \
    delete_row, insert_column, delete_column, set_column_align, aligns, \
    cell_lines, toggle_line, set_degree, set_attributes, make_group, \
    ungroup, group_value, set_group, content_selected, selected_texel, \
    tex_at, math_of, toggle_latex

WIDTH = 268  # (of a card's content)

# the buttons: what they insert, their names; two show more tiles below
# the buttons (TRAYS)
BUTTONS = [(latex, name, '') for latex, name in (
    (r'\frac{}{}', "Fraction"), (r'\sqrt{}', "Root"), (r'x^{}', "Index"),
    (r'\sum_{}^{}', "Sum"), (r'\int_{}^{}', "Integral"),
    (r'\left(\right)', "Brackets"),
    (r'\begin{matrix}&\\&\end{matrix}', "Matrix"), (r'\vec{}', "Accent"),
    (r'\xrightarrow{}', "Arrow"), (r'\boxed{}', "Frame"),
    (r'\sin', "Function"), (r'\text{}', "Text"), (r'\mathbb{}', "Letters"),
    ('symbols', "Symbols"), ('more', "More"))]
# their tabs: name, sections
TRAYS = {
    'symbols': [("Greek", [tiles.SMALL_GREEK, tiles.CAPITAL_GREEK]),
                ("Relations", [tiles.RELATION_CHARS]),
                ("Operators", [tiles.BINARY_CHARS]),
                ("Arrows", [tiles.ARROW_CHARS]),
                ("Other", [tiles.OTHER_CHARS, tiles.DOTS,
                           tiles.BRACKET_PARTS])],
    'more': [("Space", [tiles.ALL_SPACES]),
             ("Modulo", [tiles.MODULO]),
             ("Brackets", [tiles.SINGLE_BRACKETS]),
             ("Invisible", [tiles.ALL_INVISIBLE])]}
# after "Edit": the names that don't fit there (else in lower case)
TITLES = {"Over": "limit above", "Under": "limit below",
          "Display": "displayed formula", "Or": "or operator",
          "And": "and operator", "Maps to": "maps-to arrow",
          "No height": "zero height", "No height above": "zero height above",
          "No depth": "zero depth"}
HINT = "Click into a formula to change\nits parts here."
TEX_HINT = "Tab completes a command, Ctrl+L\nconverts this to a formula."
TEX_ERROR = "Incomplete or unknown LaTeX: can't be\nconverted to a formula."
LISTED, SHOWN = 6, 48  # hits: with their names (or 3 more), in all

# the rows with a choice: label, the class of the element, its attribute,
# [(value, shown)]; a bracket can be on either side (LaTeX: \left] ...
# \right[); other values (from LaTeX) are shown as no choice
OPENING, CLOSING = '([{⟨⌊⌈', ')]}⟩⌋⌉'
HEIGHTS = [(size, size) for size in ('big', 'Big', 'bigg', 'Bigg')]
CHOICES = {
    'kind': ("Kind", MathGroup, 'kind', [
        ('variable', "Variable"), ('name', "Name"), ('text', "Text")]),
    'mathstyle': ("Size", MathGroup, 'mathstyle', [
        ('auto', "Auto"), ('display', "Display"), ('text', "Text"),
        ('script', "Index"), ('scriptscript', "Small index")]),
    'limits': ("Limits", MathGroup, 'limits', [
        (None, "Auto"), (True, "Over, under"), (False, "Beside")]),
    'left': ("Left", Fence, 'left', [
        (char, char) for char in OPENING + '|‖' + CLOSING]
        + [('', "None")]),
    'right': ("Right", Fence, 'right', [
        (char, char) for char in CLOSING + '|‖' + OPENING]
        + [('', "None")]),
    'size': ("Height", Fence, 'size', [
        ('auto', "Auto"), ('normal', "Normal")] + HEIGHTS),
    'delimiter_char': ("Bracket", Delimiter, 'char', [
        (char, char) for char in OPENING + CLOSING + '|‖/\\']),
    'delimiter_size': ("Height", Delimiter, 'size', [
        ('auto', "As around it")] + HEIGHTS),
    'delimiter_side': ("Role", Delimiter, 'side', [
        ('', "Ordinary"), ('l', "Opening"), ('r', "Closing"),
        ('m', "Relation")]),
    'matrix_kind': ("Kind", Matrix, 'kind', [
        ('matrix', "Matrix"), ('display', "Large"), ('small', "Small"),
        ('aligned', "Aligned")])}
CHOICE_TIPS = {
    'limits': "Where the indices after the name go in a displayed formula",
    'delimiter_size': "As around it: as high as the brackets it is in",
    'matrix_kind': "Large: the cells as in a displayed formula; Aligned: "
                   "pairs of columns, right and left aligned, as equations"}

ALIGN_ICON = 'format_align_%s_24dp_1F1F1F_FILL0_wght400_GRAD0_opsz24.svg'
LINE_TIPS = [('left', "Line left of the cursor's column"),
             ('right', "Line right of the cursor's column"),
             ('top', "Line over the cursor's row"),
             ('bottom', "Line under the cursor's row")]
# the rows with joined buttons: label, (key, label or icon, tooltip)
SEGMENTS = {
    'position': ("Position", [(pos, 'math_%s.svg' % pos, name)
                              for pos, name in POSITION_NAMES.items()]),
    'matrix_row': ("Row", [
        ('insert', "+", "Insert a row under the cursor's"),
        ('delete', "−", "Delete the cursor's row")]),
    'matrix_column': ("Column", [
        ('insert', "+", "Insert a column right of the cursor's"),
        ('delete', "−", "Delete the cursor's column")]),
    'matrix_align': ("Align column", [
        (align, ALIGN_ICON % name, "The cursor's column: " + name)
        for align, name in (('l', 'left'), ('c', 'center'),
                            ('r', 'right'))]),
    'matrix_lines': ("Lines", [(side, 'border_%s.svg' % side, tip)
                               for side, tip in LINE_TIPS]),
    'group': ("", [
        ('group', "Group", "Make the selection a group"),
        ('ungroup', "Ungroup", "The selected group's content stays")])}
COMMANDS = {('matrix_row', 'insert'): insert_row,
            ('matrix_row', 'delete'): delete_row,
            ('matrix_column', 'insert'): insert_column,
            ('matrix_column', 'delete'): delete_column,
            ('group', 'group'): make_group, ('group', 'ungroup'): ungroup}

# the rows of an element (a group, a character: rows_of)
ROWS = {Root: ['degree'], Fence: ['left', 'right', 'size'],
        Delimiter: ['delimiter_char', 'delimiter_size', 'delimiter_side'],
        Matrix: ['matrix_row', 'matrix_column', 'matrix_align',
                 'matrix_lines', 'matrix_kind'],
        DisplayFormula: ['number', 'label']}


def group_states(editor):
    """(can the selection become a group, can the one at the cursor be
    ungrouped): not across container borders, nor a group's whole content
    ({{x}}); only with its whole content selected."""
    j1, j2 = sorted_selection(editor)
    whole = content_selected(editor) is not None
    return (j1 < j2 and not whole
            and container_at(editor, MATH, j1, j2) is not None
            and selected_texel(editor) is not None), whole


def rows_of(editor, found, path):
    """The keys of the rows shown for found (settings_at)."""
    if found is None:
        return []
    i, elem, sections, _ = found
    j1, j2 = sorted_selection(editor)
    around = container_at(editor, MATH, j1, j2)
    rows = list(ROWS.get(type(elem), []))
    if isinstance(elem, (str, Kern)):
        if is_script(around[1]):  # (an index of the character)
            rows.append('position')
        if isinstance(elem, Kern) and elem.command in KERNS:
            rows.append('width')
    elif isinstance(elem, MathGroup) and around and around[0] == i:
        rows = ['position', 'kind', 'mathstyle', 'group']
        if len(path) == 1 and (j1 == j2 or content_selected(editor)):
            rows = ['mathstyle']  # (the formula itself)
        elif sections is FUNCTIONS:
            rows.append('limits')  # (LaTeX: \operatorname* only)
    elif isinstance(elem, Enclose) and elem.notation == 'raisebox':
        rows.append('lift')
    if any(group_states(editor)):
        rows.append('group')
    if isinstance(elem, Matrix) and elem.kind == 'aligned':
        rows.remove('matrix_lines')  # (LaTeX has none there)
    return rows


class MathPanel(SidePanel):
    tray = None  # the key of TRAYS shown below the buttons
    tabs_shown = {'symbols': 0, 'more': 0}  # the tab shown of each

    def __init__(self, parent, frame):
        SidePanel.__init__(self, parent)
        self.editor = frame.editor
        self.add_model(self.editor)
        self.tabs_shown = dict(self.tabs_shown)
        self.create()

    # --- building ---

    def create(self):
        dip = self.FromDIP
        self.tex = Segments(self, [
            ('tex', "TeX", "The formula as LaTeX, and back (Ctrl+L)")],
            lambda key: self.insert(toggle_latex), 48)
        content = make_panel(self, "MATH", self.tex)
        self.body = ScrolledPanel(self)
        colours.set(self.body, 'BackgroundColour', 'BTNFACE')
        content.Add(self.body, 1, wx.EXPAND)
        sizer = wx.BoxSizer(wx.VERTICAL)
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(section_label("Insert formula", self.body), 1,
                wx.ALIGN_CENTRE_VERTICAL | wx.LEFT, dip(4))
        self.new = Segments(self.body, [
            ('formula', "In the text", "A formula in the line"),
            ('display', "Displayed", "A formula in a row of its own, "
             "centred")], self.on_new, 176)
        row.Add(self.new)
        sizer.Add(row, 0, wx.EXPAND)
        self.insert_card = RoundCard(self.body)
        self.create_insert(self.insert_card)
        sizer.Add(self.insert_card, 0, wx.EXPAND | wx.TOP, dip(12))
        self.card = RoundCard(self.body)
        self.create_settings(self.card)
        sizer.Add(self.card, 0, wx.EXPAND | wx.TOP, dip(12))
        self.body.SetSizer(sizer)
        self.body.SetupScrolling(scroll_x=False, rate_y=dip(12),
                                 scrollToTop=False)
        self.fill()

    def add_heading(self, card, text):
        """The title of a card and, grey at the right, a note."""
        row = wx.BoxSizer(wx.HORIZONTAL)
        title = section_label(text, card)
        note = wx.StaticText(card, style=wx.ALIGN_RIGHT
                             | wx.ST_NO_AUTORESIZE | wx.ST_ELLIPSIZE_END)
        note.SetFont(note.GetFont().Scaled(0.85))
        colours.set(note, 'ForegroundColour', 'GRAYTEXT')
        row.Add(title, 0, wx.ALIGN_CENTRE_VERTICAL)
        row.Add(note, 1, wx.ALIGN_CENTRE_VERTICAL | wx.LEFT, self.FromDIP(8))
        card.sizer.Add(row, 0, wx.EXPAND | wx.LEFT, self.FromDIP(4))
        return title, note

    def create_insert(self, card):
        dip = self.FromDIP
        _, self.insert_note = self.add_heading(card, "Insert element")
        self.find = wx.SearchCtrl(card, style=wx.TE_PROCESS_ENTER)
        self.find.ShowCancelButton(True)
        self.find.SetDescriptiveText("Search, e.g. integral or \\vec")
        self.find.Bind(wx.EVT_TEXT, lambda event: self.fill())
        self.find.Bind(wx.EVT_TEXT_ENTER, lambda event: self.on_find_enter())
        self.find.Bind(wx.EVT_SEARCH_CANCEL,
                       lambda event: self.find.SetValue(''))
        card.sizer.Add(self.find, 0, wx.EXPAND | wx.TOP, dip(6))
        self.buttons = TileGrid(card, self.on_button, self.show_insert_note,
                                WIDTH)
        card.sizer.Add(self.buttons, 0, wx.TOP, dip(6))
        self.line = wx.StaticLine(card)
        card.sizer.Add(self.line, 0, wx.EXPAND | wx.TOP, dip(6))
        self.tabs = TileGrid(card, self.on_tab, lambda tile: None, WIDTH)
        card.sizer.Add(self.tabs, 0, wx.TOP, dip(6))
        self.tiles = TileGrid(card, self.on_tile, self.show_insert_note,
                              WIDTH)
        card.sizer.Add(self.tiles, 0, wx.TOP, dip(6))

    def create_settings(self, card):
        dip = self.FromDIP
        self.title, self.card_note = self.add_heading(card, "")
        self.trail = wx.WrapSizer(wx.HORIZONTAL, 0)  # (not stretched)
        card.sizer.Add(self.trail, 0, wx.EXPAND)
        self.crumbs = []  # (separator, button), reused
        self.spans = []  # (i1, i2) of the elements in the path
        self.hint = wx.StaticText(card)
        colours.set(self.hint, 'ForegroundColour', 'GRAYTEXT')
        card.sizer.Add(self.hint, 0, wx.ALL, dip(4))
        self.rows = {}  # key: (label, control)
        self.segments = {}
        self.add_segments('position')
        self.change = TileGrid(card, self.on_change,
                               lambda tile: show_command(self.card_note,
                                                         tile), WIDTH)
        card.sizer.Add(self.change, 0, wx.TOP, dip(6))
        for key in list(SEGMENTS)[1:-1]:
            self.add_segments(key)
        self.choices = {}
        for key, (caption, _, _, values) in CHOICES.items():
            choice = wx.Choice(card, size=(dip(140), -1), choices=[
                shown for _, shown in values])
            choice.SetToolTip(CHOICE_TIPS.get(key, ''))
            choice.Bind(wx.EVT_CHOICE,
                        lambda event, key=key: self.on_choice(key))
            self.add_row(key, caption, choice)
            self.choices[key] = choice
        # (off: the degree removed with its content)
        self.degree = wx.CheckBox(card)
        self.degree.Bind(wx.EVT_CHECKBOX, lambda event: self.on_command(
            set_degree, self.degree.GetValue()))
        self.add_row('degree', "Degree", self.degree)
        self.lift = self.add_text('lift', "Raise", (
            "How far the text is raised, a LaTeX length: 0.5em, 2pt, -1ex "
            "(Enter)"), self.on_lift)
        self.space = self.add_text('width', "Width", (
            "A LaTeX length: 1em, 12pt, -3mu (Enter)"), self.on_width)
        self.numbered = wx.CheckBox(card)
        self.numbered.Bind(wx.EVT_CHECKBOX, lambda event: self.on_number())
        self.add_row('number', "Number", self.numbered)
        self.number_label = self.add_text('label', "Label", (
            "Shown instead of the counted number (Enter)"), self.on_number)
        self.number_label.SetHint("Counted")
        self.add_segments('group')

    def add_row(self, key, caption, control):
        label = wx.StaticText(self.card, label=caption)
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(label, 1, wx.ALIGN_CENTRE_VERTICAL | wx.LEFT, self.FromDIP(4))
        row.Add(control, 0, wx.ALIGN_CENTRE_VERTICAL)
        self.card.sizer.Add(row, 0, wx.EXPAND | wx.TOP, self.FromDIP(6))
        self.rows[key] = label, control

    def add_segments(self, key):
        caption, items = SEGMENTS[key]
        width = 30 * len(items)
        if key == 'group':
            width = 140
        elif len(items) == 2:
            width = 90
        self.segments[key] = Segments(
            self.card, items, lambda value: self.on_segment(key, value),
            width, 'ButtonNormal')
        self.add_row(key, caption, self.segments[key])

    def add_text(self, key, caption, tip, on_enter):
        text = wx.TextCtrl(self.card, size=(self.FromDIP(140), -1),
                           style=wx.TE_PROCESS_ENTER)
        text.SetToolTip(tip)
        text.Bind(wx.EVT_TEXT_ENTER, lambda event: on_enter())
        self.add_row(key, caption, text)
        return text

    # --- inserting ---

    def fill(self):
        """Show the buttons, below them the symbols if open; or what the
        search found."""
        query = self.find.GetValue().strip()
        self.hits = search(query)
        sections, tabs, tab = [], [], None
        if query:
            n = len(self.hits)
            if n > LISTED + 3:
                n = LISTED
            if n:
                sections.append((None, 'row', [tile for tile, _
                                               in self.hits[:n]]))
            others = {}
            for tile, kind in self.hits[n:SHOWN]:
                others.setdefault(kind, []).append(tile)
            title = "More"
            for kind, found in others.items():
                sections.append((title, kind, found))
                title = None
        elif self.tray:
            entries = TRAYS[self.tray]
            tab, sections = entries[self.tabs_shown[self.tray]]
            tabs = [(None, 'tab', [(name, name, '') for name, _ in entries])]
        self.buttons.show([] if query else [(None, 'button', BUTTONS)],
                          self.tray)
        self.line.Show(bool(tabs))
        self.tabs.show(tabs, tab)
        self.tiles.show(sections)
        self.show_insert_note(None)
        self.layout_body()

    def show_insert_note(self, tile):
        show_command(self.insert_note, tile)
        if tile is None and self.find.GetValue().strip():
            note = "Nothing found"
            if self.hits:
                note = "%d found, Enter: the first" % len(self.hits)
            self.insert_note.SetLabelText(note)

    def insert(self, command, *args):
        """Run a command that inserts; the text gets the focus."""
        self.on_command(command, *args)
        if self.editor.canvas is not None:
            self.editor.canvas.SetFocus()

    def on_new(self, key):
        if key == 'display':
            self.insert(insert_display)
        else:
            self.insert(insert_formula)

    def on_button(self, key):
        if key not in TRAYS:
            self.on_tile(key)
            return
        if self.tray == key:
            key = None  # (closed)
        self.tray = key
        self.fill()

    def on_tab(self, name):
        names = [title for title, _ in TRAYS[self.tray]]
        self.tabs_shown[self.tray] = names.index(name)
        self.fill()

    def on_tile(self, latex):
        self.insert(insert_latex, latex)

    def on_find_enter(self):
        if self.hits:
            (latex, _, _), _ = self.hits[0]
            self.find.SetValue('')
            self.on_tile(latex)

    # --- the element at the cursor ---

    def update(self):
        editor = self.editor
        self.found = found = settings_at(editor)
        path = path_at(editor, found)
        self.show_path(path)
        self.show_tex()
        self.hint.Show(not path)
        shown = rows_of(editor, found, path)
        for key, (label, control) in self.rows.items():
            label.Show(key in shown)
            control.Show(key in shown)
        sections, latex = [], None
        if found:
            _, _, sections, latex = found
        self.change.show(sections, latex)
        if found:
            self.show_values(found[1])
        self.layout_body()

    def show_tex(self):
        """The TeX button; the hint if no formula is at the cursor: can the
        LaTeX be converted?"""
        raw, in_code, hint = None, False, HINT
        if self.found is None:
            raw = tex_at(self.editor)
            in_code = code_at(self.editor, self.editor.index) is not None
        if raw:
            self.title.SetLabelText("Edit LaTeX")
            hint = TEX_HINT
            if math_of(raw[1].source) is None:
                hint = TEX_ERROR
        self.hint.SetLabel(hint)
        self.tex.choose(['tex'] if raw else [],
                        ['tex'] if in_code and not raw else [])
        self.new.choose(disabled=['formula', 'display'] if in_code else [])

    def show_values(self, elem):
        """Show the values of the rows of elem (those shown)."""
        editor = self.editor
        for key, (_, cls, attribute, values) in CHOICES.items():
            if not isinstance(elem, cls):
                continue
            value = getattr(elem, attribute)
            if key in ('kind', 'mathstyle'):
                value = group_value(editor, attribute)
            values = [value for value, _ in values]
            k = wx.NOT_FOUND  # (another one)
            if value in values:
                k = values.index(value)
            self.choices[key].SetSelection(k)
        around = container_at(editor, MATH, *sorted_selection(editor))
        self.segments['position'].choose(
            [getattr(around and around[1], 'pos', None)])
        can_group, can_ungroup = group_states(editor)
        disabled = [key for key, can in (('group', can_group),
                                         ('ungroup', can_ungroup)) if not can]
        self.segments['group'].choose(disabled=disabled)
        if isinstance(elem, Root):
            self.degree.SetValue(elem.degree is not None)
        elif isinstance(elem, Matrix):
            self.show_matrix()
        elif isinstance(elem, Enclose):
            self.lift.ChangeValue(elem.lift or '')
        elif isinstance(elem, Kern):
            self.space.ChangeValue(elem.length)
        elif isinstance(elem, DisplayFormula):
            self.numbered.SetValue(elem.number is not None)
            self.number_label.ChangeValue(elem.number or '')
            self.number_label.Enable(elem.number is not None)

    def show_matrix(self):
        _, matrix, k = matrix_cell(self.editor)
        rows = len(matrix.childs) // 2 // matrix.ncols
        for key, n in (('row', rows), ('column', matrix.ncols)):
            self.segments['matrix_' + key].choose(
                disabled=['delete'] if n == 1 else [])
        self.segments['matrix_align'].choose(
            [aligns(matrix)[k % matrix.ncols]])
        self.segments['matrix_lines'].choose(
            [side for side, (lines, at) in cell_lines(matrix, k).items()
             if lines[at] != ' '])

    def show_path(self, path):
        """The innermost element as the title (Edit matrix), those around
        it as links below."""
        title = "No formula here"
        if path:
            name = path[-1][2]
            title = "Edit " + TITLES.get(name, name.lower())
        self.title.SetLabelText(title)
        self.spans = [(i1, i2) for i1, i2, _ in path]
        around = path[:-1]
        while len(self.crumbs) < len(around):
            text = "›"
            if not self.crumbs:
                text = "in"
            separator = wx.StaticText(self.card, label=text)
            separator.SetFont(separator.GetFont().Scaled(0.9))
            colours.set(separator, 'ForegroundColour', 'GRAYTEXT')
            button = muted_button(self.card, "", None)
            button.SetFont(button.GetFont().Scaled(0.9))
            colours.set(button, 'colour_normal_bg', 'ButtonNormal')
            colours.set(button, 'colour_hover_bg', 'ButtonNormal')
            button.Bind(wx.EVT_BUTTON, lambda event, k=len(self.crumbs):
                        self.on_crumb(k))
            self.trail.Add(separator, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT,
                           self.FromDIP(4))
            self.trail.Add(button, 0, wx.ALIGN_CENTER_VERTICAL)
            self.crumbs.append((separator, button))
        for k, (separator, button) in enumerate(self.crumbs):
            separator.Show(k < len(around))
            button.Show(k < len(around))
            if k < len(around):
                button.label = name = around[k][2]
                button.SetToolTip("Select the content: " + name)
                button.SetInitialSize((button.GetTextExtent(name)[0]
                                       + self.FromDIP(6), self.FromDIP(22)))
                button.Refresh()

    def layout_body(self):
        self.insert_card.Layout()
        self.card.Layout()
        self.body.FitInside()
        self.body.Layout()

    def on_crumb(self, k):
        """Select the element's content: its settings are shown."""
        i1, i2 = self.spans[k]
        self.editor.set_index(i2 - 1)
        self.editor.selection = i1 + 1, i2 - 1
        self.update()

    def on_command(self, command, *args, **kw):
        command(self.editor, *args, **kw)
        self.update()

    def on_change(self, latex):
        self.on_command(change, self.found, latex)

    def on_choice(self, key):
        _, cls, attribute, values = CHOICES[key]
        value = values[self.choices[key].GetSelection()][0]
        if cls is MathGroup:
            self.on_command(set_group, attribute, value)
        else:
            self.on_command(set_attributes, cls, **{attribute: value})

    def on_segment(self, key, value):
        if key == 'position':
            if value in self.segments[key].chosen:
                value = None  # (released: on the baseline)
            self.on_command(set_pos, value)
        elif key == 'matrix_align':
            self.on_command(set_column_align, value)
        elif key == 'matrix_lines':
            self.on_command(toggle_line, value)
        else:
            self.on_command(COMMANDS[key, value])

    def on_lift(self):
        """Set the lift if it is a length (else the old one is shown)."""
        lift = self.lift.GetValue().strip()
        if points(lift, 1) is not None:
            set_attributes(self.editor, Enclose, lift=lift)
        self.update()

    def on_width(self):
        """Set a space's width if it is a length its command takes (else
        the old one is shown)."""
        i, kern, _, _ = self.found
        width = self.space.GetValue().strip()
        if points(width, 1) is not None and width.endswith('mu') \
                == (kern.command in ('mkern', 'mskip')):
            self.editor.set_texel_attributes(self.editor.abs_idx(i), kern,
                                             length=width)
        self.update()

    def on_number(self):
        number = None
        if self.numbered.GetValue():
            number = self.number_label.GetValue()
        set_attributes(self.editor, DisplayFormula, number=number)
        self.update()


def show_command(note, tile):
    """Show a tile's LaTeX command in a card's heading."""
    text = ''
    if tile and tile[0].startswith(('\\', '{')):
        text = command(tile[0])
    note.SetLabelText(text)
