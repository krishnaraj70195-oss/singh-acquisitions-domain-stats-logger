# Domain Stats Logger Skill

**Trigger:** `/domain-stats`

Complete domain performance workflow: stats collection, CSV report, analysis, and interactive tag management.

## Usage

```bash
# Get stats for one domain (last 2 days)
python3 domain_stats_logger.py singhacqs.com

# Get stats for one domain (custom date range)
python3 domain_stats_logger.py singhacqs.com 7

# Full workflow: all domains → CSV → report → tag management (INTERACTIVE)
python3 domain_stats_logger.py
```

## What It Does

### Single Domain Mode
1. Discovers mailboxes for a domain using `/accounts?search=domain`
2. Fetches analytics via `/accounts/analytics/daily`
3. Saves permanently to `domain_stats_history.json`
4. Aggregates sent, replies, bounced, opened, clicks per domain per day

### Full Workflow Mode (No Args)
1. **Discovers all domains** in workspace
2. **Fetches stats** for each (sent/replies/bounced/opened/clicks)
3. **Generates CSV** with performance ranking (domain_performance.csv)
4. **Analyzes** which domains are KEEP (≥1% reply rate) vs KILL (<1%)
5. **Asks interactively**:
   - Want to tag KILL domains?
   - Want to tag KEEP domains?
   - What tag names to use?
   - Remove other tags from these mailboxes?
6. **Creates/assigns tags** automatically via Instantly API
7. **Removes old tags** if requested

## Output

```
singhacqs.com (3 mailboxes)

2026-07-22: Sent 69 | Replies 0 | Rate 0.0% | Bounced 1
2026-07-21: Sent 68 | Replies 0 | Rate 0.0% | Bounced 3
2026-07-20: Sent 84 | Replies 0 | Rate 0.0% | Bounced 1
```

## Files

- `domain_stats_logger.py` - Main script
- `domain_stats_history.json` - Permanent history (auto-created)
- `mailboxes_cache.json` - Discovered mailboxes (auto-created)

## Requirements

- Instantly API token in `$token` variable
- `/accounts` endpoint with `search` parameter
- `/accounts/analytics/daily` endpoint

## How It Works

### Step 1: Discover Mailboxes
```python
GET /api/v2/accounts?search=singhacqs.com&limit=100
→ Filter by exact domain match (after @)
→ Returns: ["aman.s@singhacqs.com", "aman@singhacqs.com", "singh.a@singhacqs.com"]
```

### Step 2: Fetch Analytics
```python
GET /api/v2/accounts/analytics/daily
  ?emails=aman.s@singhacqs.com
  &emails=aman@singhacqs.com
  &emails=singh.a@singhacqs.com
  &start_date=2026-07-20
  &end_date=2026-07-22
→ Aggregate by date and domain
```

### Step 3: Save History
Append to JSON file (never overwrites):
```json
{
  "singhacqs.com": {
    "2026-07-22": {
      "sent": 69,
      "replies": 0,
      "bounced": 1,
      "opened": 0,
      "clicks": 0,
      "mailbox_count": 3
    }
  }
}
```

## Cron Schedule

```bash
# Daily at 9 AM
0 9 * * * cd ~/.claude/skills/domain-stats-logger && python3 domain_stats_logger.py besinghacqs.com >> domain_stats.log 2>&1
```

## Key Insights

- **Exact domain matching required** (substring search would match getsinghacqs.com, newsinghacqs.com, etc.)
- **24-48 hour API retention** for analytics (older data must be pre-logged)
- **Rate limiting** on full workspace scans (use single domain mode for speed)
- **Permanent history** allows tracking trends over time

## Common Use Cases

1. **Monitor domain health** - Track reply rates per domain
2. **Identify underperformers** - 0% reply domains to pause/rotate
3. **Historical trends** - See domain performance over weeks/months
4. **Debug sending issues** - Compare bounce rates across domains
