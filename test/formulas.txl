[basestyles]
"body" = {line_spacing=1.15, name="Body", role="body", space_after=6}
"pre" = {block_border_color="#d0d7de", block_color="#F6F8FA", block_margin=6, block_offset=5.669291338582678, font_family="Courier New", font_size=10, hyphenate=False, indent_levels=(5.669291338582678, 34.01574803149606, 62.36220472440945, 90.70866141732283, 119.05511811023622, 147.4015748031496, 175.74803149606296, 204.09448818897636, 232.44094488188975), name="Code", right_indent=5.669291338582678, role="pre"}
"list" = {line_spacing=1.15, name="List", paragraph_type="list", role="list"}
"numbered" = {line_spacing=1.15, name="Numbered", paragraph_type="numbered", role="numbered"}
"quote" = {color="#59636e", line_spacing=1.15, name="Quote", quote_level=1, role="quote", space_after=6}
"rule" = {line_spacing=1.15, name="Horizontal rule", role="rule", space_after=12, space_before=12}
"pageheader" = {color="#606060", font_size=9, name="Page header", role="header"}
"pagefooter" = {color="#606060", font_size=9, name="Page footer", role="footer"}
"h1" = {block_border_color="#d0d7de", block_border_sides="b", block_border_width=0.75, bold, counter="section", fixed_indent=0, font_size=24, hyphenate=False, indent_levels=(0, 0, 0, 0, 0, 0, 0, 0, 0), keep_with_next, list_indent=36.480000000000004, marker_pos=(-36.480000000000004, -36.480000000000004, -36.480000000000004, -36.480000000000004, -36.480000000000004, -36.480000000000004, -36.480000000000004, -36.480000000000004, -36.480000000000004), name="Heading 1", numbering_style=('1', '1', '1', '1', '1', '1', '1', '1', '1'), role="h1", space_after=6, space_before=12}
"h2" = {block_border_color="#d0d7de", block_border_sides="b", block_border_width=0.75, bold, counter="section", fixed_indent=1, font_size=18, hyphenate=False, indent_levels=(0, 0, 0, 0, 0, 0, 0, 0, 0), keep_with_next, list_indent=42.480000000000004, marker_pos=(-42.480000000000004, -42.480000000000004, -42.480000000000004, -42.480000000000004, -42.480000000000004, -42.480000000000004, -42.480000000000004, -42.480000000000004, -42.480000000000004), name="Heading 2", numbering_style=('1.1', '1.1', '1.1', '1.1', '1.1', '1.1', '1.1', '1.1', '1.1'), role="h2", space_after=6, space_before=12}
"h3" = {bold, counter="section", fixed_indent=2, font_size=14, hyphenate=False, indent_levels=(0, 0, 0, 0, 0, 0, 0, 0, 0), keep_with_next, list_indent=44.800000000000004, marker_pos=(-44.800000000000004, -44.800000000000004, -44.800000000000004, -44.800000000000004, -44.800000000000004, -44.800000000000004, -44.800000000000004, -44.800000000000004, -44.800000000000004), name="Heading 3", numbering_style=('1.1.1', '1.1.1', '1.1.1', '1.1.1', '1.1.1', '1.1.1', '1.1.1', '1.1.1', '1.1.1'), role="h3", space_after=6, space_before=12}
"h4" = {bold, counter="section", fixed_indent=3, hyphenate=False, indent_levels=(0, 0, 0, 0, 0, 0, 0, 0, 0), italic, keep_with_next, name="Heading 4", role="h4", space_after=3, space_before=6}
"h5" = {bold, counter="section", fixed_indent=4, font_size=11, hyphenate=False, indent_levels=(0, 0, 0, 0, 0, 0, 0, 0, 0), keep_with_next, name="Heading 5", role="h5", space_after=3, space_before=6}
"h6" = {counter="section", fixed_indent=5, font_size=10, hyphenate=False, indent_levels=(0, 0, 0, 0, 0, 0, 0, 0, 0), italic, keep_with_next, name="Heading 6", role="h6", space_after=3, space_before=6}
"note" = {line_spacing=1.15, name="Note", quote_bar_color="#0969da", quote_level=1, role="note", space_after=6}
"tip" = {line_spacing=1.15, name="Tip", quote_bar_color="#1a7f37", quote_level=1, role="tip", space_after=6}
"important" = {line_spacing=1.15, name="Important", quote_bar_color="#8250df", quote_level=1, role="important", space_after=6}
"warning" = {line_spacing=1.15, name="Warning", quote_bar_color="#9a6700", quote_level=1, role="warning", space_after=6}
"caution" = {line_spacing=1.15, name="Caution", quote_bar_color="#d1242f", quote_level=1, role="caution", space_after=6}

[document]
T('Atoms and spacing')
NL({base="h2"})
T('Bin and rel: ')
C("MathGroup",
  [T('a+b=c')]
)
T(', a minus sign: ')
C("MathGroup",
  [T('-x')]
)
T(', after a relation: ')
C("MathGroup",
  [T('y=-x')]
)
T('.')
NL
T('Sets: ')
C("MathGroup",
  [T('x∈A∪B')]
)
T(', ')
C("MathGroup",
  [T('A⊆B⇒x∉C')]
)
T(', punctuation: ')
C("MathGroup",
  [T('f(x,y)')]
)
T('.')
NL
T('An empty formula (placeholder): ')
C("MathGroup",
  [T('')]
)
T('.')
NL
T('Italic automatic')
NL({base="h2"})
T('Latin letters italic, digits upright: ')
C("MathGroup",
  [T('x1h')]
)
T(', Greek: ')
C("MathGroup",
  [T('αβ+ΓΔ')]
)
T('.')
NL
T('Indices')
NL({base="h2"})
T('Sub and superscript stacked: ')
C("MathGroup",
  [T('x'), C("MathGroup", {pos="sub"},
  [T('i')]
), C("MathGroup", {pos="sup"},
  [T('2')]
)]
)
T(', ')
C("MathGroup",
  [T('e'), C("MathGroup", {pos="sup"},
  [T('-x')]
)]
)
T(', ')
C("MathGroup",
  [T('(a+b)'), C("MathGroup", {pos="sup"},
  [T('2')]
)]
)
T('.')
NL
T('Nested (an index in an index): ')
C("MathGroup",
  [T('x'), C("MathGroup", {pos="sup"},
  [T('a'), C("MathGroup", {pos="sup"},
  [T('b')]
)]
)]
)
T(', ')
C("MathGroup",
  [T('A'), C("MathGroup", {pos="sub"},
  [T('k'), C("MathGroup", {pos="sub"},
  [T('n')]
)]
)]
)
T(', mixed: ')
C("MathGroup",
  [T('x'), C("MathGroup", {pos="sup"},
  [T('a'), C("MathGroup", {pos="sub"},
  [T('b')]
)]
)]
)
T(', two superscripts: ')
C("MathGroup",
  [T('x'), C("MathGroup", {pos="sup"},
  [T('a')]
), C("MathGroup", {pos="sup"},
  [T('b')]
)]
)
T('.')
NL
T('Groups')
NL({base="h2"})
T('One atom each (spaced like a+b=c): ')
C("MathGroup",
  [C("MathGroup",
  [T('a')]
), C("MathGroup",
  [T('+')]
), C("MathGroup",
  [T('b')]
), C("MathGroup",
  [T('=')]
), C("MathGroup",
  [T('c')]
)]
)
T(', a group as a base: ')
C("MathGroup",
  [C("MathGroup",
  [T('a+b')]
), C("MathGroup", {pos="sup"},
  [T('2')]
)]
)
T(', a group in a group: ')
C("MathGroup",
  [C("MathGroup",
  [T('x+'), C("MathGroup",
  [T('y')]
)]
), T('+z')]
)
T('.')
NL
T('Kind: name and text')
NL({base="h2"})
T('Names: ')
C("MathGroup",
  [C("MathGroup", {kind="name"},
  [T('sin')]
), C("MathGroup", {pos="sup"},
  [T('2')]
), T('x+'), C("MathGroup", {kind="name"},
  [T('cos')]
), C("MathGroup", {pos="sup"},
  [T('2')]
), T('x=1')]
)
T(', ')
C("MathGroup",
  [C("MathGroup", {kind="name"},
  [T('lim')]
), C("MathGroup", {pos="sub"},
  [T('n')]
), T('a'), C("MathGroup", {pos="sub"},
  [T('n')]
), T('=0')]
)
T(', unknown name: ')
C("MathGroup",
  [C("MathGroup", {kind="name"},
  [T('foo')]
), T('(x)')]
)
T('.')
NL
T('Text: ')
C("MathGroup",
  [T('x>0'), C("MathGroup", {kind="text"},
  [T(' for all ')]
), T('x')]
)
T('.')
NL
T('Variants')
NL({base="h2"})
T('Bold, double-struck: ')
C("MathGroup",
  [C("MathGroup", {variant="bold"},
  [T('v')]
), T('∈'), C("MathGroup", {variant="double-struck"},
  [T('R')]
)]
)
T(', fraktur: ')
C("MathGroup",
  [C("MathGroup", {variant="fraktur"},
  [T('g')]
)]
)
T(', script: ')
C("MathGroup",
  [C("MathGroup", {variant="script"},
  [T('L')]
)]
)
T(', sans-serif: ')
C("MathGroup",
  [C("MathGroup", {variant="sans-serif"},
  [T('x')]
)]
)
T(', monospace: ')
C("MathGroup",
  [C("MathGroup", {variant="monospace"},
  [T('x')]
)]
)
T(', bold italic: ')
C("MathGroup",
  [C("MathGroup", {variant="bold-italic"},
  [T('x')]
)]
)
T(', upright d: ')
C("MathGroup",
  [C("MathGroup", {variant="normal"},
  [T('d')]
), T('x')]
)
T('.')
NL
T('Large operators')
NL({base="h2"})
T('Integral: ')
C("MathGroup",
  [T('∫'), C("MathGroup", {pos="sub"},
  [T('0')]
), C("MathGroup", {pos="sup"},
  [T('1')]
), T('f(x)'), C("MathGroup", {variant="normal"},
  [T('d')]
), T('x')]
)
T(', contour: ')
C("MathGroup",
  [T('∮'), C("MathGroup", {pos="sub"},
  [T('C')]
), T('f')]
)
T(', sum beside: ')
C("MathGroup",
  [T('∑'), C("MathGroup", {pos="sub"},
  [T('k=1')]
), C("MathGroup", {pos="sup"},
  [T('n')]
), T('k')]
)
T('.')
NL
T('Limits over/under: ')
C("MathGroup",
  [T('∑'), C("MathGroup", {pos="under"},
  [T('k=1')]
), C("MathGroup", {pos="over"},
  [T('n')]
), T('k')]
)
T(', ')
C("MathGroup",
  [T('∏'), C("MathGroup", {pos="under"},
  [T('i')]
), T('x'), C("MathGroup", {pos="sub"},
  [T('i')]
)]
)
T('.')
NL
T('Prescripts: ')
C("MathGroup",
  [T('C'), C("MathGroup", {pos="presub"},
  [T('6')]
), C("MathGroup", {pos="presup"},
  [T('14')]
)]
)
T('.')
NL
T('Displayed:')
C("DisplayFormula", {number=""},
  [T('∫'), C("MathGroup", {pos="sub"},
  [T('a')]
), C("MathGroup", {pos="sup"},
  [T('b')]
), T('g(t)'), C("MathGroup", {variant="normal"},
  [T('d')]
), T('t=∑'), C("MathGroup", {pos="sub"},
  [T('k=1')]
), C("MathGroup", {pos="sup"},
  [T('n')]
), C("Frac",
  [T('1')],
  [T('k')]
)]
)
T('and so on.')
NL
T('Fractions')
NL({base="h2"})
T('Simple: ')
C("MathGroup",
  [T('x='), C("Frac",
  [T('a+b')],
  [T('2c')]
)]
)
T(', empty: ')
C("MathGroup",
  [C("Frac",
  [T('')],
  [T('')]
)]
)
T('.')
NL
T('In an index: ')
C("MathGroup",
  [T('e'), C("MathGroup", {pos="sup"},
  [C("Frac",
  [T('1')],
  [T('2')]
)]
)]
)
T(', nested: ')
C("MathGroup",
  [C("Frac",
  [T('1')],
  [T('1+'), C("Frac",
  [T('1')],
  [T('x')]
)]
)]
)
T(', with indices: ')
C("MathGroup",
  [C("Frac",
  [T('x'), C("MathGroup", {pos="sup"},
  [T('2')]
)],
  [T('y'), C("MathGroup", {pos="sub"},
  [T('i')]
)]
)]
)
T('.')
NL
T('Roots')
NL({base="h2"})
T('Square root: ')
C("MathGroup",
  [C("Root",
  [T('x')]
)]
)
T(', with a degree: ')
C("MathGroup",
  [C("Root",
  [T('3')],
  [T('x')]
)]
)
T(', empty: ')
C("MathGroup",
  [C("Root",
  [T('')]
)]
)
T('.')
NL
T('Taller radicands: ')
C("MathGroup",
  [C("Root",
  [C("Frac",
  [T('1')],
  [T('2')]
)]
)]
)
T(', ')
C("MathGroup",
  [C("Root",
  [T('x'), C("MathGroup", {pos="sup"},
  [T('2')]
), T('+y'), C("MathGroup", {pos="sup"},
  [T('2')]
)]
)]
)
T(', nested: ')
C("MathGroup",
  [C("Root",
  [T('n')],
  [T('1+'), C("Root",
  [T('x')]
)]
)]
)
T('.')
NL
T('Nested deeper: ')
C("MathGroup",
  [C("Root",
  [T('1+'), C("Root",
  [T('1+'), C("Root",
  [T('1+'), C("Root",
  [T('x')]
)]
)]
)]
)]
)
T(', with a fraction: ')
C("MathGroup",
  [C("Root",
  [T('x+'), C("Frac",
  [T('1')],
  [C("Root",
  [T('1+'), C("Root",
  [T('y')]
)]
)]
)]
)]
)
T(', with degrees: ')
C("MathGroup",
  [C("Root",
  [T('n')],
  [T('a+'), C("Root",
  [T('3')],
  [T('b')]
)]
)]
)
T('.')
NL
T('Very tall (assembled from parts): ')
C("MathGroup",
  [C("Root",
  [C("Frac",
  [C("Frac",
  [C("Frac",
  [C("Frac",
  [T('x')],
  [T('y')]
)],
  [T('y')]
)],
  [T('y')]
)],
  [T('y')]
)]
)]
)
T('.')
NL
T('Brackets')
NL({base="h2"})
T('Growing with the content: ')
C("MathGroup",
  [T('f'), C("Fence",
  [T('x')]
)]
)
T(', ')
C("MathGroup",
  [C("Fence", {left="[", right="]"},
  [C("Frac",
  [T('1')],
  [T('x+1')]
)]
), T('+'), C("Fence", {left="{", right="}"},
  [C("Frac",
  [C("Frac",
  [T('1')],
  [T('2')]
)],
  [T('3')]
)]
)]
)
T(', ')
C("MathGroup",
  [C("Fence", {left="⟨", right="⟩"},
  [T('a,b')]
)]
)
T(', ')
C("MathGroup",
  [C("Fence", {left="|", right="|"},
  [C("Frac",
  [T('x')],
  [T('y')]
)]
)]
)
T('.')
NL
T('Fixed heights: ')
C("MathGroup",
  [C("Fence", {size="normal"},
  [T('x')]
), C("Fence", {size="big"},
  [T('x')]
), C("Fence", {size="Big"},
  [T('x')]
), C("Fence", {size="bigg"},
  [T('x')]
), C("Fence", {size="Bigg"},
  [T('x')]
)]
)
T(', an interval: ')
C("MathGroup",
  [C("Fence", {left="["},
  [T('0,1')]
)]
)
T(', one side only: ')
C("MathGroup",
  [C("Fence", {left="", right="|"},
  [C("Frac",
  [T('a')],
  [T('b')]
)]
), C("MathGroup", {pos="sub"},
  [T('x=0')]
)]
)
T('.')
NL
T('Alone in the text: ')
C("Fence",
  [T('x+y')]
)
T(', nested: ')
C("MathGroup",
  [C("Fence",
  [T('a+'), C("Fence", {left="[", right="]"},
  [C("Frac",
  [T('b')],
  [T('c')]
)]
)]
)]
)
T('.')
NL
ENDMARK
