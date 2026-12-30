# -*- coding: utf-8 -*-

"""
Tests for pasting HTML (e.g. from a browser) and Markdown, and for
loading their images from data URIs, files and the web (fetch_image).
IDs PASTE-n.

Run with: python runtests.py miniword/tests/test_paste.py
"""

import base64
import io
import os
import tempfile
import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler

import wx

from ..core.document import Document
from ..images.images import fetch_image, iter_images
from ..io.htmlfilter import clipboard_html, html_text_to_fragment
from ..io.mdfilter import md_text_to_fragment
from ..textmodel.textmodel import TextModel
from ..texteditor.textcanvas import CLIPBOARD_FORMAT
from .guitest import app, close


def png(width=2, height=2):
    """PNG data of a small image."""
    app()
    stream = io.BytesIO()
    wx.Image(width, height).SaveFile(stream, wx.BITMAP_TYPE_PNG)
    return stream.getvalue()


def pasted(html):
    """(model, images) of html pasted into a new document."""
    model = TextModel('')
    model.texel = html_text_to_fragment(html, Document())
    return model, list(iter_images(model.texel))


def style_of(model, word):
    return model.get_style(model.get_text().index(word))


def test_PASTE_1():
    "PASTE-1: the clipboard's HTML in UTF-8 or UTF-16 (Firefox) is decoded"
    html = '<p>Wal – Säugetier</p>'
    for data in (html.encode('utf-8'), html.encode('utf-16'),
                 html.encode('utf-16-le')):
        assert clipboard_html(data) == html


def test_PASTE_2():
    "PASTE-2: no whitespace-only paragraphs around a browser fragment"
    model, _ = pasted('<html><body>\n<!--StartFragment--><p>Wal</p>'
                      '<!--EndFragment-->\n</body>\n</html>')
    assert model.get_text() == 'Wal\n'


def test_PASTE_3():
    "PASTE-3: bold, italic and strike from CSS and <s>/<del>"
    model, _ = pasted(
        '<p><span style="font-weight:700">fett</span> '
        '<span style="font-weight: bold">auch</span> '
        '<span style="font-weight:400">normal</span> '
        '<span style="font-style:italic">schraeg</span> '
        '<span style="text-decoration: line-through">alt</span> '
        '<s>weg</s> <del>raus</del></p>')
    assert style_of(model, 'fett').get('bold') is True
    assert style_of(model, 'auch').get('bold') is True
    assert not style_of(model, 'normal').get('bold')
    assert style_of(model, 'schraeg').get('italic') is True
    for word in ('alt', 'weg', 'raus'):
        assert style_of(model, word).get('strike') is True, word


def test_PASTE_4():
    "PASTE-4: fetch_image reads data URIs and files (path, file://, relative)"
    data = png()
    uri = 'data:image/png;base64,' + base64.b64encode(data).decode()
    assert fetch_image(uri) == data
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, 'bild 1.png')
        with open(path, 'wb') as f:
            f.write(data)
        text = os.path.join(folder, 'notes.txt')
        with open(text, 'wb') as f:
            f.write(b'no image')
        assert fetch_image(path) == data
        from pathlib import Path
        assert fetch_image(Path(path).as_uri()) == data  # file:// URL
        assert fetch_image('bild 1.png', folder) == data
        assert fetch_image(text) is None  # not an image
        assert fetch_image(os.path.join(folder, 'missing.png')) is None


def serve(folder):
    """A local web server for folder: (server, base URL)."""
    class Quiet(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kw):
            super().__init__(*args, directory=folder, **kw)

        def log_message(self, *args):
            pass
    server = HTTPServer(('127.0.0.1', 0), Quiet)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, 'http://127.0.0.1:%d/' % server.server_port


def test_PASTE_5():
    "PASTE-5: fetch_image loads from the web; not found gives None"
    data = png()
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, 'wal.png'), 'wb') as f:
            f.write(data)
        server, url = serve(folder)
        try:
            assert fetch_image(url + 'wal.png') == data
            assert fetch_image(url + 'missing.png') is None
        finally:
            server.shutdown()


def test_PASTE_6():
    "PASTE-6: pasted HTML: data URIs embedded, paths and URLs linked"
    data = png()
    uri = 'data:image/png;base64,' + base64.b64encode(data).decode()
    model, images = pasted('<p>A <img src="%s" alt="Eins"> B '
                           '<img src="/x/wal.png" alt="Wal"> C '
                           '<img src="https://x.org/b.png"></p>' % uri)
    assert [(i.content, i.path, i.alt) for i in images] == [
        (data, None, 'Eins'), (None, '/x/wal.png', 'Wal'),
        (None, 'https://x.org/b.png', '')]
    assert model.get_text().startswith('A \x0c B \x0c C')


def test_PASTE_7():
    "PASTE-7: Markdown images: linked, pasted and imported; saved as paths"
    from ..io import mdfilter
    from ..images import imageio
    data = png()
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, 'wal.png'), 'wb') as f:
            f.write(data)
        model = TextModel('')
        model.texel = md_text_to_fragment(
            'Ein ![Wal](https://x.org/wal.png) !\n', Document())
        assert [(i.content, i.path) for i in iter_images(model.texel)] \
            == [(None, 'https://x.org/wal.png')]
        md = os.path.join(folder, 'text.md')
        text = '# Titel\n\n![Wal](wal.png)\n'  # relative
        with open(md, 'w') as f:
            f.write(text)
        document = mdfilter._load(md)
        images = list(iter_images(document.textmodel.texel))
        path = os.path.join(folder, 'wal.png')
        assert [(i.content, i.path, i.relative) for i in images] == \
            [(None, path, True)]
        assert imageio.external_content(path) == data
        out = os.path.join(folder, 'out.md')
        mdfilter._save(document, out)
        assert open(out).read() == text  # the README stays as it was
        os.makedirs(os.path.join(folder, 'sub'), exist_ok=True)
        out = os.path.join(folder, 'sub', 'out.md')
        mdfilter._save(document, out)
        assert '![Wal](../wal.png)' in open(out).read()


def test_PASTE_10():
    "PASTE-10: load_urls loads the web images of a pasted fragment"
    from ..images import imageio
    data = png(6)
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, 'wal.png'), 'wb') as f:
            f.write(data)
        server, url = serve(folder)
        try:
            model, images = pasted('<img src="%swal.png"> <img src="x.png">'
                                   % url)
            assert imageio.external_content(url + 'wal.png') is None
            assert imageio.load_urls(model.texel) == 0  # none failed
            assert imageio.external_content(url + 'wal.png') == data
            model, images = pasted('<img src="%smissing.png">' % url)
            assert imageio.load_urls(model.texel) == 1
        finally:
            server.shutdown()


def test_PASTE_8():
    "PASTE-8: with_bitmap embeds the bitmap only into a lone image"
    from ..ui.mainwindow import with_bitmap
    bitmap = png(8)
    model, _ = pasted('<img src="https://x.org/wal.webp" alt="Wal">')
    images = list(iter_images(with_bitmap(model.texel, bitmap)))
    assert [(i.content, i.path, i.alt) for i in images] == \
        [(bitmap, 'https://x.org/wal.webp', 'Wal')]
    for html in ('<p>Text <img src="a.png"></p>',     # Office: a preview
                 '<img src="a.png"><img src="b.png">', '<p>nur Text</p>'):
        model, _ = pasted(html)
        assert with_bitmap(model.texel, bitmap) is model.texel, html


def test_PASTE_9():
    "PASTE-9: the canvas leaves Ctrl+V to the menu (paste with HTML)"
    from ..texteditor.editor import Editor
    from ..texteditor.textcanvas import TextCanvas
    from ..layout.pagebuilder import PageBuilder
    from ..layout.rowfactory import Factory
    from ..layout.cairodevice import CairoDevice
    app()
    frame = wx.Frame(None)
    try:
        document = Document()
        model = document.textmodel
        builder = PageBuilder(
            model, Factory(document.basestyles, device=CairoDevice()))
        builder.settings = document.settings
        builder.rebuild()
        editor = Editor(model)
        canvas = TextCanvas(frame, model, builder, editor)
        editor.canvas = canvas
        event = wx.KeyEvent(wx.wxEVT_CHAR)
        event.SetKeyCode(22)  # Ctrl+V
        event.SetControlDown(True)
        event.Skip(False)
        canvas.on_char(event)
        assert event.GetSkipped()
    finally:
        frame.Destroy()


class FakeClipboard:
    """Stands in for the canvas' clipboard access: {flavor: bytes}, an
    image (PNG data) and plain text."""
    def __init__(self, data=None, image=None, text=None):
        self.data, self.image, self.text = data or {}, image, text

    def install(self, canvas):
        canvas.read_clipboard_data = self.data.get
        canvas.read_clipboard_image = lambda: self.image
        canvas.read_clipboard_text = lambda: self.text
        canvas.read_clipboard = \
            lambda: self.text and (TextModel(self.text), {})


def clear(frame):
    """Remove the whole text, through the editor (moves the cursor)."""
    frame.editor.selection = (0, len(frame.document.textmodel))
    frame.editor.remove()


def main_frame():
    from ..ui.mainwindow import MainFrame
    app()
    return MainFrame(Document())


def test_PASTE_11():
    "PASTE-11: paste: a registered flavor (a lone image with the bitmap), "
    "else the bitmap, else text"
    frame = main_frame()
    try:
        model = frame.document.textmodel
        FakeClipboard({'html': b'<h2>Titel</h2>'}, png()).install(
            frame.editor.canvas)
        frame.paste()
        assert model.get_text() == 'Titel\n'
        clear(frame)
        image = png(8)
        FakeClipboard({'html': b'<img src="x.png">'}, image).install(
            frame.editor.canvas)
        frame.paste()  # just an image: the bitmap, with its origin
        assert [(i.content, i.path) for i in iter_images(model.texel)] \
            == [(image, 'x.png')]
        clear(frame)
        FakeClipboard({}, image).install(frame.editor.canvas)
        frame.paste()  # a screenshot
        assert [(i.content, i.path) for i in iter_images(model.texel)] \
            == [(image, None)]
        clear(frame)
        FakeClipboard(text='plain').install(frame.editor.canvas)
        frame.paste()
        assert model.get_text() == 'plain'
    finally:
        close(frame)


def submenu(frame, label, after):
    """The submenu label of the Edit menu (it follows the entry after)
    and its entries' labels."""
    bar = frame.GetMenuBar()
    edit = bar.GetMenu(bar.FindMenu('Edit'))
    texts = entries(edit)
    assert texts.index(label) == texts.index(after) + 1, texts
    menu = edit.FindItemByPosition(texts.index(label)).GetSubMenu()
    return menu, entries(menu)


def entries(menu):
    return [item.GetItemLabel() for item in menu.GetMenuItems()]


def choose(frame, menu, label):
    item = menu.FindItemByPosition(entries(menu).index(label))
    frame.ProcessEvent(wx.CommandEvent(wx.wxEVT_MENU, item.GetId()))


def test_PASTE_12():
    "PASTE-12: 'Paste from' after Paste: Plain Text (Ctrl+Shift+V), and "
    "what plugins register (Markdown); HTML: the clipboard's HTML (also "
    "beside MiniWord's format), else its text as HTML"
    frame = main_frame()
    try:
        menu, labels = submenu(frame, 'Paste &from', '&Paste\tCtrl+V')
        assert labels[0] == 'Plain &Text\tCtrl+Shift+V'
        assert {'&Markdown', '&HTML'} <= set(labels), labels
        model = frame.document.textmodel
        FakeClipboard(text='# Titel\n').install(frame.editor.canvas)
        choose(frame, menu, '&Markdown')
        assert model.get_text() == 'Titel\n'
        assert model.get_parstyle(0).get('base') == 'h1'
        clear(frame)
        choose(frame, menu, 'Plain &Text\tCtrl+Shift+V')
        assert model.get_text() == '# Titel\n'
        clear(frame)
        FakeClipboard(text='<p>a <b>b</b></p>').install(frame.editor.canvas)
        choose(frame, menu, '&HTML')
        assert model.get_text() == 'a b\n'
        assert model.get_style(2).get('bold') is True
        clear(frame)
        FakeClipboard({'html': b'<p><i>c</i></p>', CLIPBOARD_FORMAT: b'x'},
                      text='c').install(frame.editor.canvas)
        choose(frame, menu, '&HTML')
        assert model.get_style(0).get('italic') is True
    finally:
        close(frame)


def test_PASTE_19():
    "PASTE-19: 'Copy as' after Copy: Plain Text, Markdown as text; HTML "
    "as HTML and text (not MiniWord's format); Image (only for one image, "
    "formula or part of one) as a bitmap alone"
    from ..formulas.latex import formula
    from ..images.images import Image
    from ..textmodel.texeltree import Group, Text, NL, length
    frame = main_frame()
    try:
        menu, labels = submenu(frame, 'Copy &as', '&Copy\tCtrl+C')
        assert labels[0] == 'Plain &Text' and labels[-1] == '&Image'
        copied = []
        canvas = frame.editor.canvas
        canvas.text_to_clipboard = copied.append
        canvas.image_to_clipboard = copied.append
        canvas.set_clipboard = lambda make_data: copied.append(make_data())
        editor, model = frame.editor, frame.document.textmodel
        new = model.create_textmodel()
        math = formula('x^{2}')
        new.texel = Group([Text('a '), math, Image(png(4)), NL])
        model.insert(0, new)
        editor.selection = (0, len(model) - 2)
        for label in ('Plain &Text', '&Markdown', '&HTML'):
            choose(frame, menu, label)
        assert copied[:2] == ['a $x^{2}$', 'a $x^{2}$\n'], copied
        html = wx.DataFormat(wx.DF_HTML)
        assert copied[2].IsSupported(html)
        assert '\\(x^{2}\\)' in copied[2].GetObject(html).GetHTML()
        assert copied[2].IsSupported(wx.DataFormat(wx.DF_UNICODETEXT))
        assert not copied[2].IsSupported(wx.DataFormat(CLIPBOARD_FORMAT))
        assert frame.selected_picture() is None  # text, not one picture
        choose(frame, menu, '&Image')
        assert len(copied) == 3
        n = length(math)
        # the formula, a part of it (x), the image
        for selection in ((2, 2 + n), (3, 4), (2 + n, 3 + n)):
            editor.selection = selection
            assert frame.selected_picture() is not None
            choose(frame, menu, '&Image')
            assert copied[-1].startswith(b'\x89PNG'), copied[-1][:8]
        def size(data):
            image = wx.Image(io.BytesIO(data), wx.BITMAP_TYPE_PNG)
            return image.GetWidth(), image.GetHeight()
        assert size(copied[-3])[0] > size(copied[-2])[0] > 20  # (4 px/pt)
        assert size(copied[-1]) == (4, 2)
    finally:
        close(frame)


def test_PASTE_13():
    "PASTE-13: width/height of an <img> become its scale"
    data = png(10)  # 10 x 2 pixels
    uri = 'data:image/png;base64,' + base64.b64encode(data).decode()
    for attrs, scale in (('width="5"', (0.5, 0.5)),
                         ('height="4px"', (2.0, 2.0)),
                         ('width="20" height="1"', (2.0, 0.5)),
                         ('width="50%"', (1.0, 1.0)), ('', (1.0, 1.0))):
        _, images = pasted('<img src="%s" %s>' % (uri, attrs))
        assert (images[0].scale_x, images[0].scale_y) == scale, attrs


def test_PASTE_14():
    "PASTE-14: pasting loads web images at once, so their size is known"
    from ..io.htmlfilter import html_clipboard_fragment
    from ..images import imageio
    data = png(40)
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, 'gross.png'), 'wb') as f:
            f.write(data)
        server, url = serve(folder)
        try:
            html = '<p>A <img src="%sgross.png" width="10"></p>' % url
            _, images = pasted(html)  # import: no web access
            assert imageio.external_content(url + 'gross.png') is None
            assert images[0].scale_x == 1.0
            texel = html_clipboard_fragment(html.encode(), Document())
            image, = iter_images(texel)
            assert (image.content, image.path) == (None, url + 'gross.png')
            assert image.scale_x == 0.25
        finally:
            server.shutdown()


def test_PASTE_15():
    "PASTE-15: the bitmap of a lone image shows as large as the image"
    from ..ui.mainwindow import with_bitmap
    from ..images import imageio
    from ..images.images import Image
    from ..textmodel.texeltree import grouped
    url = 'https://x.org/klein.png'
    imageio.external[url] = png(250, 100)  # as if loaded
    try:
        texel = grouped([Image(path=url, scale_x=0.8, scale_y=0.8)])
        image, = iter_images(with_bitmap(texel, png(500, 200)))  # Hi-DPI
        assert image.content is not None and image.path == url
        assert (image.scale_x, image.scale_y) == (0.4, 0.4)
    finally:
        del imageio.external[url]
    texel = grouped([Image(path='https://x.org/unbekannt.png')])
    image, = iter_images(with_bitmap(texel, png(500)))
    assert image.scale_x == 1.0  # size unknown: the bitmap as it is


def texels_in(texel):
    """All leaf texels of texel, also inside tables (containers)."""
    from ..textmodel.texeltree import iter_childs
    if texel.is_group or texel.is_container:
        for *_, child in iter_childs(texel):
            yield from texels_in(child)
    else:
        yield texel


def test_PASTE_16():
    "PASTE-16: table cells keep their formatting and images"
    from ..tables.tables import Table
    data = png(6)
    uri = 'data:image/png;base64,' + base64.b64encode(data).decode()
    model, images = pasted(
        '<table><tr><th>Name</th><th>Bild</th></tr>'
        '<tr><td><b>Wal</b> und <a href="https://x.org">mehr</a></td>'
        '<td><img src="%s" alt="Wal"></td></tr></table><p>Danach</p>' % uri)
    assert [i.content for i in images] == [data]
    table, = [t for t in texels_in_tables(model.texel)]
    leaves = list(texels_in(table))
    assert any(isinstance(t, type(images[0])) for t in leaves)
    styles = {t.text: t.style for t in leaves if getattr(t, 'text', '')
              in ('Wal', 'mehr')}
    assert styles['Wal'].get('bold') is True
    assert styles['mehr'].get('href') == 'https://x.org'
    assert model.get_text().endswith('Danach\n')  # the image stays inside
    assert '\x0c' not in model.get_text()[-8:]


def texels_in_tables(texel):
    """The Table texels in texel."""
    from ..tables.tables import Table
    from ..textmodel.texeltree import iter_childs
    if isinstance(texel, Table):
        yield texel
    elif texel.is_group or texel.is_container:
        for *_, child in iter_childs(texel):
            yield from texels_in_tables(child)


def test_PASTE_17():
    "PASTE-17: Markdown table cells keep formatting and images"
    data = png(6)
    uri = 'data:image/png;base64,' + base64.b64encode(data).decode()
    md = ('| Name | Bild |\n|---|---|\n'
          '| **Wal** und [mehr](https://x.org) | ![Wal](%s) |\n'
          '| *klein* | ~~alt~~ |\n' % uri)
    model = TextModel('')
    model.texel = md_text_to_fragment(md, Document())
    table, = texels_in_tables(model.texel)
    leaves = list(texels_in(table))
    assert [i.content for i in iter_images(table)] == [data]
    styles = {t.text: t.style for t in leaves
              if getattr(t, 'text', '') in ('Wal', 'mehr', 'klein', 'alt')}
    assert styles['Wal'].get('bold') is True
    assert styles['mehr'].get('href') == 'https://x.org'
    assert styles['klein'].get('italic') is True
    assert styles['alt'].get('strike') is True


def test_PASTE_18():
    "PASTE-18: saved as Markdown, table cells keep formatting; '|' escaped"
    from ..io import mdfilter
    from ..tables.tables import Table
    from ..textmodel.texeltree import Text, NL, grouped
    md = ('| Name | Bild |\n|---|---|\n'
          '| **Wal** und [mehr](https://x.org) | *klein* |\n')
    with tempfile.TemporaryDirectory() as folder:
        source = os.path.join(folder, 'in.md')
        with open(source, 'w') as f:
            f.write(md)
        out = os.path.join(folder, 'out.md')
        mdfilter._save(mdfilter._load(source), out)
        text = open(out).read()
    assert '**Wal** und [mehr](https://x.org)' in text
    assert '*klein*' in text
    cell = mdfilter._cell_md(grouped([Text('a | b'), NL, Text('c')]))
    assert cell == 'a \\| b c'  # one line, the pipe escaped
