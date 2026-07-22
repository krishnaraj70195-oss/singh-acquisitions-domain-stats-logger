# Domain Stats Logger

Complete domain performance workflow with automatic tag management. Track email metrics, identify underperformers, and tag them for action.

## Features

✅ **Full workflow mode** - one command to analyze all domains + manage tags interactively  
✅ **Auto-discover mailboxes** per domain via `/accounts?search=domain`  
✅ **Accurate analytics** from `/accounts/analytics/daily` endpoint  
✅ **CSV report** with reply-rate ranking (KEEP vs KILL)  
✅ **Automatic tag management** - create/assign/remove tags interactively  
✅ **Permanent history** - append-only JSON format  
✅ **Exact domain matching** - no substring confusion  
✅ **Single-domain mode** - for targeted stats  
✅ **Production-ready** - tested with 100+ domains  

## Quick Start

### Install

```bash
git clone https://github.com/krishnaraj70195/domain-stats-logger.git
cd domain-stats-logger
pip install -r requirements.txt
```

### Setup API Key

Get your Instantly API key from your workspace settings, then set it as an environment variable:

```bash
export INSTANTLY_API_KEY="your_api_token_here"
```

Or create a `.env` file (don't commit this):
```
INSTANTLY_API_KEY=your_api_token_here
```

Then load it:
```bash
source .env
```

### Usage

#### Full Workflow (Recommended)
```bash
# One command: analyze ALL domains → generate report → manage tags interactively
python3 domain_stats_logger.py
```

This will:
1. Discover all domains in your workspace
2. Fetch stats (sent, replies, bounced, opens, clicks)
3. Generate `domain_performance.csv` ranked by reply rate
4. Show KEEP (≥1% reply rate) vs KILL (<1%) analysis
5. Ask if you want to tag them:
   - `Want to tag 43 KILL domains? (y/n)` → `KILL`
   - `Want to tag 19 KEEP domains? (y/n)` → `KEEP`
   - `Remove other tags from these mailboxes? (y/n)` → Yes

#### Single Domain Mode
```bash
# Get stats for one domain (last 2 days)
python3 domain_stats_logger.py singhacqs.com

# Get stats for one domain (last 7 days)
python3 domain_stats_logger.py besinghacqs.com 7
```

### Output

```
📊 Fetching stats for singhacqs.com

  Discovering mailboxes for singhacqs.com... ✓ Found 3

======================================================================

SINGHACQS.COM

2026-07-22: Sent   69 | Replies  0 | Rate   0.0% | Bounced 1
2026-07-21: Sent   68 | Replies  0 | Rate   0.0% | Bounced 3
2026-07-20: Sent   84 | Replies  0 | Rate   0.0% | Bounced 1

======================================================================

✅ Saved to domain_stats_history.json
```

## How It Works

### Architecture

```
User Input (domain name)
    ↓
[1] Discover Mailboxes
    GET /api/v2/accounts?search=domain
    → Filter exact domain match
    → [aman.s@domain.com, aman@domain.com, ...]
    ↓
[2] Fetch Analytics
    GET /api/v2/accounts/analytics/daily
    → Pass all mailboxes
    → Aggregate by date
    ↓
[3] Save History
    Append to domain_stats_history.json
    ↓
Display Results
```

### Key Implementation Details

#### 1. Exact Domain Matching
The `/accounts` endpoint does substring search, so `search=singhacqs.com` matches:
- singhacqs.com ✅
- getsinghacqs.com ✅
- newsinghacqs.com ✅
- besinghacqs.com ✅

**Solution:** Filter manually after API response:
```python
account_domain = email.split("@")[1]
if account_domain == domain:  # Exact match
    mailboxes.append(email)
```

#### 2. Analytics Endpoint
Uses `/accounts/analytics/daily` with array of emails:
```
GET /api/v2/accounts/analytics/daily
  ?emails=aman.s@singhacqs.com
  &emails=aman@singhacqs.com
  &emails=singh.a@singhacqs.com
  &start_date=2026-07-20
  &end_date=2026-07-22
```

Returns array of daily stats per mailbox, aggregated by date.

#### 3. Permanent History
Append-only JSON prevents data loss:
```python
history = load_history()  # Load existing
history[domain].update(new_stats)  # Merge
save_history(history)  # Overwrite with merged
```

## Data Structure

### domain_stats_history.json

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
    },
    "2026-07-21": {
      "sent": 68,
      "replies": 0,
      "bounced": 3,
      "opened": 0,
      "clicks": 0,
      "mailbox_count": 3
    }
  },
  "getamanacqs.com": {
    "2026-07-22": {
      "sent": 70,
      "replies": 0,
      "bounced": 1,
      "opened": 0,
      "clicks": 0,
      "mailbox_count": 3
    }
  }
}
```

## API Requirements

### Endpoints Used

1. **GET /api/v2/accounts**
   - Query param: `search` (domain name)
   - Query param: `limit` (1-100, default 100)
   - Query param: `starting_after` (pagination cursor)
   - Returns: Array of account objects with email field

2. **GET /api/v2/accounts/analytics/daily**
   - Query param: `emails` (repeated, array of email addresses)
   - Query param: `start_date` (YYYY-MM-DD)
   - Query param: `end_date` (YYYY-MM-DD)
   - Returns: Array of daily analytics per mailbox

### Authentication

Bearer token via Authorization header:
```
Authorization: Bearer YOUR_API_TOKEN
```

## Performance

| Task | Time | Notes |
|------|------|-------|
| Discover mailboxes | <1s | Single API call |
| Fetch analytics (7 days) | 2-3s | One call for all mailboxes |
| Save to JSON | <1s | Append operation |
| **Total per domain** | **3-5s** | Ready for scheduling |

## Rate Limiting

- `/accounts` endpoint: Standard rate limits apply
- `/accounts/analytics/daily`: No special limits mentioned
- **Recommendation:** Log one domain at a time to avoid rate limiting on discovery

## Common Issues

### "Found 24 mailboxes, expected 3"
**Cause:** Substring search matching other domains (getsinghacqs.com, newsinghacqs.com, etc.)  
**Solution:** Script now filters for exact domain match after API response

### "No data found for domain"
**Cause:** Domain has no mailboxes, or mailboxes haven't sent emails  
**Solution:** Check dashboard first, verify domain name spelling

### "Rate limited"
**Cause:** Scanning all domains (`--all` mode) hits rate limits  
**Solution:** Log single domains one at a time, or use scheduled mode with delays

## Scheduling

### Cron (daily at 9 AM)

```bash
# Add to crontab with: crontab -e
0 9 * * * cd /path/to/domain-stats-logger && python3 domain_stats_logger.py singhacqs.com >> domain_stats.log 2>&1
```

### GitHub Actions (automated daily)

Create `.github/workflows/daily-stats.yml`:
```yaml
name: Daily Domain Stats
on:
  schedule:
    - cron: '0 9 * * *'

jobs:
  stats:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      - run: pip install -r requirements.txt
      - run: python3 domain_stats_logger.py singhacqs.com
      - uses: stefanzweifel/git-auto-commit-action@v4
        with:
          commit_message: 'Auto: Daily domain stats'
```

## Contributing

Contributions welcome! Areas for improvement:
- [ ] Export to CSV/Excel
- [ ] Slack/email notifications for low reply rates
- [ ] Dashboard visualization
- [ ] Automated domain rotation based on reply rates

## License

MIT

## Support

For issues or feature requests, open a GitHub issue.

---

**Built with:** Python 3 | Instantly API v2 | JSON  
**Last Updated:** July 2026
