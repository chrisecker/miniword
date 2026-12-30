"""Joined buttons, drawn as one rounded control."""

import wx
from .colours import colours
from .icons import themed_icon


class Segments(wx.Control):
    """items: [(key, label or icon (an SVG in icons/), tooltip)], joined;
    on_pick(key) at a click. chosen, disabled: the keys drawn so."""

    def __init__(self, parent, items, on_pick, width, ground='BTNFACE'):
        wx.Control.__init__(self, parent, style=wx.BORDER_NONE)
        self.SetBackgroundStyle(wx.BG_STYLE_PAINT)
        self.items, self.on_pick, self.ground = items, on_pick, ground
        self.hover = None
        self.chosen = self.disabled = ()
        size = self.FromDIP(wx.Size(width, 28))
        self.SetMinSize(size)
        self.SetSize(size)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_MOTION, lambda event: self.set_hover(
            self.key_at(event.GetX())))
        self.Bind(wx.EVT_LEAVE_WINDOW, lambda event: self.set_hover(None))
        self.Bind(wx.EVT_LEFT_UP, self.on_click)

    def AcceptsFocus(self):
        return False  # (the text keeps it)

    def key_at(self, x):
        k = x * len(self.items) // max(self.GetSize()[0], 1)
        return self.items[min(max(k, 0), len(self.items) - 1)][0]

    def set_hover(self, key):
        if key == self.hover:
            return
        self.hover = key
        tips = {key: tip for key, _, tip in self.items}
        self.SetToolTip(tips.get(key, ''))
        self.Refresh()

    def on_click(self, event):
        key = self.key_at(event.GetX())
        if key not in self.disabled:
            self.on_pick(key)

    def choose(self, chosen=(), disabled=()):
        self.chosen, self.disabled = chosen, disabled
        self.Refresh()

    def on_paint(self, event):
        dip = self.FromDIP
        dc = wx.PaintDC(self)
        dc.SetBackground(wx.Brush(colours.get(self.ground)))
        dc.Clear()
        gc = wx.GraphicsContext.Create(dc)
        w, h = self.GetSize()
        border = wx.Pen(colours.get('ButtonBorder'))
        gc.SetPen(border)
        gc.SetBrush(wx.Brush(colours.get('ButtonNormal')))
        gc.DrawRoundedRectangle(1, 1, w - 2.5, h - 2.5, dip(5))
        n = len(self.items)
        marked = True  # is the one before chosen? (no line beside it)
        for k, (key, label, _) in enumerate(self.items):
            x1, x2 = w * k // n, w * (k + 1) // n
            chosen, disabled = key in self.chosen, key in self.disabled
            if not (chosen or marked):
                gc.SetPen(border)
                gc.StrokeLine(x1 + 0.5, dip(6), x1 + 0.5, h - dip(6))
            marked = chosen
            if chosen:
                gc.SetPen(wx.Pen(colours.get('Accent')))
                gc.SetBrush(wx.Brush(colours.get('Chosen')))
            else:
                gc.SetPen(wx.TRANSPARENT_PEN)
                gc.SetBrush(wx.Brush(colours.get('TileHover')))
            if chosen or key == self.hover and not disabled:
                gc.DrawRoundedRectangle(x1 + 1.5, 1.5, x2 - x1 - 3.5,
                                        h - 3.5, dip(4))
            colour = colours.get('GRAYTEXT' if disabled else 'WINDOWTEXT')
            if label.endswith('.svg'):
                bitmap = themed_icon(label, colour, (18, 18)) \
                    .GetBitmapFor(self)
                bw, bh = bitmap.GetLogicalSize()
                gc.DrawBitmap(bitmap, (x1 + x2 - bw) / 2, (h - bh) / 2,
                              bw, bh)
            else:
                gc.SetFont(self.GetFont().Scaled(0.9), colour)
                tw, th = gc.GetTextExtent(label)
                gc.DrawText(label, (x1 + x2 - tw) / 2, (h - th) / 2)


def test_00():
    "Segments: a click picks the key under it, a disabled one nothing"
    from ..tests.guitest import app, press
    app()
    frame = wx.Frame(None)
    try:
        picked = []
        control = Segments(frame, [('a', "A", ''), ('b', "B", '')],
                           picked.append, 100)
        press(control, 'b')
        control.choose(['a'], ['b'])
        press(control, 'b')
        press(control, 'a')
        assert picked == ['b', 'a']
    finally:
        frame.Destroy()
