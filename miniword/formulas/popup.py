"""
Tab in math and in a Raw TeX; the list of commands matching \\name
before the cursor, below it (develnotes/math_group_concept.md): for
display only - it does not take the focus; any key, a click, scrolling
or the text losing the focus close it.
"""

import wx
from .commands import command_before, complete, completions, \
    complete_environment
from .symbols import SYMBOLS

MAX_ROWS = 20

# the canvas' events closing the list
CLOSING = (wx.EVT_KEY_DOWN, wx.EVT_LEFT_DOWN, wx.EVT_RIGHT_DOWN,
           wx.EVT_MIDDLE_DOWN, wx.EVT_MOUSEWHEEL, wx.EVT_SCROLLWIN,
           wx.EVT_KILL_FOCUS, wx.EVT_SIZE)


def cursor_point(canvas):
    """The screen point below the cursor."""
    editor = canvas.editor
    rect = canvas.layout.get_rect(editor.abs_idx(editor.index),
                                  editor.flow)
    ox, oy = canvas.content_offset()
    scale = canvas.scale
    x, y = canvas.CalcScrolledPosition((int(rect.x1 * scale + ox),
                                        int(rect.y2 * scale + oy)))
    return canvas.ClientToScreen((x, y))


class CommandList(wx.PopupWindow):

    def __init__(self, canvas, names):
        wx.PopupWindow.__init__(self, canvas, wx.BORDER_SIMPLE)
        self.canvas = canvas
        self.closed = False
        rows = ['%s  %s' % (name, SYMBOLS.get(name, ''))
                for name in names[:MAX_ROWS]]
        if len(names) > MAX_ROWS:
            rows.append('…')
        self.text = wx.StaticText(self, label='\n'.join(
            row.strip() for row in rows))
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.text, 0, wx.ALL, self.FromDIP(4))
        self.SetSizerAndFit(sizer)
        for event in CLOSING:
            canvas.Bind(event, self.on_closing)
        for window in (self, self.text):
            window.Bind(wx.EVT_LEFT_DOWN, self.on_closing)

    def popup(self):
        self.Position(cursor_point(self.canvas), (0, 2))
        self.Show()

    def on_closing(self, event):
        event.Skip()  # (the canvas still handles it)
        self.close()

    def close(self):
        if self.closed:
            return
        self.closed = True
        for event in CLOSING:
            self.canvas.Unbind(event, handler=self.on_closing)
        self.Hide()
        self.DestroyLater()


def tab_complete(editor):
    """Tab: complete \\name (or an environment's name) before the cursor
    or list the matching ones. False: there is none."""
    if editor.has_selection():
        return False
    names = complete_environment(editor)
    if names is None:
        if command_before(editor) is None:
            return False
        names = []
        if not complete(editor):
            names = completions(editor)
    if names and editor.canvas is not None:
        CommandList(editor.canvas, names).popup()
    return True
