"""The tiles of the Math panel (tiles.py), drawn by the formula layout."""

import wx
from ..layout.cairodevice import CairoDevice, defaultstyle
from ..textmodel.styles import updated_style
from ..ui.colours import colours
from .latex import formula
from .layout import formula_box
from .tiles import picture, command

# the tiles of each kind (see tiles.py; button, row: a picture and a
# name, tab: a name): width - at least, they fill the row - and height
SIZES = {'button': (53, 56), 'wide': (44, 42), 'small': (26, 30),
         'word': (130, 26), 'name': (52, 26), 'tab': (53, 26),
         'row': (268, 34)}


class TileDevice(CairoDevice):
    """Draws the empty places filled, in the accent colour."""

    def draw_rect(self, x, y, w, h, ctx):
        rgb = [value / 255 for value in colours.get('Accent').Get(False)]
        ctx.rectangle(x, y, w, h)
        ctx.set_source_rgba(*rgb, 0.22)
        ctx.fill_preserve()
        ctx.set_source_rgba(*rgb, 0.75)
        ctx.set_line_width(0.8)
        ctx.stroke()


device = TileDevice()


class TileGrid(wx.Control):
    """Sections of tiles; on_pick(LaTeX) at a click, on_hover(tile or
    None). chosen: the LaTeX of the tile drawn so."""

    def __init__(self, parent, on_pick, on_hover, width,
                 ground='ButtonNormal'):
        wx.Control.__init__(self, parent, style=wx.BORDER_NONE)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        if wx.Platform == '__WXMSW__':
            self.SetDoubleBuffered(True)
        self.on_pick, self.on_hover = on_pick, on_hover
        self.width, self.ground = self.FromDIP(width), ground
        self.hover = self.chosen = None
        self.sections = []
        self.titles, self.cells = [], []  # (title, y); (rect, tile, kind)
        self.boxes = {}  # the formulas drawn
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_MOTION, lambda event: self.set_hover(
            self.tile_at(event.GetPosition())))
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hover(None))
        self.Bind(wx.EVT_LEFT_UP, self.on_click)

    def AcceptsFocus(self):
        return False  # (the text keeps it)

    def show(self, sections, chosen=None):
        """Show sections (hidden without any), the tile chosen marked."""
        self.Show(bool(sections))
        self.chosen = chosen
        self.Refresh()
        if sections == self.sections:
            return
        self.sections = sections
        self.hover = None
        self.titles, self.cells = [], []
        y = 0
        for title, kind, tiles in sections:
            if y:
                y += self.FromDIP(8)
            if title and len(sections) > 1:  # (one alone: named above it)
                self.titles.append((title, y))
                y += self.FromDIP(20)
            y = self.place(kind, tiles, y)
        self.SetMinSize((self.width, y))
        self.SetSize((self.width, y))

    def place(self, kind, tiles, y):
        """Place a section's tiles at y, return the y below them."""
        w, h = self.FromDIP(wx.Size(SIZES[kind]))
        if kind == 'tab':  # (as wide as their names, in one row)
            font = self.GetFont().Scaled(0.85)
            widths = [self.GetFullTextExtent(name, font)[0]
                      for _, name, _ in tiles]
            space = (self.width - sum(widths)) / len(tiles)
            x = 0
            for tile, text in zip(tiles, widths):
                self.cells.append((wx.Rect(round(x), y, round(text + space),
                                           h), tile, kind))
                x += text + space
            return y + h
        n = self.width // w
        for k, tile in enumerate(tiles):
            row, column = divmod(k, n)
            x1 = self.width * column // n
            x2 = self.width * (column + 1) // n
            self.cells.append((wx.Rect(x1, y + row * h, x2 - x1, h), tile,
                               kind))
        return y + -(-len(tiles) // n) * h

    def tile_at(self, point):
        for rect, tile, _ in self.cells:
            if rect.Contains(point):
                return tile
        return None

    def set_hover(self, tile):
        if tile is self.hover:
            return
        self.hover = tile
        self.SetToolTip(tile[1] if tile else '')
        self.on_hover(tile)
        self.Refresh()

    def on_click(self, event):
        tile = self.tile_at(event.GetPosition())
        if tile:
            self.on_pick(tile[0])

    def box(self, latex, size):
        """The picture of a tile, laid out."""
        color = colours.get('WINDOWTEXT').GetAsString(wx.C2S_HTML_SYNTAX)
        key = latex, size, color
        if key not in self.boxes:
            style = updated_style(defaultstyle, dict(font_size=size,
                                                     color=color))
            self.boxes[key] = formula_box(formula(picture(latex)), style,
                                          device)
        return self.boxes[key]

    def on_paint(self, event):
        dc = wx.PaintDC(self)
        dc.SetBackground(wx.Brush(colours.get(self.ground)))
        dc.Clear()
        gc = wx.GraphicsContext.Create(dc)
        gc.SetFont(self.GetFont().Scaled(0.85), colours.get('GRAYTEXT'))
        for title, y in self.titles:
            gc.DrawText(title, self.FromDIP(4), y + self.FromDIP(2))
        for rect, tile, kind in self.cells:
            self.draw_ground(gc, rect, tile)
            if kind not in ('wide', 'small'):
                self.draw_name(gc, rect, tile, kind)
        del gc  # (done before Cairo draws)
        ctx = device.create_painter(dc, (0, 0))
        scale = 1 / device.get_scale(dc.GetPPI()[1], 1)
        ctx.scale(scale, scale)  # (the tiles are in pixels)
        for rect, tile, kind in self.cells:
            if kind not in ('word', 'name', 'tab'):
                self.draw_picture(ctx, rect, tile, kind)

    def draw_ground(self, gc, rect, tile):
        if tile[0] == self.chosen:
            gc.SetPen(wx.Pen(colours.get('Accent')))
            gc.SetBrush(wx.Brush(colours.get('Chosen')))
        elif tile is self.hover:
            gc.SetPen(wx.TRANSPARENT_PEN)
            gc.SetBrush(wx.Brush(colours.get('TileHover')))
        else:
            return
        gc.DrawRoundedRectangle(rect.x + 1.5, rect.y + 1.5, rect.width - 3,
                                rect.height - 3, self.FromDIP(5))

    def draw_name(self, gc, rect, tile, kind):
        dip = self.FromDIP
        latex, name, _ = tile
        font = self.GetFont().Scaled(0.85)
        if kind == 'row':  # (grey at the right its LaTeX)
            gc.SetFont(font, colours.get('Caption'))
            w, h = gc.GetTextExtent(command(latex))
            right = rect.right - dip(8) - w
            gc.DrawText(command(latex), right, rect.y + (rect.height - h) / 2)
            font = self.GetFont().Scaled(0.95)
            dc = wx.ClientDC(self)
            dc.SetFont(font)
            name = wx.Control.Ellipsize(name, dc, wx.ELLIPSIZE_END,
                                        int(right - rect.x - dip(60)))
        role = 'WINDOWTEXT'
        if kind == 'button':
            role = 'Caption'
        gc.SetFont(font, colours.get(role))
        w, h = gc.GetTextExtent(name)
        x = rect.x + (rect.width - w) / 2
        y = rect.y + (rect.height - h) / 2
        if kind == 'row':
            x = rect.x + dip(52)
        elif kind == 'word':
            x = rect.x + dip(8)
        elif kind == 'button':
            y = rect.bottom - h - dip(4)
        gc.DrawText(name, x, y)

    def draw_picture(self, ctx, rect, tile, kind):
        dip = self.FromDIP
        size, y, width, height = dip(17), rect.y, rect.width, rect.height
        if kind == 'row':  # (before the name)
            width = dip(48)
        elif kind == 'button':  # (over it)
            size, y, height = dip(20), rect.y + dip(2), rect.height - dip(18)
        box = self.box(tile[0], size)
        total = box.height + box.depth
        fit = min((width - dip(12)) / max(box.width, 1),
                  (height - dip(9)) / max(total, 1), 1)
        ctx.save()
        ctx.translate(rect.x + (width - fit * box.width) / 2,
                      y + (height - fit * total) / 2)
        ctx.scale(fit, fit)
        box.draw(0, 0, ctx)
        ctx.restore()


def test_00():
    "TileGrid: a click picks the tile under it; hidden without tiles"
    from ..tests.guitest import app, pick
    from .tiles import FRACTIONS, FUNCTIONS
    app()
    frame = wx.Frame(None)
    try:
        picked = []
        grid = TileGrid(frame, picked.append, lambda tile: None, 268)
        grid.show([FRACTIONS, FUNCTIONS])
        assert [title for title, _ in grid.titles] == ['Fractions',
                                                       'Function']
        pick(grid, r'\binom{}{}')
        pick(grid, r'\sin')
        assert picked == [r'\binom{}{}', r'\sin']
        grid.show([])
        assert not grid.IsShown() and not grid.cells
    finally:
        frame.Destroy()
