sphinx-reference-previews
=========================

Hover previews for the links in a Sphinx site. Point at a link, and a popup shows what it
points to: the section, the glossary term, the API entry, the lines of code, or a saved copy
of a page on another site.

Try it on the :doc:`demonstration page <demo>`, or on any link in the text of these pages.

Install
-------

.. code-block:: console

   pip install sphinx-reference-previews

Then add the extension to ``conf.py``:

.. code-block:: python

   extensions = ["sphinx_reference_previews"]

Build as usual: the links in each page's text now have previews. It works with any HTML
theme, and needs Python 3.9 or later and Sphinx 6 or later. Tippy.js and Popper, which draw
the popups, come with the package, so the build downloads nothing and no CDN is needed.

Popups appear when the site is served, by any web server or, on your own computer, by
``python -m http.server -d _build/html``. A page opened from a file has none: browsers
keep it from reading the site's other pages.

.. toctree::
   :maxdepth: 2

   demo
   line-ids
   settings
   saved-pages
   dotnet
