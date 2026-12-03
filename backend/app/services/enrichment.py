from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
from urllib.parse import urlparse

import dns.asyncresolver
import httpx
from bs4 import BeautifulSoup

from app.schemas.enrichment import EnrichmentResult
from app.schemas.lead import ExtractedLead


FREE_EMAIL_DOMAINS = {
    "gmail.com",
    "googlemail.com",
    "yahoo.com",
    "yahoo.in",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "icloud.com",
    "me.com",
    "proton.me",
    "protonmail.com",
    "aol.com",
    "zoho.com",
}


def normalize_domain(value: str | None) -> str | None:
    """Return a clean hostname, or None when the input is not a valid domain."""

    if not value:
        return None

    candidate = value.strip().lower()

    if "://" in candidate:
        candidate = urlparse(candidate).hostname or ""

    candidate = candidate.split("/")[0].split(":")[0].rstrip(".")

    if not candidate:
        return None

    if candidate in {"localhost", "localhost.localdomain"}:
        return None

    if not re.fullmatch(r"[a-z0-9.-]+", candidate):
        return None

    if "." not in candidate or candidate.startswith(".") or candidate.endswith("."):
        return None

    return candidate


def get_email_domain(email: str | None) -> str | None:
    """Extract and normalize the domain part of an email address."""

    if not email or "@" not in email:
        return None

    _, domain = email.rsplit("@", 1)
    return normalize_domain(domain)


def is_free_email_domain(domain: str | None) -> bool:
    return bool(domain and domain.lower() in FREE_EMAIL_DOMAINS)


async def has_valid_mx_records(domain: str) -> tuple[bool, str | None]:
    """Check live MX records with a strict timeout."""

    resolver = dns.asyncresolver.Resolver()

    try:
        records = await resolver.resolve(
            domain,
            "MX",
            lifetime=3.0,
        )
        return bool(records), None

    except Exception as error:
        return False, f"MX lookup failed for {domain}: {error}"


def _hostname_resolves_to_public_ip(hostname: str) -> bool:
    """
    Prevent localhost/private-network requests before checking a website.
    This is important because the website URL comes from untrusted lead text.
    """

    try:
        addresses = socket.getaddrinfo(
            hostname,
            443,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror:
        return False

    resolved_ips = {address[4][0] for address in addresses}

    if not resolved_ips:
        return False

    try:
        return all(ipaddress.ip_address(ip).is_global for ip in resolved_ips)
    except ValueError:
        return False


async def is_safe_public_hostname(hostname: str) -> bool:
    """Reject localhost, private IPs, and domains resolving to private IPs."""

    normalized_domain = normalize_domain(hostname)

    if not normalized_domain:
        return False

    try:
        ip_address = ipaddress.ip_address(normalized_domain)
        return ip_address.is_global
    except ValueError:
        pass

    return await asyncio.to_thread(
        _hostname_resolves_to_public_ip,
        normalized_domain,
    )


def _extract_page_title(html: bytes) -> str | None:
    """Read a short, safe HTML fragment and return its title if available."""

    text = html[:200_000].decode("utf-8", errors="ignore")
    soup = BeautifulSoup(text, "html.parser")

    if not soup.title:
        return None

    title = soup.title.get_text(strip=True)
    return title[:500] if title else None


async def check_company_website(
    domain: str,
) -> tuple[bool, int | None, str | None, list[str]]:
    """
    Check whether a company website responds.

    Any HTTP response, including 301, 403, or 404, proves the website host
    is live. Connection/DNS/TLS/timeout failures mean it is not reachable.
    """

    errors: list[str] = []

    if not await is_safe_public_hostname(domain):
        return (
            False,
            None,
            None,
            [f"Website check blocked because {domain} is not a safe public host."],
        )

    timeout = httpx.Timeout(5.0)

    for scheme in ("https", "http"):
        url = f"{scheme}://{domain}"

        try:
            async with httpx.AsyncClient(
                timeout=timeout,
                follow_redirects=False,
                headers={"User-Agent": "LeadTriageBot/1.0"},
            ) as client:
                response = await client.get(url)

            content_type = response.headers.get("content-type", "").lower()
            title = None

            if "text/html" in content_type:
                title = _extract_page_title(response.content)

            return True, response.status_code, title, errors

        except httpx.HTTPError as error:
            errors.append(f"Website check failed for {url}: {error}")

    return False, None, None, errors


async def enrich_lead(extracted: ExtractedLead) -> EnrichmentResult:
    """
    Perform live email/domain and company-website enrichment.
    Enrichment failures are returned as data; they never crash the pipeline.
    """

    errors: list[str] = []

    email_domain = get_email_domain(extracted.email)
    domain_valid = False
    is_free_email = False

    if email_domain:
        is_free_email = is_free_email_domain(email_domain)

        domain_valid, mx_error = await has_valid_mx_records(email_domain)

        if mx_error:
            errors.append(mx_error)
    else:
        errors.append("No valid email domain was available for MX verification.")

    company_domain = normalize_domain(extracted.company_domain)

    # A non-free email domain is a reasonable fallback when company_domain
    # was not explicitly found in the text.
    website_domain = company_domain

    if not website_domain and email_domain and not is_free_email:
        website_domain = email_domain

    if website_domain:
        (
            website_live,
            website_status_code,
            website_title,
            website_errors,
        ) = await check_company_website(website_domain)

        errors.extend(website_errors)
    else:
        website_live = False
        website_status_code = None
        website_title = None
        errors.append("No company domain was available for website verification.")

    return EnrichmentResult(
        domain_valid=domain_valid,
        is_free_email=is_free_email,
        website_live=website_live,
        website_status_code=website_status_code,
        website_title=website_title,
        enrichment_errors=errors,
    )