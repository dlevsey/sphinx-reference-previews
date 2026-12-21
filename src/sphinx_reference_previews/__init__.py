"""Hover previews for the links in a Sphinx site.

A link's popup shows the section, glossary term or API entry it points to, the lines of
code it names, or a saved copy of a page on another site. The browser side is
static/reference-previews/reference-previews.js; this module adds it to each page,
together with the settings below.
"""

import json
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from sphinx.errors import ConfigError

__version__ = "0.1.0"

STATIC = Path(__file__).resolve().parent / "static"

# Where a page's own content is, in this order: the first one a page has is used, both
# for the links that get previews and for what a preview shows. One combined selector
# would match an outer <main> before the article inside it, and bring the page's
# sidebars into the popup.
CONTENT_SELECTORS = (
    "article.bd-article",          # PyData theme, Sphinx Book Theme
    '[itemprop="articleBody"]',    # Read the Docs theme
    'article[role="main"]',        # Furo
    'div.body[role="main"]',       # Alabaster and Sphinx's other built-in themes
    "article",
    ".rst-content",
    '[role="main"]',
    "main",
    ".document",
)

VENDOR_JS = (
    "reference-previews/vendor/popper.min.js",
    "reference-previews/vendor/tippy-bundle.umd.min.js",
)


def manifest_folder(app, manifest):
    """Where the saved pages are served, under _static: the manifest's folder, relative to
    the html_static_path folder that holds it. None if no such folder holds it."""
    folder = (Path(app.confdir) / manifest).resolve().parent
    for entry in app.config.html_static_path:
        static = (Path(app.confdir) / entry).resolve()
        if static == STATIC or not static.is_dir():
            continue
        try:
            return PurePosixPath(folder.relative_to(static).as_posix())
        except ValueError:
            continue
    return None


def external_pages(app):
    """The saved copies of pages on other sites: {page URL: file under _static, or None}.

    The manifest is a JSON object written by the save command; None means "no copy can be
    shown", so the link gets no preview. Nothing is downloaded during the build.
    """
    manifest = app.config.reference_preview_external_manifest
    if not manifest:
        return {}
    try:
        served = manifest_folder(app, manifest)
        if served is None:
            raise ValueError("it must be inside a folder listed in html_static_path, so that "
                             "the saved pages are copied into the built site")
        path = Path(app.confdir) / manifest
        entries = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(entries, dict):
            raise ValueError("it must be a JSON object of page addresses and file names")
        pages = {}
        for url, filename in entries.items():
            parts = urlsplit(url)
            if parts.scheme != "https" or not parts.netloc or parts.fragment:
                raise ValueError(f"{url} is not an https:// address without a #fragment")
            if filename is not None and (
                    not isinstance(filename, str) or not filename.endswith(".json")
                    or PurePosixPath(filename).name != filename or "\\" in filename
                    or not (path.parent / filename).is_file()):
                raise ValueError(f"the saved page {filename!r} for {url} is not a .json file "
                                 "beside the manifest")
            pages[url] = str(served / filename) if filename else None
        return pages
    except (OSError, ValueError) as error:
        raise ConfigError(f"Invalid reference preview manifest {manifest}: {error}") from error


def runtime_manifest(app):
    """A manifest written into the built site after the build, as a path inside _static."""
    manifest = app.config.reference_preview_runtime_manifest
    path = PurePosixPath(manifest)
    if manifest and (path.is_absolute() or ".." in path.parts or path.suffix != ".json"
                     or any(character in manifest for character in "\\:?#")):
        raise ConfigError(f"Invalid reference_preview_runtime_manifest {manifest}: "
                          "use a relative .json path inside _static, such as "
                          "dotnet-previews/manifest.json")
    return manifest


def wants_previews(app):
    """True for builders that make web pages; e-books and HTML Help are "embedded" and get none."""
    return (app.builder.format == "html" and not getattr(app.builder, "embedded", False)
            and app.config.reference_previews_enabled)


def configure_assets(app):
    if not wants_previews(app):
        return
    if "sphinx_tippy" in app.extensions:
        raise ConfigError(
            "sphinx_reference_previews and sphinx_tippy would both add a popup to the same "
            "links: remove sphinx_tippy from extensions, or set reference_previews_enabled = False."
        )

    app.config.html_static_path.append(str(STATIC))
    config = {
        "parentSelector": app.config.reference_preview_parent_selector,
        "contentSelectors": list(CONTENT_SELECTORS),
        "skipClasses": list(app.config.reference_preview_skip_classes),
        "maxWidth": app.config.reference_preview_max_width,
        "maxHeight": app.config.reference_preview_max_height,
        "delay": app.config.reference_preview_delay,
        "pinDelay": app.config.reference_preview_pin_delay,
        "maxDepth": app.config.reference_preview_max_depth,
        "externalPages": external_pages(app),
        "runtimeManifest": runtime_manifest(app),
    }
    # Escaping "<" keeps a setting from ending the script element early.
    payload = json.dumps(config).replace("<", "\\u003c")
    # An inline script gets the name "", not None. Sphinx 7 and 8 add every script again
    # before writing, with None changed to "", so a script named None would appear twice.
    app.add_js_file("", body=f"window.REFERENCE_PREVIEW_CONFIG = {payload};", priority=490)
    for priority, library in enumerate(app.config.reference_preview_js, start=500):
        app.add_js_file(library, priority=priority, defer="defer")
    app.add_js_file("reference-previews/reference-previews.js", priority=510, defer="defer")
    app.add_css_file("reference-previews/reference-previews.css", priority=600)


def changed_preview_pages(app, env, added, changed, removed):
    """Rewrite every page when only the saved-pages manifest changed, since each page
    carries the list."""
    if not wants_previews(app):
        return []
    pages = external_pages(app)
    if pages != getattr(env, "reference_preview_external_pages", None):
        env.reference_preview_external_pages = pages
        return sorted(env.found_docs - removed)
    return []


def setup(app):
    app.add_config_value("reference_previews_enabled", True, "html", types=[bool])
    # The parts of a page whose links get previews. "" means the page's main content.
    app.add_config_value("reference_preview_parent_selector", "", "html", types=[str])
    app.add_config_value("reference_preview_skip_classes", ("headerlink", "no-preview"), "html",
                         types=[list, tuple])
    # Popper and Tippy.js, in the order they load. Paths are inside _static; URLs work too.
    app.add_config_value("reference_preview_js", VENDOR_JS, "html", types=[list, tuple])
    app.add_config_value("reference_preview_max_width", 550, "html", types=[int])
    app.add_config_value("reference_preview_max_height", 450, "html", types=[int])
    app.add_config_value("reference_preview_delay", 200, "html", types=[int])
    # How long a preview stays open before it is pinned, in milliseconds.
    app.add_config_value("reference_preview_pin_delay", 1000, "html", types=[int])
    # How many previews can be open in a chain, each opened from a link in the one before.
    app.add_config_value("reference_preview_max_depth", 3, "html", types=[int])
    # A JSON file inside an html_static_path folder, written by the save command.
    app.add_config_value("reference_preview_external_manifest", "", "html", types=[str])
    # A manifest that a later step writes into the built site, such as the dotnet command's.
    app.add_config_value("reference_preview_runtime_manifest", "", "html", types=[str])
    app.connect("builder-inited", configure_assets)
    app.connect("env-get-outdated", changed_preview_pages)
    return {"version": __version__, "parallel_read_safe": True, "parallel_write_safe": True}
