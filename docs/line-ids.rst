Links to lines of code
======================

A link to ``page.html#L8-L11`` can show just lines 8 to 11 of a code block, when each line
of the block has an id: ``L-8``, and so on. Sphinx's code highlighter adds those ids when a
block's ``linespans`` option is set, and this small extension sets it for the code blocks
that have the ``with-line-ids`` class:

.. literalinclude:: _ext/line_ids.py
   :language: python
   :class: with-line-ids

Put it in a folder of your project, such as ``_ext``, and add it to ``conf.py``:

.. code-block:: python

   import os
   import sys

   sys.path.insert(0, os.path.abspath("_ext"))
   extensions = ["sphinx_reference_previews", "line_ids"]

Then give a code block the class, and link to its lines from any page:

.. code-block:: rst

   .. literalinclude:: ../src/app.py
      :class: with-line-ids

   See `the retry loop <app.html#L12-L20>`_.

The code at the top of this page has the class, so this link to
`its lines 14 to 16 <#L14-L16>`_ has a preview.
