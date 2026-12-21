# sphinx-reference-previews

Hover previews for the links in a [Sphinx](https://www.sphinx-doc.org/) site. Point at a
link, and a popup shows what it points to: the section, the glossary term, the API entry,
the lines of code, or a saved copy of a page on another site.

- Works with any HTML theme. The tests run in Alabaster, Furo, the Read the Docs theme,
  the PyData theme and the Sphinx Book Theme.
- One extension name in `conf.py`. Tippy.js and Popper, which draw the popups, come with the
  package, so the build downloads nothing and no CDN is needed.
- A popup never runs the scripts of what it shows: scripts, frames, form controls and event
  handlers are taken out first.
- Two optional commands write previews for links to other sites: `save` keeps trimmed copies
  of the pages you choose, and `dotnet` makes previews of links to the .NET API reference
  from documentation XML.

Needs Python 3.9 or later and Sphinx 6 or later.

## Install

```console
pip install sphinx-reference-previews
```

```python
# conf.py
extensions = ["sphinx_reference_previews"]
```

Build as usual: the links in each page's text now have previews. They appear when the site
is served, by any web server or, on your own computer, by
`python -m http.server -d _build/html`. A page opened from a file has none: browsers keep
it from reading the site's other pages.

## What a preview shows

| A link to | shows |
| --- | --- |
| a section (`:ref:`) | that section |
| a glossary term (`:term:`) | the term and its definition |
| an API entry (`:py:func:`, `:py:class:` and the like) | the whole entry: its signature and description |
| a page (`:doc:`) | the page |
| lines of code (`page.html#L8-L11`) | just those lines: see [Links to lines of code](#links-to-lines-of-code) |
| a page on another site | a saved copy, if one was saved: see [Saved pages from other sites](#saved-pages-from-other-sites) |
| the .NET API reference on Microsoft Learn | a summary from documentation XML: see [.NET API previews](#net-api-previews) |

A popup opens when the pointer rests on a link, or when the link gets the keyboard focus.
When the pointer opened it, the ring in its title bar fills; when the ring is full, after a
second, the popup is pinned and stays open. A popup that the keyboard focus opened closes
when the focus moves on, so tabbing through a page leaves no popups behind. Click the ring
to pin or unpin a popup at once, or drag the title bar to move it, which pins it too. The
links inside a popup open popups of their own, up to three in a chain.

<kbd>Esc</kbd> closes the newest popup, a click outside the popups closes them all, and the
× button closes one. <kbd>↓</kbd> on a link moves the keyboard focus into its popup. Touch
screens get no popups: a tap follows the link.

### Links that get no preview

- Links outside the page's main text, such as the navigation and the sidebars, unless
  `reference_preview_parent_selector` includes them.
- Links to files that are not pages, such as PDF files, pictures and downloads, and
  `mailto:` links.
- Links to other sites, unless a copy of the page was saved, or a later step wrote a preview
  for it.
- Links with a class in `reference_preview_skip_classes`, and links inside an element with
  the `no-preview` class or the `data-no-preview` attribute. In reStructuredText, put
  `.. rst-class:: no-preview` before a paragraph to give its links no preview.

## Settings

Set these in `conf.py`. None of them is needed: the defaults suit most sites.

| Setting | Default | What it does |
| --- | --- | --- |
| `reference_previews_enabled` | `True` | `False` builds the site without previews. |
| `reference_preview_parent_selector` | `""` | A CSS selector for the parts of a page whose links get previews. Empty means the page's main text, which is found the same way in every theme. |
| `reference_preview_skip_classes` | `("headerlink", "no-preview")` | Links with any of these classes get no preview. |
| `reference_preview_max_width` | `550` | The widest a popup gets, in pixels. |
| `reference_preview_max_height` | `450` | The tallest a popup gets, in pixels. Longer content scrolls. |
| `reference_preview_delay` | `200` | How long the pointer rests on a link before its popup opens, in milliseconds. |
| `reference_preview_pin_delay` | `1000` | How long a popup that the pointer opened stays open before it is pinned, in milliseconds. |
| `reference_preview_max_depth` | `3` | How many popups can be open in a chain, each opened from a link in the one before. |
| `reference_preview_external_manifest` | `""` | The list of saved pages from other sites, which the `save` command writes: a path from the folder of `conf.py`, inside a folder of `html_static_path`. |
| `reference_preview_runtime_manifest` | `""` | A list of previews that a later step writes into the built site: a path inside `_static`, such as `dotnet-previews/manifest.json`. |
| `reference_preview_js` | the copies of Popper and Tippy.js in the package | The scripts the popups need, in the order they load: paths inside `_static`, or addresses. |

The HTML builders, such as `html` and `dirhtml`, add previews, also in parallel builds
(`-j`). The builders that make e-books or HTML Help files add none.

### Colours and fonts

The popups take their colours and font from the theme when it is PyData, Sphinx Book or
Furo, and use plain defaults with other themes. To choose your own, set any of these CSS
variables in a style sheet of your site, added with `html_css_files`:

```css
:root {
  --reference-preview-background: #fffdf7;
  --reference-preview-text: #1d1d1f;
  --reference-preview-border: #d8d2c4;  /* borders, and the empty part of the ring */
  --reference-preview-link: #0b5cad;
  --reference-preview-accent: #0b5cad;  /* the ring, a pinned popup's border, keyboard focus */
  --reference-preview-muted: #6b6b6b;   /* the date and credit of a saved page */
  --reference-preview-font: system-ui, sans-serif;
}
```

### For other scripts

- Links that have a preview get the `has-reference-preview` class.
- When a popup has been filled, the page's `document` gets a `reference-preview:filled`
  event. Its `detail` has `body`, the element that holds the popup's content; `url`, the
  address it shows; `title`; and `pin()`, which keeps the popup open.
- A click outside the popups closes them. Clicks on elements with the
  `data-reference-preview-ui` attribute leave them open: give it to controls of your own
  that belong with the popups.

```js
document.addEventListener("reference-preview:filled", (event) => {
  const { body, url, title } = event.detail;
  console.log(`${title} (${url}): ${body.textContent.length} characters`);
});
```

## Links to lines of code

A link to `page.html#L8-L11` can show just lines 8 to 11 of a code block, when each line of
the block has an id: `L-8`, and so on. Sphinx's code highlighter adds those ids when a
block's `linespans` option is set, and this small extension sets it for the code blocks that
have the `with-line-ids` class:

```python
from docutils import nodes


def add_line_ids(app, doctree, docname):
    for block in doctree.findall(nodes.literal_block):
        if "with-line-ids" in block["classes"]:
            block.setdefault("highlight_args", {})["linespans"] = "L"


def setup(app):
    app.connect("doctree-resolved", add_line_ids)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
```

Save it as `_ext/line_ids.py` in your project, and add it to `conf.py`:

```python
import os
import sys

sys.path.insert(0, os.path.abspath("_ext"))
extensions = ["sphinx_reference_previews", "line_ids"]
```

Then give a code block the class, and link to its lines from any page:

```rst
.. literalinclude:: ../src/app.py
   :class: with-line-ids

See `the retry loop <app.html#L12-L20>`_.
```

## Saved pages from other sites

A link to a page on another site gets a preview when a copy of that page is saved in your
project. The `save` command makes the copies, and the build only reads them, so it never
downloads anything.

Before you save pages from a site, check that its licence lets you copy them, and give the
credit it asks for in a site rule (below). The popup shows that credit under the copy.

1. Install the command's extra dependency, Beautiful Soup:

   ```console
   pip install "sphinx-reference-previews[save]"
   ```

2. Name the list of saved pages in `conf.py`. It goes in a folder of `html_static_path`, so
   that the copies become part of the built site:

   ```python
   html_static_path = ["_static"]
   reference_preview_external_manifest = "_static/saved/manifest.json"
   ```

3. Save the pages, from the folder with `conf.py`:

   ```console
   sphinx-reference-previews save _static/saved/manifest.json --sites sites.json https://docs.example.org/guide/install.html
   ```

   The command makes the list if it is not there yet, adds the addresses, and saves a copy
   of each listed page beside it.

4. Keep the list and the copies with your documentation, and build. To refresh every copy,
   run the command again without addresses. A page that has not changed keeps its copy and
   the date it was saved, so the site has nothing to rebuild. A page that cannot be read
   keeps its last copy, and the command then ends with exit status 1.

The command reads `https://` pages only, and refuses a page that redirects to another site.
A copy keeps the main text of a page, with its links made absolute, and the time it was
saved. Scripts, styles, frames, forms and event handlers are taken out. A copy loads nothing
from the other site: each picture becomes the text that describes it (its alt text), and
sound and video are left out. Without a site rule, the main text is the first block that a
Sphinx theme puts a page's text in; pages from other kinds of sites need a rule.

### Site rules

A sites file is a JSON object of host names and rules. This example is
[`docs/sites.example.json`](docs/sites.example.json):

```json
{
  "docs.example.org": {
    "content": "article[role=main]",
    "drop": ".headerlink, .admonition.seealso",
    "credit": {
      "name": "Example Docs",
      "holder": "Example Org",
      "license": "CC BY 4.0",
      "licenseUrl": "https://creativecommons.org/licenses/by/4.0/"
    }
  },
  "wiki.example.org": {
    "content": "#content .page-body",
    "drop": ".edit-link",
    "paths": ["/handbook/"],
    "credits": {
      "/handbook/": {
        "name": "Example Handbook",
        "holder": "The handbook's authors",
        "license": "CC BY-SA 4.0",
        "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/"
      }
    }
  }
}
```

| Key | What it is |
| --- | --- |
| `content` (required) | A CSS selector for the blocks that hold a page's text. |
| `drop` | A CSS selector for the parts inside them to leave out. |
| `paths` | The paths the rule covers, when the site's licence covers only part of it. Pages elsewhere on the site are refused. |
| `credit` | The name, holder, licence and licence address (`https://`) shown under the copy. |
| `credits` | Credits by path, for a site whose parts have different owners. When several of the paths cover a page, the longest one gives its credit. A page with no credit for its path gets the site's `credit`. |

## .NET API previews

Links to the .NET API reference on Microsoft Learn, such as
`https://learn.microsoft.com/en-us/dotnet/api/system.string.join`, can get previews made from
documentation XML: the files that .NET and NuGet packages ship beside their assemblies. The
`dotnet` command reads your built site, finds those links, and writes a preview for each into
the site.

1. Name the list of previews in `conf.py`:

   ```python
   reference_preview_runtime_manifest = "dotnet-previews/manifest.json"
   ```

2. Build the site, then run the command on it:

   ```console
   sphinx-build -b html docs docs/_build/html
   sphinx-reference-previews dotnet docs/_build/html --project src/MyApp
   ```

   Run the command after each build: it reads the links of the built pages.

The command reads documentation XML from:

- the folders given with `--xml-dir`. They are read first, so their text wins;
- the reference packs of .NET, `Microsoft.NETCore.App.Ref` and `Microsoft.AspNetCore.App.Ref`,
  from the .NET installations on the machine or the NuGet package folders;
- for each project given with `--project` (its `.csproj` file or its folder): the NuGet
  packages whose versions it names, in the `.csproj` file or in the nearest
  `Directory.Packages.props`, and the packages its last restore brought in
  (`obj/project.assets.json`).

The files are those of one target framework: the one given with `--framework`, such as
`net8.0`; or else the `<TargetFramework>` of the first project; or else the newest one
installed.

A type's popup shows its summary, its type parameters, and its members with their
summaries. A method, property, field or event shows each overload with its summary,
parameters, result and exceptions; a link to one overload shows only that one. A
namespace's popup lists its types. Each popup says which documentation file its text came
from; remarks and examples are only on the full page.

- Only links to `https://learn.microsoft.com/en-us/dotnet/api/` get previews.
- A name that no documentation XML describes gets no popup; the command lists those names.
  It still ends with exit status 0.
- When the command finds no documentation XML at all, it writes nothing, so the popups
  of its last run stay, and it ends with exit status 2.
- The popups copy text from the XML files into your site. That text belongs to the authors
  of .NET and of each package: check their licences before you publish it.

## Documentation

The [`docs`](docs) folder holds this documentation as a Sphinx site, which is also a working
demonstration of the previews. Build and serve it from the project's folder, then open the
address that the second command shows:

```console
sphinx-build -b html docs docs/_build/html
python -m http.server -d docs/_build/html
```

## Development

```console
pip install -e ".[save]" pytest playwright furo sphinx-rtd-theme pydata-sphinx-theme sphinx-book-theme sphinx-design
python -m playwright install chromium
pytest
```

Without Playwright, the browser tests in `tests/browser` are skipped.

## Credits

[sphinx-tippy](https://github.com/chrisjsewell/sphinx-tippy) by Chris Sewell gave the idea of
hover previews in Sphinx. This is a separate project and uses none of its code. The build
stops with an error if both are enabled, since both would add a popup to the same links.

The popups are drawn with [Tippy.js](https://github.com/atomiks/tippyjs) and
[Popper](https://github.com/popperjs/popper-core), which are included under the MIT licence: see
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Licence

MIT: see [LICENSE](LICENSE).
