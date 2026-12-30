import wx

from ..core.respath import package_dir
from .colours import colours, mix


ICONS_DIR = package_dir() / "icons"


def icon(name, size=(20, 20)):
    p = str(ICONS_DIR / name)
    return wx.BitmapBundle.FromSVGFile(p, size)


def themed_icon(name, colour, size=(20, 20)):
    """Render SVG icon with its colours substituted for the current
    theme: #1f1f1f by colour, #cccccc (the faint grid of the border
    icons) by a faint one."""
    svg = (ICONS_DIR / name).read_bytes()
    faint = mix(colour, colours.get('BTNFACE'), 0.2)
    for old, new in ((b'#1f1f1f', colour), (b'#cccccc', faint)):
        svg = svg.replace(old, new.GetAsString(wx.C2S_HTML_SYNTAX).encode())
    return wx.BitmapBundle.FromSVG(svg, wx.Size(*size))


def app_icon_bundle():
    """IconBundle for the MiniWord logo, built at several sizes."""
    logo_svg = str(ICONS_DIR / "miniword.svg")
    bundle = wx.IconBundle()
    for size in (16, 32, 48, 64):
        bmp = wx.BitmapBundle.FromSVGFile(logo_svg, (size, size))
        bundle.AddIcon(wx.Icon(bmp.GetBitmap(wx.Size(size, size))))
    return bundle
