# MiniWord

**Between word processor and Markdown.**

A small desktop word processor with page layout and a readable plain text file format. Opens and saves Markdown, extensible in Python.

**[⬇ Download for Windows, macOS and Linux](https://github.com/chrisecker/miniword/releases)**

<!-- hero.png is exported from docs/readme/hero.svg (Inkscape); the other
     pictures are made by docs/readme/make_screenshots.py -->
![MiniWord editing a page with a photo, footnote and table; the inspector shows the local formatting of the selected words](https://raw.githubusercontent.com/chrisecker/miniword/main/docs/readme/hero.png)

## Features

- **Page layout:** headers and footers, footnotes, tables, images, hyphenation.
- **Readable file format:** plain text, so documents work with git and diff.
- **Markdown:** opens and saves Markdown files.
- **Formulas:** most of the LaTeX math that KaTeX supports, also in Markdown files.
- **PDF export:** with selectable text and embedded fonts.
- **Desktop application:** runs locally, no account needed.
- **Plugins:** written in Python, for menu commands and import, export and paste filters.

## Formulas

Formulas are edited on the page: fractions, roots, matrices and other elements come from the Math panel, or a formula is typed as LaTeX (Ctrl+L). MiniWord sets most of the LaTeX math that KaTeX supports. Commands it doesn't know stay in the formula as LaTeX and are saved unchanged.

![A page with inline and displayed formulas; the Math panel shows the elements to insert and the options of the selected fraction](https://raw.githubusercontent.com/chrisecker/miniword/main/docs/readme/formulas.png)

## Markdown

MiniWord opens Markdown files and saves them as Markdown: headings, lists, links, tables, quotes, footnotes and formulas. File → Show Markdown shows the Markdown of the open document.

![A Markdown file as a page in MiniWord, next to it the same document as Markdown](https://raw.githubusercontent.com/chrisecker/miniword/main/docs/readme/markdown.png)

## Tables

Borders, header rows, cell backgrounds and vertical alignment are set in the Table panel. Tables can break across pages.

![A page with a table; the Table panel shows the borders and cell options](https://raw.githubusercontent.com/chrisecker/miniword/main/docs/readme/tables.png)

## Readable file format

MiniWord's own format `.txl` is plain text, each piece of text and each paragraph end on a line of its own, so documents can be compared with `diff` and kept in git:

```
T('Date:', {bold})
T(' 3 March · ')
T('Present:', {bold})
T(' Anna, Ben, Chris')
NL({base="body"})
T('Decisions')
NL({base="h2"})
```

## Status

MiniWord is young but already usable. Please keep backups of important documents. Found a bug or missing something? [Open an issue](https://github.com/chrisecker/miniword/issues).

## Install

Download the installer for Windows (`.exe`), macOS (`.dmg`) or Linux (`.deb`, `.rpm`) from the [Releases page](https://github.com/chrisecker/miniword/releases). On Linux, MiniWord can also be installed with pip. Details and other systems: see [INSTALL.md](https://github.com/chrisecker/miniword/blob/main/INSTALL.md).

## Documentation

- [Command line](https://github.com/chrisecker/miniword/blob/main/docs/commandline.md): convert documents without a window, e.g. `miniword report.md -o report.pdf`
- [Plugins](https://github.com/chrisecker/miniword/blob/main/docs/plugins.md): install Python plugins, with examples
- [File format](https://github.com/chrisecker/miniword/blob/main/docs/txl_format.md): the `.txl` format
- [Hacking](https://github.com/chrisecker/miniword/blob/main/docs/hacking.md): run the tests and demos

## License

This project is licensed under the GNU Lesser General Public License v3.0 or later - see LICENSE (LGPL) and COPYING (GPL, which the LGPL builds on) for details. Contact me if you need something else.

The bundled hyphenation patterns (`miniword/hyphenation/patterns/`) come from the hyph-utf8 package and have their own permissive licences - see `miniword/hyphenation/patterns/LICENSES.md`.

The bundled math font STIX Two Math (`miniword/fonts/`) is licensed under the SIL Open Font License 1.1 - see `miniword/fonts/OFL.txt`.
