Saved pages from other sites
============================

A link to a page on another site gets a preview when a copy of that page is saved in your
project. The ``save`` command makes the copies, and the build only reads them, so it never
downloads anything.

Before you save pages from a site, check that its licence lets you copy them, and give the
credit it asks for in a site rule (below). The popup shows that credit under the copy.

1. Install the command's extra dependency, Beautiful Soup:

   .. code-block:: console

      pip install "sphinx-reference-previews[save]"

2. Name the list of saved pages in ``conf.py``. It goes in a folder of ``html_static_path``,
   so that the copies become part of the built site:

   .. code-block:: python

      html_static_path = ["_static"]
      reference_preview_external_manifest = "_static/saved/manifest.json"

3. Save the pages, from the folder with ``conf.py``:

   .. code-block:: console

      sphinx-reference-previews save _static/saved/manifest.json --sites sites.json https://docs.example.org/guide/install.html

   The command makes the list if it is not there yet, adds the addresses, and saves a copy
   of each listed page beside it.

4. Keep the list and the copies with your documentation, and build. To refresh every copy,
   run the command again without addresses. A page that has not changed keeps its copy and
   the date it was saved, so the site has nothing to rebuild. A page that cannot be read
   keeps its last copy, and the command then ends with exit status 1.

The command reads ``https://`` pages only, and refuses a page that redirects to another
site.

What a copy keeps
-----------------

A copy keeps the main text of a page, with its links made absolute, and the time it was
saved. Scripts, styles, frames, forms and event handlers are taken out. A copy loads
nothing from the other site: each picture becomes the text that describes it (its alt
text), and sound and video are left out. Without a site rule, the main text is the first
block that a Sphinx theme puts a page's text in; pages from other kinds of sites need a
rule.

Site rules
----------

A sites file is a JSON object of host names and rules. This example, ``sites.example.json``
in the ``docs`` folder of the package's source, uses each key:

.. literalinclude:: sites.example.json
   :language: json

``content`` (required)
   A CSS selector for the blocks that hold a page's text.
``drop``
   A CSS selector for the parts inside them to leave out.
``paths``
   The paths the rule covers, when the site's licence covers only part of it. Pages
   elsewhere on the site are refused.
``credit``
   The name, holder, licence and licence address (``https://``) shown under the copy.
``credits``
   Credits by path, for a site whose parts have different owners. When several of the
   paths cover a page, the longest one gives its credit. A page with no credit for its path
   gets the site's ``credit``.
