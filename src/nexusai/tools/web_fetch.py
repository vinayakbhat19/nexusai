"""Web fetch tool with strict SSRF protection and text extraction."""

from __future__ import annotations

import ipaddress
import logging
import socket
from typing import Any, Dict, Optional
from urllib.parse import urljoin, urlparse

import httpx

from nexusai.tools.registry import BaseTool

logger = logging.getLogger(__name__)

# Comprehensive blocked IP subnets for SSRF defense
_BLOCKED_NETWORKS = [
    # IPv4 Private, loopback, link-local, carrier NAT, benchmark & multicast
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.0.0.0/24"),
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("192.88.99.0/24"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("198.18.0.0/15"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
    ipaddress.ip_network("224.0.0.0/4"),
    ipaddress.ip_network("240.0.0.0/4"),
    ipaddress.ip_network("255.255.255.255/32"),
    # IPv6 Loopback, unique local, link-local, documentation & multicast
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("::/128"),
    ipaddress.ip_network("::ffff:0:0/96"),
    ipaddress.ip_network("64:ff9b::/96"),
    ipaddress.ip_network("100::/64"),
    ipaddress.ip_network("2001::/23"),
    ipaddress.ip_network("2001:db8::/32"),
    ipaddress.ip_network("2002::/16"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]


def is_ip_blocked(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Check if an IP address belongs to any private, loopback, link-local, or reserved range."""
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    ):
        return True
    return any(ip in net for net in _BLOCKED_NETWORKS)


def validate_url_safe(url: str) -> None:
    """Validate that the given URL scheme and resolved target IP are public and safe from SSRF."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(
            f"SSRF protection: Invalid URL scheme '{parsed.scheme}'. Only http and https are allowed."
        )

    hostname = parsed.hostname
    if not hostname:
        raise ValueError("SSRF protection: Missing hostname in URL.")

    # 1. Direct IP check (e.g. 127.0.0.1 or 169.254.169.254 or ::1)
    clean_host = hostname.strip("[]")
    try:
        ip = ipaddress.ip_address(clean_host)
        if is_ip_blocked(ip):
            raise ValueError(
                f"SSRF protection: Access to private or reserved IP '{ip}' is blocked."
            )
        return
    except ValueError as e:
        if "SSRF protection" in str(e):
            raise
        # Not a raw IP literal, proceed to DNS resolution

    # 2. DNS resolution check (resolves hostnames like localhost, internal domains, etc.)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        addr_info = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        raise ValueError(f"SSRF protection: Failed to resolve hostname '{hostname}': {e}") from e

    if not addr_info:
        raise ValueError(f"SSRF protection: Could not resolve hostname '{hostname}'.")

    for item in addr_info:
        sockaddr = item[4]
        ip_str = sockaddr[0]
        ip = ipaddress.ip_address(ip_str)
        if is_ip_blocked(ip):
            raise ValueError(
                f"SSRF protection: Resolved IP '{ip}' for host '{hostname}' is private/reserved and blocked."
            )


class WebFetchTool(BaseTool):
    """Safely fetches and extracts content from a URL with strict SSRF defense."""

    name = "web_fetch"
    description = (
        "Fetch and extract readable text content from a web URL with strict SSRF protection "
        "and content distillation."
    )
    parameters: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "The HTTP or HTTPS URL to fetch.",
            },
            "max_length": {
                "type": "integer",
                "description": "Maximum characters of text to return (default 8000, max 20000).",
            },
        },
        "required": ["url"],
    }

    def __init__(self, timeout: float = 10.0, max_redirects: int = 5):
        self.timeout = timeout
        self.max_redirects = max_redirects

    def run(self, url: str, max_length: Optional[int] = None) -> str:
        """Fetch URL content, validating each redirect against SSRF constraints."""
        current_url = url.strip()
        headers = {"User-Agent": "NexusAI-Research/0.1 (+https://github.com/nexusai)"}
        char_limit = min(max_length or 8000, 20000)

        with httpx.Client(timeout=self.timeout, follow_redirects=False, headers=headers) as client:
            for _ in range(self.max_redirects + 1):
                validate_url_safe(current_url)

                try:
                    resp = client.get(current_url)
                except Exception as e:
                    raise RuntimeError(f"Network error fetching '{current_url}': {e}") from e

                if resp.is_redirect or resp.status_code in (301, 302, 303, 307, 308):
                    location = resp.headers.get("Location")
                    if not location:
                        break
                    current_url = urljoin(current_url, location)
                    continue

                resp.raise_for_status()

                # Content extraction using trafilatura
                content_type = resp.headers.get("content-type", "").lower()
                if "html" in content_type or not content_type:
                    try:
                        import trafilatura

                        extracted = trafilatura.extract(
                            resp.text,
                            include_links=True,
                            include_images=False,
                            output_format="txt",
                        )
                        if extracted and extracted.strip():
                            return extracted.strip()[:char_limit]
                    except Exception as e:
                        logger.warning(f"Trafilatura extraction failed, falling back to raw text: {e}")

                return resp.text[:char_limit]

            raise ValueError(f"Too many redirects (exceeded {self.max_redirects})")
