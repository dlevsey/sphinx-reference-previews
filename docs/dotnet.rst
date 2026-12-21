.NET API previews
=================

Links to the .NET API reference on Microsoft Learn, such as
``https://learn.microsoft.com/en-us/dotnet/api/system.string.join``, can get previews made
from documentation XML: the files that .NET and NuGet packages ship beside their
assemblies. The ``dotnet`` command reads your built site, finds those links, and writes a
preview for each into the site.

1. Name the list of previews in ``conf.py``:

   .. code-block:: python

      reference_preview_runtime_manifest = "dotnet-previews/manifest.json"

2. Build the site, then run the command on it:

   .. code-block:: console

      sphinx-build -b html docs docs/_build/html
      sphinx-reference-previews dotnet docs/_build/html --project src/MyApp

   Run the command after each build: it reads the links of the built pages.

Where the XML comes from
------------------------

- The folders given with ``--xml-dir``. They are read first, so their text wins.
- The reference packs of .NET, ``Microsoft.NETCore.App.Ref`` and
  ``Microsoft.AspNetCore.App.Ref``, from the .NET installations on the machine or the
  NuGet package folders.
- For each project given with ``--project`` (its ``.csproj`` file or its folder): the
  NuGet packages whose versions it names, in the ``.csproj`` file or in the nearest
  ``Directory.Packages.props``, and the packages its last restore brought in
  (``obj/project.assets.json``).

The files are those of one target framework: the one given with ``--framework``, such as
``net8.0``; or else the ``<TargetFramework>`` of the first project; or else the newest one
installed.

What the popups show
--------------------

- A type: its summary and type parameters, and its members with their summaries.
- A method, property, field or event: each overload with its summary, parameters, result
  and exceptions. A link to one overload shows only that one.
- A namespace: its types with their summaries.

Each popup says which documentation file its text came from. Remarks and examples are only
on the full page.

Limits
------

- Only links to ``https://learn.microsoft.com/en-us/dotnet/api/`` get previews.
- A name that no documentation XML describes gets no popup; the command lists those names.
  It still ends with exit status 0.
- When the command finds no documentation XML at all, it writes nothing, so the popups
  of its last run stay, and it ends with exit status 2.
- The popups copy text from the XML files into your site. That text belongs to the authors
  of .NET and of each package: check their licences before you publish it.
