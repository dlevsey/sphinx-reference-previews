Settings
========

Set these in ``conf.py``. None of them is needed: the defaults suit most sites.

.. list-table::
   :header-rows: 1
   :widths: 32 18 50

   * - Setting
     - Default
     - What it does
   * - ``reference_previews_enabled``
     - ``True``
     - ``False`` builds the site without previews.
   * - ``reference_preview_parent_selector``
     - ``""``
     - A CSS selector for the parts of a page whose links get previews. Empty means the
       page's main text, which is found the same way in every theme.
   * - ``reference_preview_skip_classes``
     - ``("headerlink", "no-preview")``
     - Links with any of these classes get no preview.
   * - ``reference_preview_max_width``
     - ``550``
     - The widest a popup gets, in pixels.
   * - ``reference_preview_max_height``
     - ``450``
     - The tallest a popup gets, in pixels. Longer content scrolls.
   * - ``reference_preview_delay``
     - ``200``
     - How long the pointer rests on a link before its popup opens, in milliseconds.
   * - ``reference_preview_pin_delay``
     - ``1000``
     - How long a popup that the pointer opened stays open before it is pinned, in
       milliseconds.
   * - ``reference_preview_max_depth``
     - ``3``
     - How many popups can be open in a chain, each opened from a link in the one before.
   * - ``reference_preview_external_manifest``
     - ``""``
     - The list of saved pages from other sites, which the ``save`` command writes: a path
       from the folder of ``conf.py``, inside a folder of ``html_static_path``. See
       :doc:`saved-pages`.
   * - ``reference_preview_runtime_manifest``
     - ``""``
     - A list of previews that a later step writes into the built site: a path inside
       ``_static``, such as ``dotnet-previews/manifest.json``. See :doc:`dotnet`.
   * - ``reference_preview_js``
     - the copies of Popper and Tippy.js in the package
     - The scripts the popups need, in the order they load: paths inside ``_static``, or
       addresses.

Links that get no preview
-------------------------

- Links outside the page's main text, such as the navigation and the sidebars, unless
  ``reference_preview_parent_selector`` includes them.
- Links to files that are not pages, such as PDF files, pictures and downloads, and
  ``mailto:`` links.
- Links to other sites, unless a copy of the page was saved (:doc:`saved-pages`) or a later
  step wrote a preview for it (:doc:`dotnet`).
- Links with a class in ``reference_preview_skip_classes``, and links inside an element
  with the ``no-preview`` class or the ``data-no-preview`` attribute. In reStructuredText,
  put ``.. rst-class:: no-preview`` before a paragraph to give its links no preview.

Builders
--------

The HTML builders, such as ``html`` and ``dirhtml``, add previews, also in parallel builds
(``-j``). The builders that make e-books or HTML Help files add none.

Colours and fonts
-----------------

The popups take their colours and font from the theme when it is PyData, Sphinx Book or
Furo, and use plain defaults with other themes. To choose your own, set any of these CSS
variables in a style sheet of your site:

.. code-block:: css

   :root {
     --reference-preview-background: #fffdf7;
     --reference-preview-text: #1d1d1f;
     --reference-preview-border: #d8d2c4;  /* borders, and the empty part of the ring */
     --reference-preview-link: #0b5cad;
     --reference-preview-accent: #0b5cad;  /* the ring, a pinned popup's border, keyboard focus */
     --reference-preview-muted: #6b6b6b;   /* the date and credit of a saved page */
     --reference-preview-font: system-ui, sans-serif;
   }

Add the style sheet with ``html_css_files = ["previews.css"]``, with the file in a folder of
``html_static_path``.

For other scripts
-----------------

- Links that have a preview get the ``has-reference-preview`` class.
- When a popup has been filled, the page's ``document`` gets a ``reference-preview:filled``
  event. Its ``detail`` has ``body``, the element that holds the popup's content; ``url``,
  the address it shows; ``title``; and ``pin()``, which keeps the popup open.
- A click outside the popups closes them. Clicks on elements with the
  ``data-reference-preview-ui`` attribute leave them open: give it to controls of your own
  that belong with the popups.

.. code-block:: javascript

   document.addEventListener("reference-preview:filled", (event) => {
     const { body, url, title } = event.detail;
     console.log(`${title} (${url}): ${body.textContent.length} characters`);
   });
