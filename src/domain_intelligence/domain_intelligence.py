
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import dns.resolver
import requests

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CACHE_FILE = PROJECT_ROOT / "dataset" / "processed" / "domain_intelligence_cache.json"

# Cache validity: 7 days
CACHE_TTL = 7 * 24 * 60 * 60

# DNS settings
DNS_TIMEOUT = 5

# RDAP settings
RDAP_TIMEOUT = 10
RDAP_BOOTSTRAP = "https://data.iana.org/rdap/dns.json"


def load_cache():
    """Load previously saved domain intelligence results."""
    if CACHE_FILE.exists():
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as file:
                return json.load(file)
        except (json.JSONDecodeError, OSError):
            return {}

    return {}


def save_cache(cache):
    """Save domain intelligence results to JSON."""
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(CACHE_FILE, "w", encoding="utf-8") as file:
        json.dump(cache, file, indent=4)


def get_dns_records(domain):
    """Collect basic public DNS records.

    Compatible with both dnspython ≥2.0 (resolver.resolve) and
    older versions that only have resolver.query.
    """
    records = {}

    # Prefer the modern API; fall back to the legacy one.
    if hasattr(dns.resolver, "resolve"):
        _query = dns.resolver.resolve
    else:
        _query = dns.resolver.query

    for record_type in ["A", "MX", "NS", "TXT"]:
        try:
            answers = _query(domain, record_type, lifetime=DNS_TIMEOUT)
            records[record_type] = [str(answer) for answer in answers]

        except Exception as error:
            records[record_type] = {
                "status": "unavailable",
                "reason": str(error)[:200]
            }

    return records


def get_rdap_server(domain):
    """Find the RDAP server for a domain's top-level domain."""
    tld = domain.rsplit(".", 1)[-1].lower()

    try:
        response = requests.get(
            RDAP_BOOTSTRAP,
            timeout=RDAP_TIMEOUT
        )
        response.raise_for_status()

        bootstrap = response.json()

        for service in bootstrap.get("services", []):
            tlds, servers = service

            if tld in [item.lower() for item in tlds]:
                return servers[0]

    except requests.RequestException:
        return None
    except (ValueError, KeyError, TypeError):
        return None

    return None


def get_registration_date(domain):
    """Retrieve the registration event date using RDAP."""
    server = get_rdap_server(domain)

    if not server:
        return {
            "status": "unavailable",
            "registration_date": None
        }

    url = f"{server.rstrip('/')}/domain/{domain}"

    try:
        response = requests.get(url, timeout=RDAP_TIMEOUT)

        if response.status_code == 404:
            return {
                "status": "not_found",
                "registration_date": None
            }

        response.raise_for_status()
        data = response.json()

        registration_date = None

        for event in data.get("events", []):
            if event.get("eventAction", "").lower() == "registration":
                registration_date = event.get("eventDate")
                break

        if not registration_date:
            return {
                "status": "not_provided",
                "registration_date": None
            }

        return {
            "status": "available",
            "registration_date": registration_date
        }

    except requests.RequestException as error:
        return {
            "status": "unavailable",
            "registration_date": None,
            "reason": str(error)[:200]
        }
    except (ValueError, TypeError):
        return {
            "status": "unavailable",
            "registration_date": None
        }


def calculate_domain_age(registration_date):
    """Calculate domain age in days when a valid date is available."""
    if not registration_date:
        return None

    try:
        registered = datetime.fromisoformat(
            registration_date.replace("Z", "+00:00")
        )

        if registered.tzinfo is None:
            registered = registered.replace(tzinfo=timezone.utc)

        age = datetime.now(timezone.utc) - registered

        return max(0, age.days)

    except (ValueError, TypeError):
        return None


def analyze_domain(domain, cache):
    """Run DNS and RDAP checks, using cached results when available."""
    now = time.time()
    cached = cache.get(domain)

    if cached and now - cached.get("cached_at", 0) < CACHE_TTL:
        result = cached["result"]
        result["cache_status"] = "HIT"
        return result

    print(f"Checking domain: {domain}")

    dns_data = get_dns_records(domain)
    rdap_data = get_registration_date(domain)

    registration_date = rdap_data.get("registration_date")

    result = {
        "domain": domain,
        "dns": dns_data,
        "rdap": rdap_data,
        "domain_age_days": calculate_domain_age(registration_date),
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "cache_status": "MISS"
    }

    cache[domain] = {
        "cached_at": now,
        "result": result
    }

    return result


def main():
    input_file = (
        PROJECT_ROOT
        / "dataset"
        / "processed"
        / "authenticated_emails.json"
    )

    output_file = (
        PROJECT_ROOT
        / "dataset"
        / "processed"
        / "domain_intelligence_results.json"
    )

    with open(input_file, "r", encoding="utf-8") as file:
        emails = json.load(file)

    records = emails if isinstance(emails, list) else emails.values()

    domains = sorted({
        record.get("authentication", {}).get("authenticated_domain")
        for record in records
        if record.get("authentication", {}).get("authenticated_domain")
    })

    cache = load_cache()
    results = []

    print(f"Unique domains found: {len(domains)}")
    print("-" * 50)

    for domain in domains:
        try:
            results.append(analyze_domain(domain, cache))
        except Exception as error:
            results.append({
                "domain": domain,
                "status": "error",
                "reason": str(error)[:200]
            })

    save_cache(cache)

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4)

    print("\nF5 DOMAIN INTELLIGENCE SUMMARY")
    print("-" * 50)

    for result in results:
        print(f"\nDomain: {result['domain']}")
        print(f"Cache: {result.get('cache_status', 'ERROR')}")
        print(f"Domain age: {result.get('domain_age_days')} days")
        print(f"RDAP status: {result.get('rdap', {}).get('status', 'ERROR')}")

    print("\nResults saved to:", output_file)
    print("Cache saved to:", CACHE_FILE)


if __name__ == "__main__":
    main()
