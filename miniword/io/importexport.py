"""
Import/export filter registry.

Plain Text is registered here. Markdown and HTML (mdfilter, htmlfilter,
htmlexport) register themselves when imported, see load_formats().
User plugins can register more filters via register_import / register_export.

Filter tuples:
  _import_filters: (name, [ext, ...], load_fn, lossless)
  _export_filters: (name, [ext, ...], save_fn, lossless, check_fn)
"""

_import_filters = []
_export_filters = []


def register_import(name, extensions, fn, lossless=False):
    _import_filters.append((name, extensions, fn, lossless))


def register_export(name, extensions, fn, lossless=False, check_fn=None):
    _export_filters.append((name, extensions, fn, lossless, check_fn))


_paste_handlers = []    # (flavor, handler)
_paste_as_handlers = []  # (menu label, handler)
_copy_as_handlers = []   # (menu label, handler)
_copy_handlers = []      # (flavor, handler)


def register_paste(flavor, handler):
    """Paste (Ctrl+V) of a clipboard flavor, e.g. 'html': handler(data:
    bytes, document) gives a texel to insert, or None (not for us)."""
    _paste_handlers.append((flavor, handler))


def register_paste_as(label, handler):
    """An entry in 'Paste from' (Edit menu), label: the format, for the
    clipboard's plain text: handler(text, document) gives a texel to
    insert."""
    _paste_as_handlers.append((label, handler))


def register_copy_as(label, handler):
    """An entry in 'Copy as' (Edit menu), label: the format, for the
    selection as plain text: handler(textmodel, document) gives the
    text."""
    _copy_as_handlers.append((label, handler))


def register_copy(flavor, handler):
    """Copy (Ctrl+C) also as a clipboard flavor, e.g. 'html' (for mail
    programs): handler(textmodel, basestyles) gives the text."""
    _copy_handlers.append((flavor, handler))


def copy_handlers():
    return list(_copy_handlers)


def paste_handlers():
    return list(_paste_handlers)


def paste_as_handlers():
    return list(_paste_as_handlers)


def copy_as_handlers():
    return list(_copy_as_handlers)


def find_import_filter(path):
    entry = _find_entry(path, _import_filters)
    return entry[2] if entry else None


def find_export_filter(path):
    entry = _find_entry(path, _export_filters)
    return entry[2] if entry else None


def check_export(path, doc):
    """Return list of warnings for exporting doc to path. Empty = lossless."""
    entry = _find_entry(path, _export_filters)
    if entry is None:
        return []
    _name, _exts, _fn, lossless, check_fn = entry
    if lossless:
        return []
    if check_fn is not None:
        return check_fn(doc)
    return ["This format may not preserve all document features."]


def open_file(path):
    """Load or import path based on extension. Sets doc.home_format.

    Before using the extension-based filter, the file content is sniffed.
    If the content looks like TXL format, the TXL loader is used regardless
    of the file extension. This handles misnamed files (e.g. .md with TXL
    content saved by an older version of the save dialog).

    Raises ValueError if no filter is found for the extension.
    """
    import os
    ext = os.path.splitext(path)[1].lstrip('.').lower()

    if _sniff_txl(path):
        from .txlio import load
        doc = load(path)
        doc.home_format = 'txl'
        return doc

    if ext == 'txl':
        from .txlio import load
        doc = load(path)
        doc.home_format = 'txl'
        return doc

    fn = find_import_filter(path)
    if fn is None:
        raise ValueError("No import filter for '.%s' files." % ext)
    doc = fn(path)
    doc.home_format = ext
    return doc


def _sniff_txl(path):
    """Return True if file content looks like TXL format."""
    import re
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            head = f.read(512)
        return bool(re.match(
            r'^\[(?:document|basestyles|charstyles|liststyles|blobs)\]',  # compat
            head.lstrip()))
    except Exception:
        return False


def open_wildcard():
    """Wildcard for Open dialog: all supported files (default), then TXL,
    then each registered import format individually."""
    all_exts = ['txl'] + [e for _n, extensions, _fn, _l in _import_filters for e in extensions]
    all_pattern = ';'.join('*.' + e for e in all_exts)
    parts = ['All supported files (%s)|%s' % (all_pattern, all_pattern),
             "TXL files (*.txl)|*.txl"]
    for name, extensions, _fn, _lossless in _import_filters:
        pattern = ';'.join('*.' + e for e in extensions)
        parts.append('%s (%s)|%s' % (name, pattern, pattern))
    parts.append('All files (*.*)|*.*')
    return '|'.join(parts)


def saveas_wildcard():
    """Wildcard for Save As dialog: TXL and Markdown together (default),
    TXL, all registered export formats."""
    md = ''.join(';*.' + e for _n, extensions, _fn, _l, _c in _export_filters
                 if 'md' in extensions for e in extensions)
    parts = ["TXL and Markdown (*.txl%s)|*.txl%s" % (md, md),
             "TXL files (*.txl)|*.txl"]
    for name, extensions, _fn, _lossless, _check in _export_filters:
        pattern = ';'.join('*.' + e for e in extensions)
        parts.append('%s (%s)|%s' % (name, pattern, pattern))
    parts.append('All files (*.*)|*.*')
    return '|'.join(parts)


def import_wildcard():
    return _build_wildcard(_import_filters, all_supported=True)


def export_wildcard():
    return _build_wildcard(_export_filters)


def saveas_default_ext(filter_index, home_format='txl'):
    """Return the default extension for a saveas_wildcard filter index, or
    None; for TXL and Markdown the document's own format."""
    first = home_format if home_format == 'md' else 'txl'
    exts = [first, 'txl'] + [e[1][0] for e in _export_filters] + [None]
    return exts[filter_index] if filter_index < len(exts) else None


def export_default_ext(filter_index):
    """Return the default extension for an export_wildcard filter index, or None."""
    exts = [e[1][0] for e in _export_filters] + [None]
    return exts[filter_index] if filter_index < len(exts) else None


def _find_entry(path, filters):
    import os
    ext = os.path.splitext(path)[1].lstrip('.').lower()
    for entry in filters:
        if ext in entry[1]:
            return entry
    return None


def _build_wildcard(filters, all_supported=False):
    parts = []
    if all_supported:
        all_exts = [e for _name, extensions, *_rest in filters for e in extensions]
        pattern = ';'.join('*.' + e for e in all_exts)
        parts.append('All supported files (%s)|%s' % (pattern, pattern))
    for entry in filters:
        name, extensions = entry[0], entry[1]
        pattern = ';'.join('*.' + e for e in extensions)
        parts.append('%s (%s)|%s' % (name, pattern, pattern))
    parts.append('All files (*.*)|*.*')
    return '|'.join(parts)


# ---------------------------------------------------------------------------
# Built-in: Plain Text
# ---------------------------------------------------------------------------

def _load_txt(path):
    from ..core.document import Document
    from ..textmodel.textmodel import TextModel
    with open(path, encoding='utf-8') as f:
        text = f.read()
    doc = Document()
    doc.textmodel = TextModel(text)
    return doc


def _save_txt(doc, path):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(plain_text(doc.textmodel.texel))


def plain_text(texel):
    """The text of texel, a formula as LaTeX in $...$ or $$...$$ as
    Markdown writes it (get_text gives its pieces, one per line)."""
    from ..formulas.texels import MATH, DisplayFormula
    from ..formulas.latex import element_tex
    if isinstance(texel, DisplayFormula):
        return '$$%s$$' % element_tex(texel)
    if isinstance(texel, MATH):
        return '$%s$' % element_tex(texel)
    if texel.is_group or texel.is_container:
        return ''.join(plain_text(child) for child in texel.childs)
    return texel.text


def text_fragment(text, doc):
    """Plain text as a texel to insert, without formatting."""
    from ..textmodel.textmodel import TextModel
    return TextModel(text).texel


def _check_txt(doc):
    from ..textmodel.utils import iter_paragraphs
    from ..textmodel.texeltree import NewLine
    issues = set()
    texel = doc.textmodel.get_xtexel()
    for _i1, _i2, elems in iter_paragraphs(texel, 0):
        nl = elems[-1]
        if not isinstance(nl, NewLine):
            continue
        ps = nl.parstyle
        if ps.get('base') not in (None, doc.basestyles.normal_key()):
            issues.add("paragraph styles (headings, code blocks)")
        if ps.get('paragraph_type', 'normal') != 'normal':
            issues.add("list formatting")
        for elem in elems[:-1]:
            style = getattr(elem, 'style', {})
            if style.get('bold') or style.get('italic'):
                issues.add("bold/italic formatting")
            if any(k not in ('bold', 'italic') for k in style):
                issues.add("character formatting (fonts, colors, etc.)")
    return sorted(issues)


register_import("Plain Text", ["txt"], _load_txt, lossless=False)
register_export("Plain Text", ["txt"], _save_txt, lossless=False, check_fn=_check_txt)
register_copy_as("Plain &Text", lambda model, doc: plain_text(model.texel))
register_paste_as("Plain &Text\tCtrl+Shift+V", text_fragment)


FORMATS = ['htmlexport', 'htmlfilter', 'mdfilter']


def load_formats():
    """Import the formats in FORMATS, which register themselves; their
    modules (for hooks such as get_menus). A format that fails to load
    is left out: MiniWord works without it, unlike without TXL."""
    import importlib
    mods = []
    for name in FORMATS:
        try:
            mods.append(importlib.import_module('miniword.io.' + name))
        except Exception as e:
            print(f"Format error ({name}): {e}")
    return mods


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_00():
    "roundtrip plain text"
    import tempfile, os
    from ..core.document import Document
    from ..textmodel.textmodel import TextModel

    doc = Document()
    doc.textmodel = TextModel("Hello world")

    with tempfile.NamedTemporaryFile(
            suffix='.txt', delete=False, mode='w') as f:
        path = f.name
    try:
        _save_txt(doc, path)
        doc2 = _load_txt(path)
        assert doc2.textmodel.get_text() == "Hello world"
    finally:
        os.unlink(path)


def test_01():
    "find_filter by extension"
    assert find_import_filter("readme.txt") is _load_txt
    assert find_export_filter("out.txt") is _save_txt
    assert find_import_filter("file.xyz") is None


def test_02():
    "wildcard contains Plain Text"
    wc = import_wildcard()
    assert "Plain Text" in wc
    assert "*.txt" in wc


def test_03():
    "open_wildcard includes TXL"
    wc = open_wildcard()
    assert "*.txl" in wc
    assert "Plain Text" in wc


def test_03b():
    "open_wildcard and import_wildcard default to 'All supported files'"
    for wc in (open_wildcard(), import_wildcard()):
        first = wc.split('|')[0]
        assert first.startswith("All supported files")

    # export/saveas are unaffected -- no combined "all supported" entry
    for wc in (export_wildcard(), saveas_wildcard()):
        assert "All supported files" not in wc


def test_04():
    "check_export plain text warns about formatting"
    from ..core.document import Document
    from ..textmodel.textmodel import TextModel
    doc = Document()
    doc.textmodel = TextModel("Hello")
    # plain text with no styling → no warnings
    warns = check_export("out.txt", doc)
    assert warns == []


def test_04b():
    "plain text: a formula as its LaTeX"
    from ..formulas.latex import formula
    from ..textmodel.texeltree import Text, grouped
    texel = grouped([Text('a '), formula('x^{2}'), Text(' b')])
    assert plain_text(texel) == 'a $x^{2}$ b'


def test_05():
    "check_export unknown format returns empty list"
    from ..core.document import Document
    doc = Document()
    warns = check_export("out.xyz", doc)
    assert warns == []


def test_06():
    "Save As: TXL and Markdown first; no extension - the document's format"
    from . import mdfilter  # registers Markdown
    first = saveas_wildcard().split('|')[1]
    assert first == '*.txl;*.md;*.markdown'
    assert saveas_default_ext(0) == 'txl'
    assert saveas_default_ext(0, 'md') == 'md'
    assert saveas_default_ext(0, 'txt') == 'txl'
    assert saveas_default_ext(1, 'md') == 'txl'
