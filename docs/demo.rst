Demonstration
=============

Point at the links on this page. Each popup shows what its link points to, and the links
inside a popup open popups of their own, up to three in a chain. A popup that the pointer
keeps open for a second is pinned, and then stays open until you close it.

Sections and pages
------------------

This link goes to :ref:`the section about closing popups <closing>` further down this page,
and this one to :doc:`the settings page <settings>`.

Glossary terms
--------------

A :term:`preview` shows what a link points to, and a :term:`pinned preview` stays open.

.. glossary::

   preview
      The popup that shows what a link points to. The links inside it open previews of
      their own; see :term:`pinned preview`.

   pinned preview
      A :term:`preview` that stays open when the pointer leaves it. A preview is pinned when
      the ring in its title bar fills, when you click the ring, or when you drag its title
      bar.

API entries
-----------

The entries below describe an imaginary module, ``shapes``, to show what a link to an API
entry looks like: :py:class:`shapes.Box` and :py:meth:`shapes.Box.area`.

.. py:module:: shapes

.. py:class:: Box(width, height)

   A rectangle with its sides along the axes. Its size is :py:meth:`~shapes.Box.area`.

   .. py:method:: area()

      The area of the box: its width times its height.

      :rtype: float

Lines of code
-------------

`Lines 8 to 11 of line_ids.py <line-ids.html#L8-L11>`_ are the function that gives each
line of a code block its id, which is what lets this link show just those lines.

A page on another site
----------------------

`The example guide <https://docs.example.test/guide.html>`_ is a page on another site. Its
preview shows the copy saved in this site's ``_static/saved`` folder, with the date it was
saved and the credit that the site asks for. The address uses ``example.test``, a name kept
for examples, so the link itself goes nowhere.

.. _closing:

Closing popups
--------------

Press :kbd:`Esc` to close the newest popup, or click the page outside the popups to close
them all. The × button in a popup's title bar closes that one.

.. rst-class:: no-preview

The links in this paragraph have no preview, because the paragraph has the ``no-preview``
class: :doc:`the settings page <settings>`.
