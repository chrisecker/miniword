"""
The characters of formulas: the math font (metrics and glyphs come from
HarfBuzz only), lengths, large operators, spaces and arrows, the classes
of atoms and the space between them (TeX), letter styles.
"""

import re
import unicodedata
import uharfbuzz as hb
from ..core.respath import package_dir

C = hb.OTMathConstant
FONT_PATH = package_dir() / 'fonts' / 'STIXTwoMath-Regular.otf'
_font = None


def math_font():
    """The math font (HarfBuzz; its units: upem)."""
    global _font
    if _font is None:
        _font = hb.Font(hb.Face(hb.Blob.from_file_path(str(FONT_PATH))))
    return _font


def const(name, size):
    """A MATH constant of the font at size."""
    font = math_font()
    return font.get_math_constant(getattr(C, name)) * size / font.face.upem


# LaTeX's units in points (the font size's unit: 1/72 inch, LaTeX's bp)
UNITS = {'pt': 72 / 72.27, 'bp': 1, 'mm': 72 / 25.4, 'cm': 72 / 2.54,
         'in': 72}
EMS = {'em': 1, 'mu': 1 / 18}  # (relative to the size)


def points(length, size):
    """A LaTeX length ("0.5em", "-2pt") at size in points, None: no
    length."""
    found = re.fullmatch(r'\s*([-+]?(?:\d+\.?\d*|\.\d+))\s*([a-z]{2})\s*',
                         length or '')
    if found is None:
        return None
    number, unit = float(found.group(1)), found.group(2)
    if unit == 'ex':  # (the font's x-height)
        font = math_font()
        return number * font.get_metric_position(hb.OTMetricsTag.X_HEIGHT) \
            * size / font.face.upem
    if unit in EMS:
        return number * EMS[unit] * size
    if unit in UNITS:
        return number * UNITS[unit]
    return None


# large operators: their LaTeX commands
OPS = {'\u222b': 'int', '\u222c': 'iint', '\u222d': 'iiint',
       '\u222e': 'oint', '\u2211': 'sum', '\u220f': 'prod',
       '\u2210': 'coprod', '\u22c3': 'bigcup', '\u22c2': 'bigcap',
       '\u22c1': 'bigvee', '\u22c0': 'bigwedge', '\u2a01': 'bigoplus',
       '\u2a02': 'bigotimes'}
INTEGRALS = set('\u222b\u222c\u222d\u222e')  # (their indices beside)


# spaces: their width in em (TeX: \, 3mu, \: 4mu, \; 5mu, \quad 1em);
# no atoms: the space between their neighbours stays
SPACES = {'\u2009': 3 / 18, '\u205f': 4 / 18, '\u2004': 5 / 18,
          '\u2005': 6 / 18, '\u2003': 1}  # (\u2005: '\ ', a word space)
# arrows stretched under and over their labels: LaTeX's \xrightarrow ...
XARROWS = {'\u2192': 'xrightarrow', '\u2190': 'xleftarrow',
           '\u2194': 'xleftrightarrow', '\u21d2': 'xRightarrow',
           '\u21d0': 'xLeftarrow', '\u21d4': 'xLeftrightarrow',
           '\u21a6': 'xmapsto', '\u21aa': 'xhookrightarrow',
           '\u21a9': 'xhookleftarrow', '\u21c0': 'xrightharpoonup',
           '\u21bd': 'xleftharpoondown'}


# Atom classes (TeX); a character not listed is an ord
BIN = set('+-\u2212\u00d7\u00b7\u00b1\u2213\u00f7\u2218\u222a\u2229'
          '\u22c5\u2216\u2227\u2228\u2295\u2297')
REL = set('=<>\u2264\u2265\u2260\u2248\u2261\u2192\u2190\u2208\u2209'
          '\u220b\u2282\u2283\u2286\u2287\u221d\u223c\u2245\u21d2'
          '\u21d4\u2194\u226a\u226b\u2243\u22a5\u2225\u2223\u21d0'
          '\u21a6\u27f9\u27fa')
OPEN, CLOSE, PUNCT = set('([{'), set(')]}'), set(',;')


def char_class(char):
    if char in OPS:
        return 'op'
    for name, chars in (('bin', BIN), ('rel', REL), ('open', OPEN),
                        ('close', CLOSE), ('punct', PUNCT)):
        if char in chars:
            return name
    parts = unicodedata.normalize('NFD', char)
    if len(parts) == 2 and parts[1] == '\u0338':  # (struck through: ≢)
        return char_class(parts[0])
    return 'ord'


def classes(text):
    """The atom classes of text's characters."""
    return fixed([char_class(char) for char in text])


def fixed(result):
    """The atom classes result, a bin at the start or the end, or after
    a bin, mod, op, rel, open, middle or punct, or before a rel, close,
    middle or punct an ord (TeX: -x, =-x)."""
    for k, cls in enumerate(result):
        before = result[k - 1] if k else None
        after = result[k + 1] if k + 1 < len(result) else None
        if cls == 'bin' and (before in (None, 'bin', 'mod', 'op', 'rel',
                                        'open', 'middle', 'punct')
                             or after in (None, 'rel', 'close', 'middle',
                                          'punct')):
            result[k] = 'ord'
    return result


def gap(left, right):
    """The space between atoms of the classes left and right, in mu
    (TeX: thin 3, med 4, thick 5; LaTeX: 5 around \\bmod). Brackets
    (fence) to the left like an opening one, to the right like a closing
    one (as Word, MathML; TeX: inner); \\middle| the other way round."""
    if 'mod' in (left, right):
        return 5
    if left == 'fence':
        left = 'close'
    if right == 'fence':
        right = 'open'
    if left == 'middle':
        left = 'open'
    if right == 'middle':
        right = 'close'
    if 'bin' in (left, right):
        return 4
    if 'rel' in (left, right):
        return 0 if left == right else 5
    if left == 'punct':
        return 3
    if 'inner' in (left, right) and left != 'open' and right != 'close':
        return 3
    if left == 'op' and right in ('ord', 'op'):
        return 3
    if right == 'op' and left in ('ord', 'close'):
        return 3
    return 0


# Unicode math alphanumerics: the variant's A, a, 0 (None: none) ...
LATIN = {'bold': (0x1D400, 0x1D41A, 0x1D7CE),
         'italic': (0x1D434, 0x1D44E, None),
         'bold-italic': (0x1D468, 0x1D482, None),
         'script': (0x1D49C, 0x1D4B6, None),
         'bold-script': (0x1D4D0, 0x1D4EA, None),
         'fraktur': (0x1D504, 0x1D51E, None),
         'double-struck': (0x1D538, 0x1D552, 0x1D7D8),
         'bold-fraktur': (0x1D56C, 0x1D586, None),
         'sans-serif': (0x1D5A0, 0x1D5BA, 0x1D7E2),
         'bold-sans-serif': (0x1D5D4, 0x1D5EE, 0x1D7EC),
         'sans-serif-italic': (0x1D608, 0x1D622, None),
         'sans-serif-bold-italic': (0x1D63C, 0x1D656, None),
         'monospace': (0x1D670, 0x1D68A, 0x1D7F6)}
# ... Greek: Α, α ...
GREEK = {'bold': (0x1D6A8, 0x1D6C2), 'italic': (0x1D6E2, 0x1D6FC),
         'bold-italic': (0x1D71C, 0x1D736),
         'bold-sans-serif': (0x1D756, 0x1D770),
         'sans-serif-bold-italic': (0x1D790, 0x1D7AA)}
# no characters of their own: script's in the math font's stylistic set 1
# (STIX Two Math: its script is chancery, \mathcal; ss01 roundhand, \mathscr)
ROUNDHAND = {'roundhand': 'script', 'bold-roundhand': 'bold-script'}
# ... and the holes, in Letterlike Symbols
HOLES = {('italic', 'h'): 0x210E}
for variant, chars, codes in (
        ('script', 'BEFHILMRego', (0x212C, 0x2130, 0x2131, 0x210B, 0x2110,
                                   0x2112, 0x2133, 0x211B, 0x212F, 0x210A,
                                   0x2134)),
        ('fraktur', 'CHIRZ', (0x212D, 0x210C, 0x2111, 0x211C, 0x2128)),
        ('double-struck', 'CHNPQRZ', (0x2102, 0x210D, 0x2115, 0x2119,
                                      0x211A, 0x211D, 0x2124))):
    HOLES.update(((variant, char), code) for char, code in zip(chars, codes))
# epsilon, theta, kappa, phi, rho, pi as symbols (their order in the
# math alphanumerics)
GREEK_SYMBOLS = '\u03f5\u03d1\u03f0\u03d5\u03f1\u03d6'


def math_char(char, variant='auto'):
    """The character as set in variant; auto: Latin
    letters and small Greek ones italic, others upright (TeX). A hyphen
    is the minus sign."""
    c = ord(char)
    variant = ROUNDHAND.get(variant, variant)
    if char == '-':
        return 0x2212
    small_greek = 0x3B1 <= c <= 0x3C9 or char in GREEK_SYMBOLS
    if variant == 'auto' and (char.isascii() and char.isalpha()
                              or small_greek):
        variant = 'italic'
    if (variant, char) in HOLES:
        return HOLES[variant, char]
    capital, small, digit = LATIN.get(variant, (None, None, None))
    if capital and 'A' <= char <= 'Z':
        return capital + c - ord('A')
    if small and 'a' <= char <= 'z':
        return small + c - ord('a')
    if digit and '0' <= char <= '9':
        return digit + c - ord('0')
    capital, small = GREEK.get(variant, (None, None))
    if capital and 0x391 <= c <= 0x3A9:
        return capital + c - 0x391
    if small and char in GREEK_SYMBOLS:  # (after omega and partial)
        return small + 26 + GREEK_SYMBOLS.index(char)
    if small and small_greek:
        return small + c - 0x3B1
    return c


def stylistic_glyph(code):
    """The glyph of a character in the math font's stylistic set 1."""
    buffer = hb.Buffer()
    buffer.add_codepoints([code])
    buffer.guess_segment_properties()
    hb.shape(math_font(), buffer, {'ss01': True})
    return buffer.glyph_infos[0].codepoint
