#!/usr/bin/env python3
"""
Domain Stats Logger v3 - Full workflow with tag management
Discovers all domains, generates stats/CSV, and manages tags interactively
"""

import requests
import json
import os
import csv
import sys
from datetime import datetime, timedelta
from collections import defaultdict

token = os.getenv("INSTANTLY_API_KEY")
if not token:
    print("❌ Error: INSTANTLY_API_KEY environment variable not set")
    print("Set your API key with: export INSTANTLY_API_KEY='your_token_here'")
    sys.exit(1)

HEADERS = {"Authorization": f"Bearer {token}"}

STATS_FILE = "domain_stats_history.json"
MAILBOXES_CACHE = "mailboxes_cache.json"
PERFORMANCE_CSV = "domain_performance.csv"

def discover_mailboxes_for_domain(domain, max_pages=10):
    """
    Discover all mailboxes for a domain using /accounts endpoint with search filter
    Returns list of email addresses
    """
    mailboxes = []
    starting_after = None
    page = 1

    print(f"  Discovering mailboxes for {domain}...", end=" ", flush=True)

    while page <= max_pages:
        params = {
            "search": domain,
            "limit": 100
        }
        if starting_after:
            params["starting_after"] = starting_after

        resp = requests.get(
            "https://api.instantly.ai/api/v2/accounts",
            headers=HEADERS,
            params=params,
            timeout=10
        )

        if resp.status_code == 429:
            print("(rate limited)")
            break

        if resp.status_code != 200:
            print(f"(error {resp.status_code})")
            break

        data = resp.json()
        items = data.get("items", [])

        if not items:
            break

        for account in items:
            email = account.get("email")
            # Exact domain match only (after @)
            if email and "@" in email:
                account_domain = email.split("@")[1]
                if account_domain == domain:
                    mailboxes.append(email)

        if len(items) < 100:
            break

        starting_after = data.get("next_starting_after")
        if not starting_after:
            break

        page += 1

    print(f"✓ Found {len(mailboxes)}")
    return mailboxes

def discover_all_domains():
    """
    Discover all domains in workspace by scanning /emails
    Returns dict of domain -> [mailboxes]
    """
    domains = defaultdict(set)
    starting_after = None
    page = 1

    print("📧 Discovering all domains in workspace...\n")

    while page <= 50:
        resp = requests.get(
            "https://api.instantly.ai/api/v2/emails",
            headers=HEADERS,
            params={"limit": 100, "starting_after": starting_after} if starting_after else {"limit": 100},
            timeout=10
        )

        if resp.status_code == 429:
            print(f"[Page {page}] Rate limited, stopping")
            break

        if resp.status_code != 200:
            break

        data = resp.json()
        items = data.get("items", [])

        if not items:
            break

        for email in items:
            eaccount = email.get("eaccount", "")
            if "@" in eaccount:
                domain = eaccount.split("@")[1]
                domains[domain].add(eaccount)

        print(f"[Page {page}] ✓ Found {len(domains)} domains so far")

        if len(items) < 100:
            break

        starting_after = data.get("next_starting_after")
        if not starting_after:
            break

        page += 1

    # Convert sets to lists
    result = {domain: sorted(list(mailboxes)) for domain, mailboxes in domains.items()}

    print(f"\n✅ Discovered {len(result)} domains\n")
    return result

def get_domain_stats(domain, mailboxes, start_date, end_date):
    """
    Fetch stats for domain using /accounts/analytics/daily
    Returns dict with date -> stats
    """
    if not mailboxes:
        return {}

    # Build email params
    email_params = [(f"emails", email) for email in mailboxes]

    resp = requests.get(
        "https://api.instantly.ai/api/v2/accounts/analytics/daily",
        headers=HEADERS,
        params=email_params + [("start_date", start_date), ("end_date", end_date)],
        timeout=15
    )

    if resp.status_code != 200:
        print(f"  ❌ Error {resp.status_code}")
        return {}

    data = resp.json()

    # Aggregate by date
    by_date = defaultdict(lambda: {
        "sent": 0,
        "replies": 0,
        "bounced": 0,
        "opened": 0,
        "clicks": 0,
        "mailbox_count": len(mailboxes)
    })

    for record in data:
        date = record.get("date")
        by_date[date]["sent"] += record.get("sent", 0)
        by_date[date]["replies"] += record.get("replies", 0)
        by_date[date]["bounced"] += record.get("bounced", 0)
        by_date[date]["opened"] += record.get("opened", 0)
        by_date[date]["clicks"] += record.get("clicks", 0)

    return dict(by_date)

def load_history():
    """Load existing stats"""
    if not os.path.exists(STATS_FILE):
        return {}

    try:
        with open(STATS_FILE, "r") as f:
            return json.load(f)
    except:
        return {}

def save_history(data):
    """Save stats to file"""
    with open(STATS_FILE, "w") as f:
        json.dump(data, f, indent=2)

def save_mailboxes_cache(data):
    """Save mailboxes cache"""
    with open(MAILBOXES_CACHE, "w") as f:
        json.dump(data, f, indent=2)

def log_all_domains(days=2):
    """
    Log stats for all domains
    """
    today = datetime.now().strftime("%Y-%m-%d")
    start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

    print(f"📊 Logging domain stats for {days} days ({start_date} to {today})\n")
    print(f"{'='*70}\n")

    # Discover all domains and mailboxes
    domain_mailboxes = discover_all_domains()

    # Load existing history
    history = load_history()

    # Fetch stats for each domain
    results = {}
    for idx, (domain, mailboxes) in enumerate(sorted(domain_mailboxes.items()), 1):
        print(f"[{idx}/{len(domain_mailboxes)}] {domain} ({len(mailboxes)} mailboxes)")

        stats = get_domain_stats(domain, mailboxes, start_date, today)

        if stats:
            results[domain] = stats

            # Display stats
            for date in sorted(stats.keys(), reverse=True):
                s = stats[date]
                rate = (s["replies"] / s["sent"] * 100) if s["sent"] > 0 else 0
                print(f"  {date}: {s['sent']:>4} sent | {s['replies']:>2} replies | {rate:>5.1f}% | {s['bounced']} bounced")

        print()

    # Merge with history
    for domain, stats in results.items():
        if domain not in history:
            history[domain] = {}
        history[domain].update(stats)

    # Save
    save_history(history)
    save_mailboxes_cache(domain_mailboxes)

    print(f"{'='*70}")
    print(f"\n✅ Saved to {STATS_FILE}")
    print(f"✅ Mailboxes cached in {MAILBOXES_CACHE}")

    return history, domain_mailboxes

def log_single_domain(domain, days=2):
    """
    Log stats for a single domain
    """
    print(f"\n📊 Fetching stats for {domain}\n")

    today = datetime.now().strftime("%Y-%m-%d")
    start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

    # Discover mailboxes
    mailboxes = discover_mailboxes_for_domain(domain)

    if not mailboxes:
        print(f"❌ No mailboxes found for {domain}")
        return None

    # Get stats
    stats = get_domain_stats(domain, mailboxes, start_date, today)

    if not stats:
        print(f"❌ No stats found")
        return None

    # Load and update history
    history = load_history()
    if domain not in history:
        history[domain] = {}
    history[domain].update(stats)
    save_history(history)

    # Display
    print(f"\n{'='*70}\n")
    print(f"{domain.upper()}\n")

    for date in sorted(stats.keys(), reverse=True):
        s = stats[date]
        rate = (s["replies"] / s["sent"] * 100) if s["sent"] > 0 else 0
        print(f"{date}: Sent {s['sent']:>4} | Replies {s['replies']:>2} | Rate {rate:>5.1f}% | Bounced {s['bounced']}")

    print(f"\n{'='*70}\n")

    return stats

def get_all_tags():
    """Get all custom tags"""
    resp = requests.get(
        "https://api.instantly.ai/api/v2/custom-tags",
        headers=HEADERS
    )
    if resp.status_code == 200:
        return resp.json().get("items", [])
    return []

def create_tag_if_needed(label):
    """Create tag if it doesn't exist, return tag ID"""
    tags = get_all_tags()
    for tag in tags:
        if tag.get("label") == label:
            return tag["id"]

    resp = requests.post(
        "https://api.instantly.ai/api/v2/custom-tags",
        headers=HEADERS,
        json={"label": label}
    )
    if resp.status_code in [200, 201]:
        return resp.json().get("id")
    return None

def toggle_tag_on_mailboxes(tag_id, mailboxes, assign=True):
    """Add or remove tag from mailboxes"""
    resp = requests.post(
        "https://api.instantly.ai/api/v2/custom-tags/toggle-resource",
        headers=HEADERS,
        json={
            "tag_ids": [tag_id],
            "resource_type": 1,
            "resource_ids": mailboxes,
            "assign": assign,
            "selected_all": False
        }
    )
    return resp.status_code < 400

def remove_non_target_tags_from_mailboxes(mailboxes, keep_tag_labels):
    """Remove all tags except those in keep_tag_labels"""
    all_tags = get_all_tags()
    keep_tag_ids = [t["id"] for t in all_tags if t["label"] in keep_tag_labels]

    for tag in all_tags:
        if tag["id"] not in keep_tag_ids:
            toggle_tag_on_mailboxes(tag["id"], mailboxes, assign=False)

def get_mailboxes_for_domains(domains):
    """Get all mailboxes for a list of domains"""
    mailboxes = []
    for domain in domains:
        resp = requests.get(
            "https://api.instantly.ai/api/v2/accounts",
            headers=HEADERS,
            params={"search": domain, "limit": 100}
        )
        if resp.status_code == 200:
            for account in resp.json().get("items", []):
                email = account.get("email")
                if email and "@" in email:
                    account_domain = email.split("@")[1]
                    if account_domain == domain:
                        mailboxes.append(email)
    return mailboxes

def generate_performance_csv(history):
    """Generate CSV with domain performance analysis"""
    performance = []
    for domain, dates in sorted(history.items()):
        total_sent = 0
        total_replies = 0
        total_bounced = 0

        for date, stats in dates.items():
            total_sent += stats.get("sent", 0)
            total_replies += stats.get("replies", 0)
            total_bounced += stats.get("bounced", 0)

        reply_rate = (total_replies / total_sent * 100) if total_sent > 0 else 0
        status = "KEEP" if reply_rate >= 1 else "KILL"
        perf = "GOOD" if reply_rate >= 1 else ("WEAK" if reply_rate > 0 else "DEAD")

        performance.append({
            "domain": domain,
            "sent": total_sent,
            "replies": total_replies,
            "bounced": total_bounced,
            "reply_rate_%": round(reply_rate, 2),
            "status": status,
            "performance": perf
        })

    # Write CSV
    with open(PERFORMANCE_CSV, "w") as f:
        writer = csv.DictWriter(f, fieldnames=["domain", "sent", "replies", "bounced", "reply_rate_%", "status", "performance"])
        writer.writeheader()
        writer.writerows(sorted(performance, key=lambda x: x["reply_rate_%"], reverse=True))

    return performance

def manage_tags_interactive(performance_data):
    """Interactive tag management after domain analysis"""
    kill_domains = [d["domain"] for d in performance_data if d["status"] == "KILL"]
    keep_domains = [d["domain"] for d in performance_data if d["status"] == "KEEP"]

    print(f"\n{'='*70}")
    print(f"\n📊 DOMAIN PERFORMANCE SUMMARY\n")
    print(f"KEEPERS ({len(keep_domains)} domains, {sum(d['sent'] for d in performance_data if d['status'] == 'KEEP'):.0f} sent):")
    print(f"  Avg reply rate: {sum(d['reply_rate_%'] for d in performance_data if d['status'] == 'KEEP') / len(keep_domains) if keep_domains else 0:.2f}%\n")

    print(f"TO KILL ({len(kill_domains)} domains, {sum(d['sent'] for d in performance_data if d['status'] == 'KILL'):.0f} sent):")
    print(f"  Avg reply rate: {sum(d['reply_rate_%'] for d in performance_data if d['status'] == 'KILL') / len(kill_domains) if kill_domains else 0:.2f}%\n")

    # Ask about tag management
    choice = input("Want to manage tags? (y/n): ").strip().lower()
    if choice != 'y':
        return

    print("\n📌 TAG MANAGEMENT\n")

    # Manage KILL domains
    if kill_domains:
        choice = input(f"Tag {len(kill_domains)} KILL domains? (y/n): ").strip().lower()
        if choice == 'y':
            tag_name = input("Tag name (default: KILL): ").strip() or "KILL"

            kill_mailboxes = get_mailboxes_for_domains(kill_domains)
            print(f"\n  Discovered {len(kill_mailboxes)} mailboxes")

            # Create tag
            tag_id = create_tag_if_needed(tag_name)
            print(f"  Using tag: {tag_name}")

            # Assign
            toggle_tag_on_mailboxes(tag_id, kill_mailboxes, assign=True)
            print(f"  ✅ Assigned {tag_name} to {len(kill_mailboxes)} mailboxes")

            # Remove other tags?
            remove_choice = input("  Remove other tags from these mailboxes? (y/n): ").strip().lower()
            if remove_choice == 'y':
                remove_non_target_tags_from_mailboxes(kill_mailboxes, [tag_name])
                print(f"  ✅ Removed other tags")

    # Manage KEEP domains
    if keep_domains:
        choice = input(f"\nTag {len(keep_domains)} KEEP domains? (y/n): ").strip().lower()
        if choice == 'y':
            tag_name = input("Tag name (default: KEEP): ").strip() or "KEEP"

            keep_mailboxes = get_mailboxes_for_domains(keep_domains)
            print(f"\n  Discovered {len(keep_mailboxes)} mailboxes")

            # Create tag
            tag_id = create_tag_if_needed(tag_name)
            print(f"  Using tag: {tag_name}")

            # Assign
            toggle_tag_on_mailboxes(tag_id, keep_mailboxes, assign=True)
            print(f"  ✅ Assigned {tag_name} to {len(keep_mailboxes)} mailboxes")

    print(f"\n{'='*70}\n")

if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        # Log specific domain
        domain = sys.argv[1]
        days = int(sys.argv[2]) if len(sys.argv) > 2 else 2
        log_single_domain(domain, days)
    else:
        # Full workflow: log all domains, generate CSV, manage tags
        history, domain_mailboxes = log_all_domains(days=2)

        # Generate performance CSV
        print("\n📊 Generating performance report...")
        performance = generate_performance_csv(history)
        print(f"✅ Saved to {PERFORMANCE_CSV}\n")

        # Interactive tag management
        manage_tags_interactive(performance)
