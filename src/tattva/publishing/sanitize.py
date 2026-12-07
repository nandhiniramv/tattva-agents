"""Neutralize model-written text before it is rendered as Markdown or a Google Doc.

Note text is written by a model that read untrusted video content, so a successful prompt
injection shows up here: a planted link, an image that loads a remote URL (a classic
exfiltration channel), raw HTML, or a fake heading that starts a new section. Citation
links are built in code from passage IDs and are not passed through this module.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

from tattva.llm.untrusted import normalize_untrusted

ALLOWED_LINK_HOSTS = frozenset(
    {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"}
)
LINK_REMOVED = "[link removed]"
IMAGE_REMOVED = "[image removed]"

_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]*)\)")
_LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
_URL_RE = re.compile(r"\b(?:https?://|www\.)[^\s<>()\[\]]+", re.IGNORECASE)
_HTML_RE = re.compile(r"[<>]")
_BLOCK_START_RE = re.compile(r"^(\s*)(#{1,6}\s|>|-{3,}\s*$|={3,}\s*$)")


def _allowed(url: str) -> bool:
    candidate = url if "://" in url else f"https://{url}"
    host = (urlparse(candidate).hostname or "").lower()
    return host in ALLOWED_LINK_HOSTS


def _strip_links(text: str) -> str:
    text = _IMAGE_RE.sub(IMAGE_REMOVED, text)
    text = _LINK_RE.sub(lambda m: m.group(1) if not _allowed(m.group(2)) else m.group(0), text)
    return _URL_RE.sub(lambda m: m.group(0) if _allowed(m.group(0)) else LINK_REMOVED, text)


def clean_inline(
    text: str | None, *, max_chars: int | None = None, markdown: bool = True
) -> str:
    """One-line field (title, idea, claim): no links, HTML, or line breaks.

    ``markdown=False`` is for plain-text targets such as a Drive file name, where a
    backslash escape would show up literally.
    """
    out = _strip_links(normalize_untrusted(text or ""))
    if markdown:
        out = _HTML_RE.sub(lambda m: "\\" + m.group(0), out)
    out = " ".join(out.split())
    if max_chars is not None and len(out) > max_chars:
        out = out[: max_chars - 1].rstrip() + "…"
    return out


def clean_block(text: str | None) -> str:
    """Multi-paragraph field (summary): keeps paragraphs, neutralizes block syntax."""
    out = _strip_links(normalize_untrusted(text or ""))
    out = _HTML_RE.sub(lambda m: "\\" + m.group(0), out)
    lines = [_BLOCK_START_RE.sub(lambda m: m.group(1) + "\\" + m.group(2), ln) for ln in
             out.split("\n")]
    return "\n".join(lines).strip()
