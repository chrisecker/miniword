import weakref
import wx


class ColourManager:
    def __init__(self):
        self._registry  = weakref.WeakKeyDictionary()
        self._custom    = {}
        self._installed = weakref.WeakSet()
        self._callbacks = []

    def define(self, name, fn):
        """Register a custom colour name mapped to a callable."""
        self._custom[name] = fn

    def set(self, widget, attr, colorname):
        """Assign a colour role to a widget attribute, now and on theme change."""
        if widget not in self._registry:
            self._registry[widget] = []
            self._auto_install(widget)
        bindings = self._registry[widget]
        for i, (a, _) in enumerate(bindings):
            if a == attr:
                bindings[i] = (attr, colorname)
                break
        else:
            bindings.append((attr, colorname))
        try:
            setattr(widget, attr, self._resolve(colorname))
            widget.Refresh()
        except RuntimeError:
            del self._registry[widget]

    def register(self, widget, callback):
        """Register a no-arg callback for widgets with custom bitmap drawing."""
        self._auto_install(widget)
        self._callbacks.append(weakref.WeakMethod(callback))

    def get(self, colorname):
        return self._resolve(colorname)

    def _resolve(self, colorname):
        if colorname in self._custom:
            return self._custom[colorname]()
        return wx.SystemSettings.GetColour(getattr(wx, f'SYS_COLOUR_{colorname}'))

    def _auto_install(self, widget):
        top = widget.GetTopLevelParent()
        if isinstance(top, wx.TopLevelWindow) and top not in self._installed:
            top.Bind(wx.EVT_SYS_COLOUR_CHANGED, self._on_change)
            self._installed.add(top)

    def _on_change(self, event):
        self.update()
        event.Skip()

    def update(self):
        dead = []
        for widget, bindings in list(self._registry.items()):
            try:
                for attr, colorname in bindings:
                    setattr(widget, attr, self._resolve(colorname))
                widget.Refresh()
            except RuntimeError:
                dead.append(widget)
        for widget in dead:
            del self._registry[widget]
        live = []
        for ref in self._callbacks:
            cb = ref()
            if cb is not None:
                try:
                    cb()
                except RuntimeError:
                    continue
                live.append(ref)
        self._callbacks = live


colours = ColourManager()

colours.define('ButtonNormal',         lambda: wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE).ChangeLightness(105))
colours.define('ButtonHover',          lambda: wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE).ChangeLightness(90))
colours.define('ButtonPress',          lambda: wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE).ChangeLightness(82))
colours.define('ButtonBorder',         lambda: wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNSHADOW))
colours.define('ButtonBorderDisabled', lambda: wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNSHADOW).ChangeLightness(140))
colours.define('Highlight',            lambda: wx.SystemSettings.GetColour(wx.SYS_COLOUR_HOTLIGHT))
colours.define('WarningRed',           lambda: wx.Colour(200, 0, 0))
def mix(a, b, t):
    """The colours a and b mixed, t of a."""
    return wx.Colour(*(round(t * x + (1 - t) * y)
                       for x, y in zip(a.Get(False), b.Get(False))))


# icons: between the text and its ground (in a light theme about #5a5a5a)
colours.define('IconGrey',             lambda: mix(
    wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT),
    wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE), 0.65))


def accent():
    """The theme's accent colour, on a dark ground lighter."""
    colour = wx.SystemSettings.GetColour(wx.SYS_COLOUR_HIGHLIGHT)
    if colours.get('BTNFACE').GetLuminance() < 0.5:
        return mix(colour, wx.Colour(255, 255, 255), 0.55)
    return colour


# tiles and joined buttons (tilegrid.py, segments.py)
colours.define('Accent', accent)
colours.define('Chosen',               lambda: mix(
    colours.get('Accent'), colours.get('ButtonNormal'), 0.16))
colours.define('TileHover',            lambda: mix(
    colours.get('WINDOWTEXT'), colours.get('ButtonNormal'), 0.07))
colours.define('Caption',              lambda: mix(
    colours.get('WINDOWTEXT'), colours.get('BTNFACE'), 0.62))
colours.define('CanvasBg',             lambda: wx.SystemSettings.GetColour(wx.SYS_COLOUR_BTNFACE).ChangeLightness(93))


APPEARANCES = ('system', 'light', 'dark')  # config 'appearance'
# wxPython 4.3 (wxWidgets 3.3) and later
APPEARANCE_SUPPORTED = hasattr(wx.App, 'SetAppearance')


def set_appearance(name):
    """Use the system's theme, or light or dark (one of APPEARANCES);
    whether it took effect now (Windows: only before the first window,
    else after a restart; without it, Windows shows no dark mode). Older
    wx: nothing (False)."""
    if not APPEARANCE_SUPPORTED:
        return False
    appearance = getattr(wx.App.Appearance, name.capitalize(),
                         wx.App.Appearance.System)
    result = wx.GetApp().SetAppearance(appearance)
    return result == wx.App.AppearanceResult.Ok
