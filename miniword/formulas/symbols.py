"""
The commands Tab completes and Shift-Tab replaces in math
(develnotes/math_group_concept.md): LaTeX names of characters; names of
functions (formula.NAMES, set with the kind name); \\frac and \\sqrt
(commands.STRUCTURES).
"""

from .formula import OPS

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
    'mapsto': '↦', 'implies': '⟹', 'iff': '⟺', 'gets': '←'}

BINARY = {
    'pm': '±', 'mp': '∓', 'times': '×', 'cdot': '⋅',
    'div': '÷', 'circ': '∘', 'cup': '∪', 'cap': '∩',
    'setminus': '∖', 'wedge': '∧', 'vee': '∨',
    'oplus': '⊕', 'otimes': '⊗', 'land': '∧', 'lor': '∨'}

OTHERS = {
    'infty': '∞', 'partial': '∂', 'nabla': '∇',
    'forall': '∀', 'exists': '∃', 'neg': '¬',
    'emptyset': '∅', 'hbar': 'ℏ', 'ell': 'ℓ',
    'ldots': '…', 'cdots': '⋯', 'prime': '′',
    'angle': '∠', 'lnot': '¬', 'varnothing': '∅'}

# name: character
SYMBOLS = dict(GREEK, **RELATIONS, **ARROWS, **BINARY, **OTHERS,
               **{name: char for char, name in OPS.items()})
