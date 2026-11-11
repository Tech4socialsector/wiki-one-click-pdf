"""Makes older wiki pages render correctly on Wiki 3 (Frappe 16).

Wiki 2 accepted markdown that Wiki 3's stricter CommonMark parser shows as
raw text, so after the upgrade some links and images stopped working:

- File links with spaces: `[Letter](/files/Format of Letter (1).doc)`.
  CommonMark doesn't allow spaces in a link address; they are encoded
  (%20), which works for every renderer.
- Markdown inside HTML: `<center> ![](/files/a.png) </center>`. CommonMark
  doesn't read markdown inside an HTML block (it runs until the next blank
  line), so those images and links become <img> / <a> tags.

The stored content is left as it is: the fix is applied each time a page is
rendered, so pages written this way later work too.
"""

import html
import re

import frappe

# `[text](url)` or `![alt](url "title")`. The address may hold balanced
# parentheses, as Frappe file names often do: `/files/Plan (2).png`.
LINK_RE = re.compile(r'(!?)\[([^\]\n]*)\]\(\s*((?:[^()\s"]|[ \t]|\([^()\n"]*\))+?)\s*(?:"([^"\n]*)"\s*)?\)')

# Wiki 3 turns these image links into video / PDF players itself.
_MEDIA_RE = re.compile(r"\.(mp4|webm|ogg|ogv|mov|m4v|pdf)(?:[?#].*)?$", re.IGNORECASE)

# Rendered-page cache key: a new one, so pages cached before this fix are
# rendered again (and processes still running older code can't refill it).
CONTENT_CACHE_KEY = "wiki_rendered_content_wiki_pdf_v1"


def fix_markdown(content):
    if not content or ("](" not in content):
        return content
    try:
        return _fix(content)
    except Exception:
        # Rendering must never break because of this.
        frappe.logger().error(f"Wiki PDF: could not fix page markdown: {frappe.get_traceback()}")
        return content


def _fix(content):
    content = content.replace("\r\n", "\n")
    lines = content.split("\n")
    html_lines, code_lines = set(), set()
    for token in _parser().parse(content):
        if not token.map:
            continue
        start, end = token.map
        if token.type == "html_block":
            html_lines.update(range(start, end))
        elif token.type in ("fence", "code_block"):
            code_lines.update(range(start, end))

    for i, line in enumerate(lines):
        if i in code_lines or "](" not in line:
            continue
        if i in html_lines:
            lines[i] = LINK_RE.sub(_to_html, line)
        else:
            lines[i] = LINK_RE.sub(_encode_spaces, line)
    return "\n".join(lines)


def _parser():
    """The parser Wiki 3 renders with, so HTML blocks are found the same way."""
    try:
        from wiki.wiki.markdown import _build_markdown

        return _build_markdown()
    except Exception:
        from markdown_it import MarkdownIt

        return MarkdownIt("commonmark", {"html": True}).enable(["table"])


def _clean_url(url):
    url = url.strip()
    if url.startswith("<") and url.endswith(">"):
        url = url[1:-1]
    return url.replace(" ", "%20").replace("\t", "%20")


def _encode_spaces(m):
    bang, text, url, title = m.groups()
    if not re.search(r"\s", url.strip()) or url.strip().startswith("<"):
        return m.group(0)
    title = f' "{title}"' if title is not None else ""
    return f"{bang}[{text}]({_clean_url(url)}{title})"


def _to_html(m):
    bang, text, url, title = m.groups()
    url = _clean_url(url)
    if bang and _MEDIA_RE.search(url):
        return m.group(0)
    attr = lambda v: html.escape(v, quote=True)  # noqa: E731
    title_attr = f' title="{attr(title)}"' if title else ""
    if bang:
        return f'<img src="{attr(url)}" alt="{attr(text)}"{title_attr}>'
    return f'<a href="{attr(url)}"{title_attr}>{text}</a>'


def patch_wiki_renderer():
    """before_request / before_job hook: run Wiki 3's markdown renderer through
    fix_markdown. Does nothing on Wiki 2, or once already patched."""
    try:
        from wiki.wiki import markdown as wiki_markdown
    except ImportError:
        return
    original = getattr(wiki_markdown, "render_markdown_with_toc", None)
    if original is None or getattr(original, "_wiki_pdf_fixed", False):
        return

    def render_markdown_with_toc(content):
        return original(fix_markdown(content))

    render_markdown_with_toc._wiki_pdf_fixed = True
    # render_markdown calls it through the module, so it's covered too.
    wiki_markdown.render_markdown_with_toc = render_markdown_with_toc
    try:
        from wiki.frappe_wiki.doctype.wiki_document import wiki_document
    except ImportError:
        return
    if hasattr(wiki_document, "render_markdown_with_toc"):
        wiki_document.render_markdown_with_toc = render_markdown_with_toc
    if hasattr(wiki_document, "WIKI_CONTENT_CACHE_KEY"):
        wiki_document.WIKI_CONTENT_CACHE_KEY = CONTENT_CACHE_KEY
