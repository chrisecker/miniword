# Formulas

Formulas come back as the export writes them; LaTeX the import doesn't know (here a commutative diagram, `CD`) is kept as its source. Dots and spaces (`\ldots`, `\,`, `\quad` ...) are characters (…, thin space, em space ...); the export writes them as commands.

Inline: $E=mc^{2}$, $a^{2}+b^{2}=c^{2}$, $x_{1},\ldots,x_{n}$ and $α[x]*β$.

Accents: $\hat{x}$, $\vec{v}$, $\widehat{xyz}$, $\overline{a+b}$ and $\underbrace{x+y}_{n}$.

Arrows over and under their labels: $A\xrightarrow{f}B$ and $\xleftarrow[n→∞]{g}$.

Colour: $a+\textcolor{red}{b}=c$. Framed and struck through: $\boxed{E=mc^{2}}$ and $\cancel{x}$.

Fractions: $\frac{a}{b}$, ${a\atop b}$, $\binom{n}{k}$, $\dfrac{a}{b}$ and $\tbinom{n}{k}$.

Brackets of a fixed size, also alone: $\Bigl\{x\Bigm|x>0\Bigr\}$ and $\frac{a}{b}\bigg/c$.

Display math inside a paragraph: $$\sum_{i=1}^{n}i=\frac{n(n+1)}{2}$$ and on.

Prices are no formulas: it costs $5 and $6.

Numbered: counted, then a label:

$$x=1\tag{1}$$

$$y=2\tag{A}$$

A block on one line:

$$\int_{0}^{1}x^{2}\,dx=\frac{1}{3}$$

A matrix and aligned equations: $$\begin{pmatrix}1 & 0 \\ 0 & 1\end{pmatrix}$$ and $$\begin{aligned}a & =b+c \\ d & =e_{1}^{2}\end{aligned}$$

A block on several lines:

$$\begin{CD}
A @>f>> B \\
@VgVV @VVhV \\
C @>>k> D
\end{CD}$$

A matrix with lines: $$\begin{array}{|c:c|}\hline a & b \\ c & d \\ \hline\end{array}$$

Limits beside and under, a phantom: $$\sum\nolimits_{k}a_{k}=\operatorname*{argmax}_{x}f\phantom{x}$$

Smashed and overlapping: $\sqrt{\smash[b]{y}}+\mathrlap{\,/}{=}\;\mathclap{\sum_{i}}$

Raised text: $x\raisebox{0.5ex}{up}y\raisebox{-2pt}{down}$

Roots of one height: $\sqrt{\mathstrut a}+\sqrt{\mathstrut b}$

Spaces: $\int\!\!\int f\,dx\,dy\quad a\kern2pt b\hspace{1em}c\mkern-4mu d$

Letter styles: $\mathcal{L}≠\mathscr{L},\ \boldsymbol{\mathfrak{g}},\ \boldsymbol{\mathscr{H}},\ \mathsfit{v}+\boldsymbol{\mathsf{v}}$

Modulo: $a\bmod n=b,\ x^{a\bmod b}$ and $$a≡b\pmod{n}$$

A bar in brackets: $$\left\{\frac{a}{b}\,\middle|\,b≠0\right\}$$ and a small matrix: $\left(\begin{smallmatrix}a & b \\ c & d\end{smallmatrix}\right)$

Cases in display style: $$f=\begin{dcases}\frac{1}{x} & x≠0 \\ \sum_{k}a_{k} & x=0\end{dcases}$$

- In a list: $\sqrt{2}$
- And $a_{i}^{2}$

> In a quote: $\lim_{x→0}\frac{\sin x}{x}=1$

A footnote with a formula.[^1]

[^1]: It is $e^{iπ}+1=0$.
