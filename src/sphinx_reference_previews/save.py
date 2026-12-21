"""Save trimmed copies of pages on other sites, for the previews of links to them.

A Sphinx build never downloads anything. ``sphinx-reference-previews save`` reads each page
that a manifest lists, keeps the page's article, and saves it as JSON beside the manifest;
the extension copies those files into the built site, and a popup reads them from there.

Pages of a site with a rule (from a JSON file of site rules the user writes after reading
each site's licence) are trimmed by that rule and carry the credit it names. Other pages
keep the first block that a Sphinx theme puts a page's text in, with no credit.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import parse_qs, urljoin, urlsplit
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup, Comment
import soupsieve

from . import CONTENT_SELECTORS, __version__

USER_AGENT = f"sphinx-reference-previews/{__version__}"
SIZE_LIMIT = 4 * 1024 * 1024
RULE_KEYS = ("content", "drop", "paths", "credit", "credits")
CREDIT_KEYS = ("name", "holder", "license", "licenseUrl")
HEADING = re.compile(r"h([1-6])")
# Some sites serve each page under a language part such as /en-us/.
LANGUAGE_PART = re.compile(r"^/[a-z]{2}-[a-z]{2}/")
# The names of the files this module writes: the start of the SHA-256 of their contents.
SAVED_NAME = re.compile(r"[0-9a-f]{24}\.json")
UNSAFE_TAGS = ("script, style, link, meta, base, iframe, object, embed, form, input, button, "
               "textarea, select, svg, audio, video, source, track, nav, .headerlink, .copybtn, "
               ".backrefs")
UNSAFE_ATTRIBUTES = {"style", "srcset", "autofocus", "srcdoc", "ping", "xlink:href", "background"}


# Site rules ------------------------------------------------------------------------------

def load_sites(path):
    """Read a JSON file of site rules: {"docs.example.org": {"content": "main", ...}, ...}.

    A rule's keys:

    - ``content`` (required): CSS selector of the blocks that hold a page's text.
    - ``drop``: CSS selector of the parts inside them to leave out.
    - ``paths``: the paths the rule covers, when the site's licence covers only part of it.
      Pages elsewhere on the site are refused.
    - ``credit``: {name, holder, license, licenseUrl}, shown under the preview.
    - ``credits``: {path: credit}, for a site whose parts have different owners. The longest
      path that covers a page gives its credit.
    """
    path = Path(path)
    try:
        rules = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(rules, dict):
        raise ValueError(f"{path} must be a JSON object of host names and site rules")
    sites = {}
    for host, rule in rules.items():
        where = f"{path}, site {host!r}"
        if not re.fullmatch(r"[a-z0-9]([a-z0-9.-]*[a-z0-9])?", host):
            raise ValueError(f"{where}: name the site by its host name alone, in lower case, "
                             "such as docs.example.org")
        if not isinstance(rule, dict):
            raise ValueError(f"{where}: the rule must be a JSON object")
        unknown = [key for key in rule if key not in RULE_KEYS]
        if unknown:
            raise ValueError(f"{where}: unknown key {', '.join(map(repr, unknown))}; "
                             f"a rule's keys are {', '.join(RULE_KEYS)}")
        if "content" not in rule:
            raise ValueError(f'{where}: "content" is required: the CSS selector of the blocks '
                             "that hold a page's text")
        for key in ("content", "drop"):
            if key in rule:
                check_selector(rule[key], f"{where}, {key}")
        paths = rule.get("paths", ["/"])
        if not isinstance(paths, list) or not paths:
            raise ValueError(f'{where}: "paths" must be a list of paths, such as ["/docs/"]')
        for prefix in paths:
            check_path(prefix, f"{where}, paths")
        if "credit" in rule:
            check_credit(rule["credit"], f"{where}, credit")
        credits = rule.get("credits", {})
        if not isinstance(credits, dict):
            raise ValueError(f'{where}: "credits" must be a JSON object of paths and credits')
        for prefix, credit in credits.items():
            check_path(prefix, f"{where}, credits")
            check_credit(credit, f"{where}, credits {prefix!r}")
        sites[host] = {**rule, "paths": tuple(paths)}
    return sites


def check_selector(selector, where):
    if not isinstance(selector, str) or not selector.strip():
        raise ValueError(f"{where}: give a CSS selector as text")
    try:
        soupsieve.compile(selector)
    except soupsieve.SelectorSyntaxError as error:
        raise ValueError(f"{where}: {selector!r} is not a CSS selector that can be used: "
                         f"{str(error).splitlines()[0]}") from error


def check_path(prefix, where):
    if not isinstance(prefix, str) or not prefix.startswith("/"):
        raise ValueError(f"{where}: {prefix!r} is not a path: paths start with /")


def check_credit(credit, where):
    if not isinstance(credit, dict):
        raise ValueError(f"{where}: a credit is a JSON object with {', '.join(CREDIT_KEYS)}")
    unknown = [key for key in credit if key not in CREDIT_KEYS]
    if unknown:
        raise ValueError(f"{where}: unknown key {', '.join(map(repr, unknown))}; "
                         f"a credit's keys are {', '.join(CREDIT_KEYS)}")
    missing = [key for key in CREDIT_KEYS if not isinstance(credit.get(key), str) or not credit[key]]
    if missing:
        raise ValueError(f"{where}: give {', '.join(missing)} as text")
    if not credit["licenseUrl"].startswith("https://"):
        raise ValueError(f"{where}: licenseUrl must be an https:// address")


def under(path, prefix):
    """Whether a page's path is the prefix or under it, by whole path segments."""
    if prefix.endswith("/"):
        return path.startswith(prefix)
    return path == prefix or path.startswith(prefix + "/")


def covered(path, prefix):
    """Like under(), with or without a language part such as /en-us/ at the path's start."""
    return under(path, prefix) or under(LANGUAGE_PART.sub("/", path), prefix)


# Reading a page --------------------------------------------------------------------------

def wrap_sections(soup, article):
    """Put each heading that has an id, and the text under it, in a section of its own.

    A preview of a link to a heading shows the section around it. Sphinx pages have those
    sections already; many other sites only mark the heading.
    """
    for level in range(2, 7):
        for heading in article.find_all(f"h{level}", id=True):
            part = [heading]
            for sibling in heading.next_siblings:
                match = HEADING.fullmatch(getattr(sibling, "name", None) or "")
                if match and int(match.group(1)) <= level:
                    break
                part.append(sibling)
            section = soup.new_tag("section")
            heading.insert_before(section)
            for node in part:
                section.append(node.extract())


def listed_article(soup, base, site):
    """Build the article of a page from the blocks its site's rule names."""
    address = urlsplit(base)
    prefixes = tuple(site.get("paths", ("/",)))
    if not any(covered(address.path, prefix) for prefix in prefixes):
        raise ValueError(f"{base} is outside the paths that the rule for {address.hostname} "
                         f"lists: {', '.join(prefixes)}")
    blocks = soup.select(site["content"])
    if not blocks:
        raise ValueError(f"{base} has no block that matches {site['content']!r}: "
                         "has the site's page layout changed?")
    # A block inside another one is already part of that one.
    outermost = [block for block in blocks
                 if not any(outer is parent for parent in block.parents for outer in blocks)]
    article = soup.new_tag("article")
    for block in outermost:
        article.extend(list(block.contents))
    view = parse_qs(address.query).get("view")
    if view:
        # Some sites (Microsoft Learn) send the steps for every product version in one page
        # and name the version being read in the address.
        for versioned in article.select("[data-moniker]"):
            if not versioned.decomposed and view[0] not in versioned["data-moniker"].split():
                versioned.decompose()
    for permalink in article.select("div.markdown-heading > a.anchor[id^='user-content-']"):
        # A README's heading on GitHub has no id. GitHub puts it on the permalink beside the
        # heading, after "user-content-", and its own script finds that link when the page
        # opens. The saved copy runs no scripts, so the heading takes the id.
        heading = permalink.find_previous_sibling(HEADING)
        if heading is not None:
            heading["id"] = permalink["id"].removeprefix("user-content-")
        permalink.parent.unwrap()
    if site.get("drop"):
        for unwanted in article.select(site["drop"]):
            if not unwanted.decomposed:
                unwanted.decompose()
    wrap_sections(soup, article)
    for code_block in article.find_all("pre"):
        # Each site marks up highlighted code its own way, and that markup is most of a
        # page's size. Keep the code as plain lines.
        for line_break in code_block.find_all("br"):
            line_break.replace_with("\n")
        for line in code_block.select(".token-line"):
            # Some sites put each line in an element of its own, with no line end.
            if not line.get_text().endswith("\n"):
                line.append("\n")
        code = soup.new_tag("code")
        code.string = code_block.get_text()
        code_block.clear()
        code_block.attrs = {}
        code_block.append(code)
    for tag in [article, *article.find_all(True)]:
        # Only the site's own scripts read these, such as a second copy of each code sample
        # for a copy button. The saved copy runs no scripts.
        for name in [name for name in tag.attrs if name.startswith("data-")]:
            del tag[name]
    return article


def extract_article(html, base, site=None):
    """The readable article of a page, as passive markup with absolute links.

    A copy loads nothing from the page's site: each picture becomes the text that describes
    it (its alt text), and sound and video are left out.

    With a site rule, the article is built from the blocks the rule names; without one, it
    is the first block that a Sphinx theme puts a page's text in (CONTENT_SELECTORS).
    """
    soup = BeautifulSoup(html, "html.parser")
    if site:
        article = listed_article(soup, base, site)
    else:
        article = next((node for selector in CONTENT_SELECTORS
                        if (node := soup.select_one(selector)) is not None), None)
    if article is None:
        raise ValueError(f"{base} has no article: no block matches "
                         f"{', '.join(CONTENT_SELECTORS)}")
    for tag in list(article.select(UNSAFE_TAGS)):
        tag.decompose()
    # Browsers read <image> as <img>. An unknown tag may hold the text after it: that stays.
    for image in article.find_all(["img", "image"]):
        if image.get("alt", "").strip():
            image.insert_before(image["alt"])
        image.unwrap()
    for picture in article.find_all("picture"):
        picture.unwrap()
    for comment in article.find_all(string=lambda value: isinstance(value, Comment)):
        comment.extract()
    for tag in [article, *article.find_all(True)]:
        for name in list(tag.attrs):
            if name.lower().startswith("on") or name.lower() in UNSAFE_ATTRIBUTES:
                del tag[name]
        for name in ("href", "src", "poster"):
            if name not in tag.attrs:
                continue
            resolved = urljoin(base, tag[name])
            if urlsplit(resolved).scheme in {"https", "http", "mailto", "tel"}:
                tag[name] = resolved
            else:
                del tag[name]
    article.name = "article"
    article.attrs = {}
    return str(article)


def page_snapshot(url, html, fetched_at, sites=None):
    """One saved page: its address, when it was read, its article, and any credit."""
    address = urlsplit(url)
    site = (sites or {}).get(address.hostname)
    saved = {"url": url, "fetchedAt": fetched_at, "html": extract_article(html, url, site)}
    if site:
        # The most specific path wins: "/handbook/" over "/", in any order.
        credits = site.get("credits", {})
        matching = [prefix for prefix in credits if covered(address.path, prefix)]
        credit = credits[max(matching, key=len)] if matching else site.get("credit")
        if credit:
            saved["credit"] = credit
    return saved


# Downloading -----------------------------------------------------------------------------

def check_address(url):
    """Refuse anything but a plain https:// page address (no user name, no #fragment)."""
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or parts.password is not None or parts.fragment):
        raise ValueError(f"{url} is not a plain https:// page address "
                         "(with no user name and no #fragment)")


def download(url, sites=None):
    """Read one page over https and return its snapshot (see page_snapshot)."""
    check_address(url)
    site = urlsplit(url).netloc
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=15) as response:
        final = urlsplit(response.url)
        if final.scheme != "https" or final.netloc != site:
            raise ValueError(f"{url} redirected to {response.url}, which is not https:// on {site}")
        kind = response.headers.get_content_type()
        if kind != "text/html":
            raise ValueError(f"{url} is not an HTML page: it was sent as {kind}")
        raw = response.read(SIZE_LIMIT + 1)
        if len(raw) > SIZE_LIMIT:
            raise ValueError(f"{url} is larger than the 4 MiB that a saved page may be")
        charset = response.headers.get_content_charset() or "utf-8"
        try:
            html = raw.decode(charset, errors="replace")
        except LookupError:
            html = raw.decode("utf-8", errors="replace")
        final_url = response.url
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return page_snapshot(final_url, html, fetched_at, sites)


# Refreshing a manifest -------------------------------------------------------------------

def unchanged(folder, name, snapshot):
    """Whether the saved file `name` in `folder` holds this snapshot, but for when it was fetched."""
    if not isinstance(name, str) or Path(name).name != name:
        return False
    try:
        saved = json.loads((folder / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False

    def content(copy):
        return {key: value for key, value in copy.items() if key != "fetchedAt"}

    return isinstance(saved, dict) and content(saved) == content(snapshot)


def refresh(manifest, fetch=download, sites=None, add=()):
    """Save every page the manifest lists, and the pages in ``add``; return the failed ones.

    The manifest is a JSON object {page address: saved file name, or null}. Each saved page
    goes in a file named after its contents, beside the manifest. A page that has not changed
    keeps its file, and a page that cannot be read keeps its last saved copy. A copy that a newer
    one replaces is removed.
    """
    manifest = Path(manifest)
    if manifest.exists():
        entries = json.loads(manifest.read_text(encoding="utf-8"))
        if not isinstance(entries, dict):
            raise ValueError(f"{manifest} must be a JSON object of page addresses and file names")
    else:
        entries = {}
    for url in add:
        check_address(url)
        entries.setdefault(url, None)
    manifest.parent.mkdir(parents=True, exist_ok=True)

    def retrieve(url):
        try:
            return url, fetch(url, sites), None
        except Exception as error:  # one page's failure must not stop the others
            return url, None, error

    failures = []
    replaced = set()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for url, snapshot, error in pool.map(retrieve, list(entries)):
            if error is not None:
                failures.append(url)
                status = "kept the saved copy" if entries[url] else "no saved copy"
                print(f"{url}: {status} ({error})", file=sys.stderr)
                continue
            if unchanged(manifest.parent, entries[url], snapshot):
                # The same name keeps the manifest as it was, so the site has nothing to rebuild.
                print(f"Unchanged {url}")
                continue
            payload = json.dumps(snapshot, ensure_ascii=False) + "\n"
            # A name from the contents also gets past browsers' long caching of static files.
            filename = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24] + ".json"
            (manifest.parent / filename).write_text(payload, encoding="utf-8")
            if entries[url] and entries[url] != filename:
                replaced.add(entries[url])
            entries[url] = filename
            print(f"Saved {url}")
    temporary = manifest.with_name(manifest.name + ".tmp")
    temporary.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(manifest)
    for old in replaced - set(entries.values()):
        # Only files this module wrote: a name it did not make is left alone.
        if SAVED_NAME.fullmatch(old):
            (manifest.parent / old).unlink(missing_ok=True)
    return failures
