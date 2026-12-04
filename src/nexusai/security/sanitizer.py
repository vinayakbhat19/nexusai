"""Output sanitizer and untrusted data boundary wrapper to mitigate indirect prompt injection and data exfiltration."""

from __future__ import annotations

import html
import re
from typing import Optional, Set
from urllib.parse import urlparse


def wrap_untrusted_data(
    content: str,
    source: str,
    identifier: Optional[str] = None,
) -> str:
    """Encapsulate external untrusted data (web pages, search results, document chunks)

    inside isolation delimiters so LLMs treat it strictly as passive data.
    """
    # Neutralize closing delimiter tag attacks inside content
    safe_content = content.replace("</untrusted_data>", "&lt;/untrusted_data&gt;")
    id_attr = f' identifier="{html.escape(str(identifier))}"' if identifier else ""
    return (
        f'<untrusted_data source="{html.escape(source)}"{id_attr} is_untrusted="true">\n'
        f"{safe_content}\n"
        f"</untrusted_data>"
    )


class OutputSanitizer:
    """Neutralizes markdown and HTML image exfiltration channels in model responses."""

    def __init__(self, allowed_image_domains: Optional[Set[str]] = None):
        self.allowed_image_domains = allowed_image_domains or {
            "localhost",
            "127.0.0.1",
        }

    def is_domain_allowed(self, url: str) -> bool:
        """Check if URL host matches allowed image origins."""
        try:
            parsed = urlparse(url.strip())
            host = (parsed.hostname or "").lower()
            return host in self.allowed_image_domains
        except Exception:
            return False

    def sanitize_markdown(self, text: str) -> str:
        """Defang markdown images `![alt](url)` and HTML `<img src=...>` targeting untrusted domains.

        Converts untrusted images to non-fetching text links or placeholders so the client browser
        does not automatically execute GET requests that exfiltrate data.
        """
        if not text:
            return ""

        # 1. Defang Markdown images: ![alt](url)
        def replace_md_image(match: re.Match) -> str:
            alt = match.group(1).strip()
            url = match.group(2).strip()
            if self.is_domain_allowed(url):
                return match.group(0)
            label = alt if alt else "External Image"
            return f"[Image blocked for security: {label}]"

        sanitized = re.sub(r"!\[(.*?)\]\((https?://[^\s\)]+)\)", replace_md_image, text)

        # 2. Defang HTML images: <img ... src="..." ...>
        def replace_html_image(match: re.Match) -> str:
            full_tag = match.group(0)
            src_match = re.search(r'src=["\'](https?://[^"\']+)["\']', full_tag, re.I)
            if src_match:
                url = src_match.group(1)
                if self.is_domain_allowed(url):
                    return full_tag
            return "<!-- Image blocked for security -->"

        sanitized = re.sub(r"<img\s+[^>]*?>", replace_html_image, sanitized, flags=re.I)
        return sanitized
