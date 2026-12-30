from ..textmodel import TextModel
from ..textmodel.styles import Style, updated_style
from ..textmodel.viewbase import overridable_property, ViewBase

from ..layout.cairodevice import CairoDevice, defaultstyle
from ..layout.testdevice import TESTDEVICE
from ..layout.simplelayout import SimpleBuilder
from ..layout.rect import Rect
from ..layout import annotation
from ..layout import marks
from . import spellcheck

import io
import wx
import string
import sys
from math import ceil
from ..footnotes.footnotes import footnote_anchored_at, FootnoteAnchorBox
from ..io import txlio
from ..io.texeltreeformat import ParseError

# Miniword's own clipboard format: a part of a text as TXL (see txlio.dumps)
CLIPBOARD_FORMAT = "miniword-txl"


"""
TODO:
- on paste, named styles must be mapped to the existing ones; a mechanism
  for this is still missing
- same for images: pasting images must create the corresponding blobs
"""
class TextCanvas(wx.ScrolledWindow, ViewBase):
    """
    - Renders on model changes
    - Has an Editor as optional attribute
    - If Editor is None, no cursor is shown
    """
    _scrollrate = 10, 10

    zoom = overridable_property('zoom')
    scale = overridable_property('scale')
    layout = overridable_property('layout')
    _zoom = 1.0
    min_zoom    = 0.2
    max_zoom    = 5.0
    zoom_factor = 1.1
    hcenter     = True

    # annotations: dict flow -> list of (i1, i2) or (i1, i2, color), drawn by draw()
    highlights = {}
    squiggles  = {}


    def __init__(self, parent, model, builder, editor=None, pos=wx.DefaultPosition,
                 size=wx.DefaultSize, style=0):
        ViewBase.__init__(self)
        self.editor = editor
        self.model = model
        if editor is not None:
            self.add_model(editor)
        self.builder = builder
        wx.ScrolledWindow.__init__(self, parent, -1,
                                   pos, size,
                                   style | wx.WANTS_CHARS)
        if wx.Platform == '__WXMSW__':
            self.SetDoubleBuffered(True)
        try:
            wx.ScrolledWindow.DisableKeyboardScrolling(self)
        except AttributeError:
            pass
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_ERASE_BACKGROUND, lambda event: None)
        self.Bind(wx.EVT_CHAR, self.on_char)
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_LEFT_DOWN, self.on_leftdown)
        self.Bind(wx.EVT_LEFT_UP, self.on_leftup)
        self.Bind(wx.EVT_LEFT_DCLICK, self.on_leftdclick)
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.Bind(wx.EVT_MOUSEWHEEL, self.on_mousewheel)
        self.Bind(wx.EVT_KILL_FOCUS, self.on_focus)
        self.Bind(wx.EVT_SET_FOCUS, self.on_focus)

        self.timer = wx.Timer(self)
        self.timer.Start(500)  # 2x per second
        self.Bind(wx.EVT_TIMER, self.on_blink)
        self.Bind(wx.EVT_WINDOW_DESTROY, self.on_destroy)

        # key = (keycode, control, alt)
        self.actions = {
            (wx.WXK_ESCAPE, False, False): 'dump_info',
            (wx.WXK_ESCAPE, True,  False): 'dump_boxes',
            (wx.WXK_RIGHT,  True,  False): 'move_word_end',
            (wx.WXK_RIGHT,  False, False): 'move_right',
            (wx.WXK_LEFT,   True,  False): 'move_word_begin',
            (wx.WXK_LEFT,   False, False): 'move_left',
            (wx.WXK_DOWN,   True,  False): 'move_paragraph_end',
            (wx.WXK_DOWN,   False, False): 'move_down',
            (wx.WXK_UP,     True,  False): 'move_paragraph_begin',
            (wx.WXK_UP,     False, False): 'move_up',
            (wx.WXK_HOME,   False, False): 'move_line_start',
            (wx.WXK_END,    False, False): 'move_line_end',
            (wx.WXK_HOME,   True,  False): 'move_document_start',
            (wx.WXK_END,    True,  False): 'move_document_end',
            (wx.WXK_PAGEDOWN, False, False): 'move_page_down',
            (wx.WXK_PAGEUP,   False, False): 'move_page_up',
            (wx.WXK_PAGEUP,   True,  False): 'move_document_start',
            (wx.WXK_PAGEDOWN, True,  False): 'move_document_end',
            (wx.WXK_RETURN, False, False): 'insert_newline',
            (wx.WXK_BACK,   False, False): 'del_left',
            (wx.WXK_DELETE, False, False): 'delete',
            (3,  True, False): 'copy',
            (24, True, False): 'cut',
            (26, True, False): 'undo',
            (11, True, False): 'del_line_end',
            (wx.WXK_BACK, True, False): 'del_word_left',
            (1,  True, False): 'select_all',
            (2,  True, False): 'bold',             # Ctrl+B
            (9,  True, False): 'italic',           # Ctrl+I
            (21, True, False): 'underline',        # Ctrl+U
            (25, True, False): 'redo',             # Ctrl+Y (Ctrl+R is "Reload" in the File menu)
            (wx.WXK_LEFT,  False, True): 'dedent',          # Alt+Left
            (wx.WXK_RIGHT, False, True): 'indent',          # Alt+Right
            (wx.WXK_UP,    False, True): 'move_par_up',     # Alt+Up
            (wx.WXK_DOWN,  False, True): 'move_par_down',   # Alt+Down
            (20, True, False): 'cycle_list_type',  # Ctrl+T
            (116, False, True): 'cycle_basestyle', # Alt+t
            (84,  False, True): 'cycle_basestyle', # Shift+Alt+T
        }

    def get_layout(self):
        return self.builder.layout

    def get_zoom(self):
        return self._zoom

    def set_zoom(self, zoom):
        self._zoom = zoom

    def step_zoom(self, factor):
        self.set_zoom(max(self.min_zoom, min(self.max_zoom, self.zoom * factor)))
    
    def get_scale(self):
        try:
            dpi = self.GetDPI().y
        except AttributeError:
            dpi = wx.ScreenDC().GetPPI()[1]
        return self.builder.device.get_scale(dpi, self.zoom)

    def reset_blink(self):
        self.builder.device.reset_blink()
        
    def refresh(self):
        try:
            self.Refresh()
        except RuntimeError: # happens during close
            pass

    def get_client_size(self):
        return self.GetClientSize()

    def content_offset(self):
        # center the document horizontally; vertically it stays top-aligned
        self.builder.assure_y(1) # make sure layout has its final width
        cw, _ = self.GetClientSize()
        vw = int(self.layout.width * self.scale)
        ox = (cw - vw) // 2 if self.hcenter and vw < cw else 0
        return ox, 0

    # --- timer / focus ---

    def on_blink(self, event):
        self.refresh()

    def on_destroy(self, event):
        if self.timer.IsRunning():
            self.timer.Stop()
        event.Skip()

    def on_focus(self, event):
        self.refresh()

    def on_size(self, event):
        self.adjust_viewport()

    # --- keyboard ---

    def on_char(self, event):
        if self.editor is None:
            return
        if self.editor.controller.on_key(event.GetKeyCode(), event):
            return
        keycode = event.GetKeyCode()
        ukey = event.GetUnicodeKey()
        ctrl = event.ControlDown()
        shift = event.ShiftDown()
        alt = event.AltDown()
        action = self.actions.get((keycode, ctrl, alt))

        if action is not None:
            self.editor.controller.handle_action(action, shift)
            return

        # Ctrl-Sequences are used for menu shortcuts -> Skip the event
        # so it is handled by wx. 
        if ctrl and not alt:
            # NOTE: AltGr triggers Ctrl in wx and is used only for
            # text here. We therefore have to exclude this case.
            event.Skip()
            return

        if ukey != wx.WXK_NONE:
            with self.editor.atomic():
                self.editor.remove()
                self.editor.insert_text(chr(ukey))
        else:
            event.Skip()
        
    # --- clipboard ---
    
    def to_clipboard(self, textmodel):
        from ..images.images import Image
        from ..images.imageio import png_of
        from ..io.importexport import plain_text
        text = plain_text(textmodel.texel)
        dump = txlio.dumps(textmodel, self.builder.stylesheet).encode('utf-8')
        html = self.copy_html(textmodel)
        png = None  # a single image also as a bitmap, for other programs
        if isinstance(textmodel.texel, Image):
            png = png_of(textmodel.texel)
        def make_data():
            plain = wx.TextDataObject()
            plain.SetText(text)
            txl = wx.CustomDataObject(CLIPBOARD_FORMAT)
            txl.SetData(dump)
            data = wx.DataObjectComposite()
            data.Add(txl, preferred=True)
            if html:
                data.Add(wx.HTMLDataObject(html))
            if png:
                image = wx.Image(io.BytesIO(png), wx.BITMAP_TYPE_PNG)
                data.Add(wx.BitmapDataObject(wx.Bitmap(image)))
            data.Add(plain)
            return data
        self.set_clipboard(make_data)

    def copy_html(self, textmodel):
        """textmodel as HTML for the clipboard (by a plugin, see
        register_copy), or None. A failing export does not stop the
        copy."""
        from ..io.importexport import copy_handlers
        for flavor, handler in copy_handlers():
            if flavor == 'html':
                try:
                    return handler(textmodel, self.builder.stylesheet)
                except Exception:
                    import traceback
                    traceback.print_exc()
        return None

    def text_to_clipboard(self, text):
        """Only plain text, e.g. 'Copy as Markdown'."""
        def make_data():
            plain = wx.TextDataObject()
            plain.SetText(text)
            return plain
        self.set_clipboard(make_data)

    def html_to_clipboard(self, textmodel):
        """Only HTML and plain text, e.g. 'Copy as > HTML'."""
        from ..io.importexport import plain_text
        html = self.copy_html(textmodel)
        text = plain_text(textmodel.texel)
        def make_data():
            plain = wx.TextDataObject()
            plain.SetText(text)
            data = wx.DataObjectComposite()
            if html:
                data.Add(wx.HTMLDataObject(html), preferred=True)
            data.Add(plain)
            return data
        self.set_clipboard(make_data)

    def image_to_clipboard(self, png):
        """Only a bitmap of PNG data, e.g. 'Copy as > Image'."""
        def make_data():
            image = wx.Image(io.BytesIO(png), wx.BITMAP_TYPE_PNG)
            return wx.BitmapDataObject(wx.Bitmap(image))
        self.set_clipboard(make_data)

    def set_clipboard(self, make_data):
        # repeated Open/SetData/Close is a hack to make the clipboard work
        # reliably under linux; on other platforms a single pass suffices,
        # and repeating it there has been observed to wedge the clipboard
        # (Open() then never succeeds again for the rest of the process)
        repeats = 2 if sys.platform.startswith('linux') else 1
        for i in range(repeats):
            data = make_data()  # new each time: SetData takes it
            if not wx.TheClipboard.Open():
                continue
            try:
                wx.TheClipboard.SetData(data)
                wx.TheClipboard.Flush()
                self._clipboard_data = data  # prevent gc of collecting data
            finally:
                wx.TheClipboard.Close()

    def read_clipboard(self):
        """(TextModel, {key: base style}) of the clipboard (ours: TXL,
        else plain text), or None."""
        if wx.TheClipboard.IsOpened():
            return None
        if not wx.TheClipboard.Open():
            return None
        try:
            txl = wx.CustomDataObject(CLIPBOARD_FORMAT)
            plain = wx.TextDataObject()
            if wx.TheClipboard.GetData(txl):
                try:
                    return txlio.loads(bytes(txl.GetData()).decode('utf-8'))
                except (ValueError, ParseError):
                    pass  # not ours after all: plain text
            if wx.TheClipboard.GetData(plain):
                return TextModel(plain.GetText()), {}
        finally:
            wx.TheClipboard.Close()
        return None

    def read_clipboard_data(self, flavor):
        """The clipboard's data in flavor ('html', or a format name such
        as 'miniword-txl') as bytes, or None."""
        fmt = wx.DataFormat(wx.DF_HTML) if flavor == 'html' \
            else wx.DataFormat(flavor)
        if wx.TheClipboard.IsOpened() or not wx.TheClipboard.Open():
            return None
        try:
            data = wx.CustomDataObject(fmt)
            if not wx.TheClipboard.GetData(data):
                return None
            return bytes(data.GetData())
        finally:
            wx.TheClipboard.Close()

    def read_clipboard_image(self):
        """The clipboard's image (e.g. 'Copy image', a screenshot) as
        PNG data, or None."""
        if wx.TheClipboard.IsOpened() or not wx.TheClipboard.Open():
            return None
        try:
            if not wx.TheClipboard.IsSupported(wx.DataFormat(wx.DF_BITMAP)):
                return None
            data = wx.BitmapDataObject()
            if not wx.TheClipboard.GetData(data):
                return None
            stream = io.BytesIO()
            data.GetBitmap().ConvertToImage().SaveFile(
                stream, wx.BITMAP_TYPE_PNG)
            return stream.getvalue()
        finally:
            wx.TheClipboard.Close()

    def read_clipboard_text(self):
        """Return the clipboard's plain-text flavor as a string, or None."""
        if wx.TheClipboard.IsOpened():
            return None
        if not wx.TheClipboard.Open():
            return None
        try:
            plain = wx.TextDataObject()
            if not wx.TheClipboard.GetData(plain):
                return None
            return plain.GetText()
        finally:
            wx.TheClipboard.Close()

    # --- mouse ---

    def on_mousewheel(self, event):
        if not event.ControlDown():
            return event.Skip()  # let wx handle normal scrolling

        old_scale = self.scale
        factor = self.zoom_factor if event.GetWheelRotation() > 0 \
            else 1 / self.zoom_factor
        new_zoom = max(self.min_zoom, min(self.max_zoom, self.zoom * factor))

        cw, ch = self.GetClientSize()
        rx, ry = self._scrollrate
        sx, sy = self.GetViewStart()
        scroll_x, scroll_y = sx * rx, sy * ry

        # content point currently at the viewport center
        cx_content = (scroll_x + cw / 2) / old_scale
        cy_content = (scroll_y + ch / 2) / old_scale

        self.zoom = new_zoom
        new_scale = self.scale

        # virtual size must be updated before scrolling
        layout = self.layout
        self.SetVirtualSize((
            int(layout.width * new_scale), int(layout.height * new_scale)))
        self.SetScrollRate(rx, ry)

        # scroll so the content point stays at the viewport center
        new_scroll_x = cx_content * new_scale - cw / 2
        new_scroll_y = cy_content * new_scale - ch / 2
        self.Scroll(max(0, int(new_scroll_x / rx)), max(0, int(new_scroll_y / ry)))
        self.refresh()

    def box_under(self, x, y):
        """(flow, index, box, (x, y)) of the box under (x, y) in a row
        (content coordinates; then relative to the box), or None."""
        from ..layout.boxes import Box, find_box_at
        flow = self.layout.get_flow(x, y)
        i = self.layout.get_index(x, y, flow)
        if i is None:
            return None
        for j in (i, i - 1):  # right half of a box: the index after it
            found = find_box_at(self.layout, j, Box, flow)
            if found is None:
                continue
            i1, (bx, by), box = found
            if bx <= x < bx + box.width \
                    and by <= y < by + box.height + box.depth:
                return flow, i1, box, (x - bx, y - by)
        return None

    def on_leftdown(self, event):
        editor = self.editor
        if editor.controller.on_leftdown(event):
            return
        x, y = self.window_to_content(event.Position)
        flow  = self.layout.get_flow(x, y)
        i     = self.layout.get_index(x, y, flow)
        if i is not None and event.ControlDown():
            found = self.box_under(x, y)
            if found and isinstance(found[2], FootnoteAnchorBox):
                fn_offset = footnote_anchored_at(editor.root.texel, *found[:2])
                editor.switch_target(1, fn_offset)
                editor.set_index(editor.local_idx(fn_offset))
                wx.CallAfter(self.adjust_viewport)
                self.SetFocus()
                return
            href = editor.root.get_style(max(0, i - 1)).get('href', '')
            if href:
                import webbrowser
                webbrowser.open(href)
                self.SetFocus()
                return
        if i is not None:
            editor.switch_target(flow, i)
            j = editor.local_idx(i)
            editor.set_index(j, extend=event.ShiftDown())
            if editor.controller.click_through:  # installed by the click
                editor.controller.on_leftdown(event)
        self.SetFocus()

    def on_leftup(self, event):
        if self.editor.controller.on_leftup(event):
            self.SetCursor(wx.Cursor(wx.CURSOR_IBEAM))

    def on_motion(self, event):
        editor = self.editor
        if editor and editor.controller.on_motion(event):
            return
        if not event.LeftIsDown():
            x, y    = self.window_to_content(event.Position)
            flow    = self.layout.get_flow(x, y)
            i       = self.layout.get_index(x, y, flow)
            is_link = False
            if i is not None and flow == 0:
                style = editor.root.get_style(max(0, i - 1))
                is_link = bool(style.get('href', ''))
            found = self.box_under(x, y)
            if found and found[2].pointer_at(*found[3]) == 'hand':
                is_link = True  # a click does something
            self.SetCursor(wx.Cursor(wx.CURSOR_HAND if is_link else wx.CURSOR_IBEAM))
            return event.Skip()
        x, y = self.window_to_content(event.Position)
        i = self.layout.get_index(x, y, editor.flow)
        if i is not None:
            j = editor.local_idx(i)
            editor.set_index(j, extend=True)
            
    def on_leftdclick(self, event):
        editor = self.editor
        if not editor:
            return event.Skip()
        
        if editor.try_install_click_controller():
            return
        if editor.controller.on_leftdclick(event):
            return
        x, y = self.window_to_content(event.Position)
        flow = self.layout.get_flow(x, y)
        i = self.layout.get_index(x, y, flow)
        if i is not None:
            editor.switch_target(flow, i)
            j = editor.local_idx(i)
            editor.set_index(j, extend=event.ShiftDown())
            s1, s2 = editor.target.expand_word(j, j)
            editor.selection = s1, s2
            editor.index = j
        self.SetFocus()

            
    # --- painting ---

    def on_paint(self, event):
        if getattr(self.builder, 'busy', False):  # layout incomplete
            wx.PaintDC(self)
            return
        self.queue_update_scroll()

        pdc = wx.PaintDC(self)
        pdc.SetAxisOrientation(True, False)
        device = self.builder.get_device()
        if device.buffering:
            dc = wx.BufferedDC(pdc)
            if not dc.IsOk():
                return
        else:
            dc = pdc

        spx, spy = self.CalcScrolledPosition((0, 0))
        ox, oy   = self.content_offset()
        px, py   = spx + ox, spy + oy

        dc.SetBackgroundMode(wx.SOLID)
        dc.SetBackground(wx.Brush(self.GetBackgroundColour()))
        dc.Clear()
        region = self.GetUpdateRegion()
        rx, ry, rw, rh = region.Box
        dc.SetClippingRegion(rx - 1, ry - 1, rw + 2, rh + 2)
        painter = device.create_painter(dc, origin=(px, py), zoom=self.zoom)

        self.draw(painter)
        dc = None
        painter = None

    def has_focus(self):
        return wx.Window.FindFocus() is self

    # --- scroll ---

    # Delay of the scroll update in ms. Below the blink interval (500 ms):
    # each blink paints and so restarts it.
    scroll_delay = 300
    scroll_timer = None  # wx.CallLater for _update_scroll

    def queue_update_scroll(self):
        """_update_scroll a little later, not in the paint: a new size
        repaints the window. Each call restarts the delay."""
        if self.scroll_timer is None:
            self.scroll_timer = wx.CallLater(
                self.scroll_delay, self.queued_update_scroll)
        else:
            self.scroll_timer.Start(self.scroll_delay)

    def queued_update_scroll(self):
        if self:  # not destroyed meanwhile
            self._update_scroll()

    def _update_scroll(self):
        """Update scroll parameters (virtual size & scroll rate)."""
        layout = self.layout
        scale = self.scale
        w = int(layout.width * scale)
        h = int(layout.height * scale)
        vw, vh = self.GetVirtualSize()
        if vw == w and vh == h:
            return
        # While building, the height doesn't shrink (keeps the scroll
        # position); the width is the pages' width.
        if not self.layout.is_finished:
            h = max(h, vh)
        if vw == w and vh == h:
            return
        self.SetVirtualSize((w, h))
        self.SetScrollRate(*self._scrollrate)

    def get_viewport(self):
        w, h = self.GetClientSize()
        x1, y1 = self.window_to_content((0, 0))
        x2, y2 = self.window_to_content((w, h))
        return Rect(x1, y1, x2, y2)
    
    def adjust_viewport(self):
        if getattr(self.builder, 'busy', False):  # layout incomplete
            return
        layout = self.layout
        if len(layout) == 0:
            return
        editor = self.editor
        flow = editor.flow
        i = editor.abs_idx(editor.index)
        if i > layout.length[flow]:
            return
        cursor = layout.get_rect(i, flow)
        vp = self.get_viewport()
        fw, fh = self._scrollrate
        scale = self.scale
        w, h = self.GetClientSize()
        firstcol, firstrow = self.GetViewStart()

        if cursor.y1 <= vp.y1:
            firstrow = int(cursor.y1 * scale / fh)
        elif cursor.y2 > vp.y2:
            firstrow = ceil((cursor.y2 * scale - h) / fh)

        if cursor.x1 <= vp.x1:
            firstcol = int(cursor.x1 * scale / fw)
        elif cursor.x2 > vp.x2:
            firstcol = ceil((cursor.x2 * scale - w) / fw)

        if (firstcol, firstrow) != self.GetViewStart():
            self.Scroll(firstcol, firstrow)

    def window_to_content(self, pos):
        """Calculates content coordinates from window-coordinates,
        accounts for scroll position."""
        scale = self.scale
        x, y = self.CalcUnscrolledPosition(pos)
        ox, oy = self.content_offset()
        return (x - ox) / scale, (y - oy) / scale

    def export_pdf(self, path):
        from ..io.pdf import write_pdf
        self.builder.assure_finished()
        write_pdf(self.layout.childs, path)

    ### Drawing

    show_marks = True  # formatting marks, see layout.marks
    show_spelling = False  # page.spelling, see texteditor.spellcheck

    def draw_background(self, painter):
        self.layout.draw_background(painter)

    def draw(self, painter):
        layout = self.layout
        self.builder.assure_rect(self.get_viewport())
        self.draw_background(painter)
        for flow, items in self.highlights.items():
            for i1, i2, *color in items:
                annotation.highlight(painter, layout.iter_boxes(flow), i1, i2, *color)
        layout.draw(painter)
        for flow, items in self.squiggles.items():
            for i1, i2, *color in items:
                annotation.squiggle(painter, layout.iter_boxes(flow), i1, i2, *color)
        if self.show_spelling:
            for flow, item, i1, i2 in spellcheck.squiggles(self):
                annotation.squiggle(painter, [item], i1, i2)
        if self.show_marks:  # screen only: print and PDF don't come here
            for flow in (0, 1):
                marks.draw_marks(painter, layout.iter_boxes(flow))
        if self.editor is not None:
            self.editor.controller.draw(painter)

    def draw_cursor(self, painter):
        # note that draw_cursor is called by editor
        if not self.has_focus():
            return
        editor = self.editor
        style = Style(**editor.get_current_style())  # a dict
        i = editor.abs_idx(editor.index)
        self.layout.draw_cursor(i, editor.flow, painter, style)

    def draw_selection(self, painter):
        # note that draw_selection is called by editor
        editor = self.editor
        for j1, j2 in editor.selected_ranges():
            i1, i2 = editor.abs_idxs(j1, j2)
            self.layout.draw_selection(i1, i2, editor.flow, painter)
            
    def model_changed(self, *args):
        self.refresh()
    

def test_00():
    "simplebuilder as view"
    model = TextModel()
    builder = SimpleBuilder(model, maxw=100)
    assert builder.model.views == [builder]

    builder.rebuild()
    s = str(builder.layout)
    assert s == "SimpleLayout[Paragraph[Row[ENDBOX]]]"

    model.insert_text(0, 'Hi Chris!')
    s = str(builder.layout)
    assert s == "SimpleLayout[Paragraph[Row[TB('Hi Chris!'), ENDBOX]]]"

def test_01():
    "pagebuilder as view"
    from ..core.stylesheet import testsheet
    from ..layout.rowfactory import Factory
    from ..layout.pagebuilder import PageBuilder
    
    app = wx.App(redirect=False)    
    model = TextModel()
    factory = Factory(testsheet)
    builder = PageBuilder(model, factory)
    assert builder.model.views == [builder]

    model.insert_text(0, 'Hi Chris!')
    builder.assure_finished()
    assert len(builder.layout)

def demo_00():
    "Texteditor based on simplebuilder" 
    app = wx.App(redirect=True)
    model = TextModel()
    builder = SimpleBuilder(model, device=CairoDevice(), maxw=100)
    builder.rebuild()
    
    from .editor import Editor
    editor = Editor(model)

    frame = wx.Frame(None)
    win = wx.Panel(frame)
    canvas = TextCanvas(win, model, builder, editor)
    canvas.hcenter = False
    editor.canvas = canvas
    
    box = wx.BoxSizer(wx.VERTICAL)
    box.Add(canvas, 1, wx.ALL | wx.GROW, 1)
    win.SetSizer(box)
    win.SetAutoLayout(True)
    frame.Show()

    editor.root.insert_text(0, 'Hi\nChris!')
    app.MainLoop()

def demo_01():
    "Texteditor based on the pages builder"     
    from ..layout.pagebuilder import PageBuilder
    from ..core.stylesheet import testsheet
    from ..layout.rowfactory import Factory
        
    app = wx.App(redirect=True)
    model = TextModel()
    factory = Factory(testsheet, device=CairoDevice())
    builder = PageBuilder(model, factory)    
    
    from .editor import Editor
    editor = Editor(model)

    frame = wx.Frame(None)
    win = wx.Panel(frame)
    canvas = TextCanvas(win, model, builder, editor)
    editor.canvas = canvas
    
    box = wx.BoxSizer(wx.VERTICAL)
    box.Add(canvas, 1, wx.ALL | wx.GROW, 1)
    win.SetSizer(box)
    win.SetAutoLayout(True)
    frame.Show()

    editor.root.insert_text(0, 'Hi\nChris!')
    builder.rebuild()
    builder.assure_index(len(model))
    
    assert builder.model is model
    assert len(builder.layout) == len(model)+1
    app.MainLoop()

def demo_02():
    "Footnotes"
    from ..textmodel.submodel import mk_test, _get_text
    from ..layout.pagebuilder import PageBuilder
    from ..core.stylesheet import testsheet
    from ..layout.rowfactory import Factory
        
    app = wx.App(redirect=True)
    model = mk_test()
    factory = Factory(testsheet, device=CairoDevice())
    builder = PageBuilder(model, factory)    
    
    from .editor import TwoFlowEditor
    editor = TwoFlowEditor(model)

    frame = wx.Frame(None)
    win = wx.Panel(frame)
    canvas = TextCanvas(win, model, builder, editor)
    editor.canvas = canvas
    
    box = wx.BoxSizer(wx.VERTICAL)
    box.Add(canvas, 1, wx.ALL | wx.GROW, 1)
    win.SetSizer(box)
    win.SetAutoLayout(True)
    frame.Show()

    editor.switch_target(1, 102)
    builder.rebuild()
    builder.assure_index(len(model))
    
    assert builder.model is model
    assert len(builder.layout) == len(model)+1

    if 1:
        from ..ui import testing
        l = locals()
        l.update(globals())
        testing.pyshell(l)

    app.MainLoop()

