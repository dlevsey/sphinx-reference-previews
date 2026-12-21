"""Browser tests: build a small site, serve it on 127.0.0.1 and open it in headless Chromium.

Skipped when Playwright is not installed. Chromium must be installed for Playwright
(`python -m playwright install chromium`).
"""

import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from helpers import BuildFailed, run_sphinx, write_project

sync_api = pytest.importorskip("playwright.sync_api")

# Fills in the code lines' ids: Pygments wraps each line in <span id="L-1">, which a link
# such as file.py.html#L2-L3 points to. The README shows the same few lines.
LINE_IDS = '''\
from docutils import nodes


def add_line_ids(app, doctree, docname):
    for block in doctree.findall(nodes.literal_block):
        if "with-line-ids" in block["classes"]:
            block.setdefault("highlight_args", {})["linespans"] = "L"


def setup(app):
    app.connect("doctree-resolved", add_line_ids)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
'''

SAVED_GUIDE = {
    "url": "https://docs.example.test/guide.html",
    "fetchedAt": "2026-12-01T12:00:00Z",
    "html": "<article><h1>Guide</h1><p>Saved guide text.</p></article>",
    "credit": {"name": "Example Docs", "holder": "Example Org.", "license": "CC BY 4.0",
               "licenseUrl": "https://creativecommons.org/licenses/by/4.0/"},
}

SITE = {
    "line_ids.py": LINE_IDS,
    "index.rst": """\
Home
====

A term: :term:`the tenant term <tenant>`. A function: :py:func:`the run function <run>`.
A section: :ref:`the details section <details>`. A page: :doc:`the other page <other>`.
A page on another site: `the saved guide <https://docs.example.test/guide.html>`_.
A listed page with no saved copy: `the missing guide <https://docs.example.test/missing.html>`_.
Some code: `lines 2 to 3 <source/file.py.html#L2-L3>`_.

.. raw:: html

   <p class="not-pages">
     <a href="mailto:someone@example.test">mail</a>
     <a href="files/report.pdf">report</a>
     <a href="other.html" download>download</a>
     <a href="javascript:void(0)">script</a>
     <a href="_static/picture.png">picture</a>
   </p>
   <p class="pages-without-extension">
     <a href="other">other, without .html</a>
     <a href="folder/">a folder</a>
   </p>

.. toctree::

   other
   glossary
   api
   source/file.py
""",
    "other.rst": """\
Other page
==========

Intro text of the other page.

.. _details:

Details
-------

The details section text.

Later
-----

Text after the details.
""",
    "glossary.rst": """\
Glossary
========

.. glossary::

   tenant
      A customer with its own separate data. Its files live in a :term:`workspace`.

   workspace
      Where the files of a :term:`tenant` are kept.
""",
    "api.rst": """\
API
===

.. py:function:: run(path)

   Run the job found at path. Stop it with :py:func:`stop`.

.. py:function:: stop()

   Stop the running job.
""",
    "source/file.py.rst": """\
file.py
=======

.. code-block:: python
   :class: with-line-ids

   class Box:
       def size(self):
           return 3
""",
    "_static/saved/manifest.json": json.dumps({"https://docs.example.test/guide.html": "guide.json",
                                               "https://docs.example.test/missing.html": None}),
    "_static/saved/guide.json": json.dumps(SAVED_GUIDE),
}


def site_conf(theme):
    return (
        "import os, sys\n"
        "sys.path.insert(0, os.path.abspath('.'))\n"
        "extensions = ['sphinx_reference_previews', 'line_ids']\n"
        f"html_theme = {theme!r}\n"
        "html_static_path = ['_static']\n"
        "reference_preview_external_manifest = '_static/saved/manifest.json'\n"
        "reference_preview_delay = 0\n"
        "reference_preview_pin_delay = 500\n"
    )


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """built(theme="alabaster", builder="html", conf="", files=None) -> output folder."""
    cache = {}

    def run(theme="alabaster", builder="html", conf="", files=None):
        key = (theme, builder, conf, json.dumps(files or {}, sort_keys=True))
        if key not in cache:
            folder = tmp_path_factory.mktemp("site")
            write_project(folder / "src", {**SITE, **(files or {}), "conf.py": site_conf(theme) + conf})
            result = run_sphinx(folder / "src", folder / "out", builder=builder)
            if result.returncode:
                raise BuildFailed(result.stdout + result.stderr)
            cache[key] = folder / "out"
        return cache[key]

    return run


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def serve():
    """serve(folder) -> the address of a local web server for that folder."""
    servers = {}

    def run(folder):
        if folder not in servers:
            handler = functools.partial(QuietHandler, directory=str(folder))
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            servers[folder] = server
        return f"http://127.0.0.1:{servers[folder].server_address[1]}/"

    yield run
    for server in servers.values():
        server.shutdown()
        server.server_close()


@pytest.fixture(scope="session")
def browser():
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def page(browser):
    """A fresh page. Any script error on it fails the test."""
    context = browser.new_context(locale="en-US", timezone_id="UTC",
                                  viewport={"width": 1280, "height": 900})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.script_errors = errors
    yield page
    context.close()
    assert errors == [], errors
