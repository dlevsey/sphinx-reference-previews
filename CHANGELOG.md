# Changelog

## 0.1.0 (not yet released)

The first version.

- Hover previews for the links in a Sphinx site: sections, glossary terms, API entries,
  pages, and lines of code. They work with any HTML theme and in parallel builds.
- Popups that the pointer opened pin after a second. Popups can be moved by their title bar,
  and open popups of their own for the links inside them, up to three in a chain. They can
  be used from the keyboard, and a popup that the keyboard focus opened closes when the
  focus moves on.
- A link's popup is made when the link is first used, so a page with thousands of links
  loads almost as quickly as it would without previews.
- The `save` command keeps trimmed copies of pages on other sites, with site rules for the
  part to keep and the credit to show.
- The `dotnet` command makes previews of links to the .NET API reference on Microsoft Learn,
  from the documentation XML of .NET and of NuGet packages.
- Tippy.js 6.3.7 and Popper 2.11.8 are included.
