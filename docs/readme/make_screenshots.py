"""Make the screenshots of the README (formulas.png etc. here) from the
documents next to them: python docs/readme/make_screenshots.py [name]

The pictures show the window's content without frame and menu bar, in
the system's theme: make them on the same machine each time."""

import os
import subprocess
import sys
import wx

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))

from miniword.__main__ import App
from miniword.io.importexport import load_formats, open_file
from miniword.layout.cairodevice import CairoDevice, cairo


def gray_font_options(make=CairoDevice._make_font_options):
    """no coloured fringes (subpixel smoothing) in the pictures"""
    options = make()
    options.set_antialias(cairo.ANTIALIAS_GRAY)
    return options


CairoDevice._make_font_options = staticmethod(gray_font_options)

# name: document, window size (DIP), panel, text to select, zoom
SHOTS = {
    'formulas': ('formulas.md', (1100, 640), 'math', '-b', 1.15),
    'markdown': ('markdown.md', (760, 640), None, None, 1.15),
    'tables': ('tesla.txl', (1100, 640), 'table', 'Niagara', 1.15),
}


def capture(window):
    """window's content as a bitmap"""
    w, h = window.GetClientSize()
    bmp = wx.Bitmap(w, h)
    dc = wx.MemoryDC(bmp)
    dc.Blit(0, 0, w, h, wx.ClientDC(window), 0, 0)
    dc.SelectObject(wx.NullBitmap)
    return bmp


def side_by_side(left, right, gap=12):
    w = left.GetWidth() + gap + right.GetWidth()
    h = max(left.GetHeight(), right.GetHeight())
    bmp = wx.Bitmap(w, h)
    dc = wx.MemoryDC(bmp)
    dc.SetBackground(wx.Brush(wx.Colour(255, 255, 255)))
    dc.Clear()
    dc.DrawBitmap(left, 0, 0)
    dc.DrawBitmap(right, left.GetWidth() + gap, 0)
    dc.SelectObject(wx.NullBitmap)
    return bmp


def open_frame(name):
    from miniword.ui.mainwindow import MainFrame
    path, size = SHOTS[name][:2]
    frame = MainFrame(open_file(os.path.join(HERE, path)))
    frame.Maximize(False)
    frame.SetClientSize(frame.FromDIP(wx.Size(*size)))
    frame.Show()
    return frame


def prepare(frame, name):
    """panel and zoom: after the window's own start (it zooms to the
    whole page); the cursor at the end, to show the page down to it"""
    panel, text, zoom = SHOTS[name][2:]
    if panel:
        frame._strip._click(frame._strip._key_to_btn[panel])
    frame.canvas.set_zoom(zoom * frame.GetDPIScaleFactor())
    editor = frame.editor
    editor.set_index(len(editor.target.get_text()) - 1)


def select(frame, text):
    editor = frame.editor
    i = editor.target.get_text().find(text)
    editor.set_index(i)
    editor.set_index(i + len(text), extend=True)


def shoot(name):
    """make the picture of name in a window of its own (in one process
    they disturb each other: black pictures)"""
    app = App(redirect=False)
    load_formats()
    frame = open_frame(name)
    preview = None
    if name == 'markdown':
        frame.show_markdown()
        preview = frame._markdown_preview
        preview.SetClientSize(frame.FromDIP(wx.Size(620, 640)))

    def save():
        bmp = capture(frame)
        if preview:  # the page alone beside it, without the icon strip
            bmp = side_by_side(capture(frame.canvas), capture(preview))
        out = os.path.join(HERE, name + '.png')
        bmp.SaveFile(out, wx.BITMAP_TYPE_PNG)
        print(out, flush=True)
        os._exit(0)  # (no questions on closing)
    wx.CallLater(1000, prepare, frame, name)
    # the cursor in view only once the layout is complete
    wx.CallLater(2500, frame.canvas.adjust_viewport)
    if SHOTS[name][3]:
        wx.CallLater(3000, select, frame, SHOTS[name][3])
    wx.CallLater(4000, save)
    app.MainLoop()


def main():
    if len(sys.argv) > 1:
        shoot(sys.argv[1])
        return
    for name in SHOTS:
        subprocess.run([sys.executable, __file__, name], check=True)


if __name__ == '__main__':
    main()
