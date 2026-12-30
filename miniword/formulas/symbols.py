"""
The commands Tab completes and Shift-Tab replaces in math
(develnotes/math_group_concept.md): LaTeX names of characters; names of
functions (latex.NAMES, set with the kind name); \\frac and \\sqrt
(commands.STRUCTURES).
"""

from .chars import OPS

# characters the export writes as commands (as OPS): dots, spaces,
# LaTeX's special characters
CHAR_TEX = {'\u2026': 'ldots', '\u22ef': 'cdots', '\u22ee': 'vdots',
            '\u22f1': 'ddots', '\u2009': ',', '\u205f': ':', '\u2004': ';',
            '\u2003': 'quad', '\u2003\u2003': 'qquad', '\u2005': ' ',
            '\\': 'backslash', **{char: char for char in '{}%#&$_'}}

GREEK = {
    'alpha': 'α', 'beta': 'β', 'gamma': 'γ',
    'delta': 'δ', 'epsilon': 'ϵ', 'varepsilon': 'ε',
    'zeta': 'ζ', 'eta': 'η', 'theta': 'θ',
    'vartheta': 'ϑ', 'iota': 'ι', 'kappa': 'κ',
    'lambda': 'λ', 'mu': 'μ', 'nu': 'ν', 'xi': 'ξ',
    'pi': 'π', 'varpi': 'ϖ', 'rho': 'ρ',
    'varrho': 'ϱ', 'sigma': 'σ', 'varsigma': 'ς',
    'tau': 'τ', 'upsilon': 'υ', 'phi': 'ϕ',
    'varphi': 'φ', 'chi': 'χ', 'psi': 'ψ',
    'omega': 'ω',
    'Gamma': 'Γ', 'Delta': 'Δ', 'Theta': 'Θ',
    'Lambda': 'Λ', 'Xi': 'Ξ', 'Pi': 'Π',
    'Sigma': 'Σ', 'Upsilon': 'Υ', 'Phi': 'Φ',
    'Psi': 'Ψ', 'Omega': 'Ω'}

RELATIONS = {
    'leq': '≤', 'geq': '≥', 'neq': '≠',
    'approx': '≈', 'equiv': '≡', 'sim': '∼',
    'simeq': '≃', 'cong': '≅', 'propto': '∝',
    'll': '≪', 'gg': '≫', 'in': '∈', 'notin': '∉',
    'ni': '∋', 'subset': '⊂', 'supset': '⊃',
    'subseteq': '⊆', 'supseteq': '⊇', 'perp': '⊥',
    'parallel': '∥', 'mid': '∣', 'le': '≤', 'ge': '≥', 'ne': '≠'}

ARROWS = {
    'to': '→', 'rightarrow': '→', 'leftarrow': '←',
    'leftrightarrow': '↔', 'Rightarrow': '⇒',
    'Leftarrow': '⇐', 'Leftrightarrow': '⇔',
    'mapsto': '↦', 'implies': '⟹', 'iff': '⟺', 'gets': '←',
    'uparrow': '↑', 'downarrow': '↓', 'updownarrow': '↕',
    'Uparrow': '⇑', 'Downarrow': '⇓', 'Updownarrow': '⇕'}

BINARY = {
    'pm': '±', 'mp': '∓', 'times': '×', 'cdot': '⋅',
    'div': '÷', 'circ': '∘', 'cup': '∪', 'cap': '∩',
    'setminus': '∖', 'wedge': '∧', 'vee': '∨',
    'oplus': '⊕', 'otimes': '⊗', 'land': '∧', 'lor': '∨', 'bullet': '∙'}

OTHERS = {
    'infty': '∞', 'partial': '∂', 'nabla': '∇',
    'forall': '∀', 'exists': '∃', 'neg': '¬',
    'emptyset': '∅', 'hbar': 'ℏ', 'ell': 'ℓ', 'prime': '′',
    'angle': '∠', 'lnot': '¬', 'varnothing': '∅'}

# brackets (after \left, \bigl ... any symbol is one)
DELIMITER_SYMBOLS = {
    'vert': '|', 'Vert': '‖', 'lgroup': '⟮', 'rgroup': '⟯',
    # (in LaTeX opening and closing, here the plain bar: \lvert x\rvert
    # as |x|)
    'lvert': '|', 'rvert': '|', 'lVert': '‖', 'rVert': '‖',
    'lmoustache': '⎰', 'rmoustache': '⎱', 'arrowvert': '⏐',
    'Arrowvert': '‖', 'bracevert': '⎪'}

# dots, spaces, special characters (CHAR_TEX), \dots and the
# spaces' names
DOTS_SPACES = dict({name: chars for chars, name in CHAR_TEX.items()},
                   dots='…', thinspace='\u2009', medspace='\u205f',
                   thickspace='\u2004')

# name: character(s)
SYMBOLS = dict(GREEK, **RELATIONS, **ARROWS, **BINARY, **OTHERS,
               **DELIMITER_SYMBOLS,
               **DOTS_SPACES, **{name: char for char, name in OPS.items()})
