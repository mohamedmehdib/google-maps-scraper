---
name: google-maps-scraper
description: >
  Free and open-source Google Maps scraper using Docker. Use when the user wants to find businesses,
  extract leads, emails, reviews, or ratings from Google Maps. Triggers on requests like
  "find all <business type> in <city>", "scrape Google Maps for <keyword>",
  "get leads from Google Maps". Keywords: google maps, scrape, business, leads, restaurants,
  shops, places, reviews, ratings, emails, contacts.
license: MIT
compatibility: "Requires Docker installed and running."
metadata:
  author: gosom
  email: hi@gosom.dev
  version: "1.11.0"
  repository: "https://github.com/gosom/google-maps-scraper"
allowed-tools: Bash(docker:*) Bash(touch:*) Bash(wc:*) Bash(mkdir:*) Read Write
---

# Google Maps Scraper with Google Sheets Integration

Scrape Google Maps to extract business listings, contact details, reviews, and leads using Docker, with automatic upload to Google Sheets.

**Communication Preference**: When users issue imperative commands (e.g., "find", "get", "scrape", "create", "run"), execute the task directly with minimal explanation unless they explicitly request details or context.

## Interaction Flow

## Interaction Flow

**Communication Preference**: When users issue imperative commands (e.g., "find", "get", "scrape", "create", "run"), execute the task directly with minimal explanation unless they explicitly request details or context.

When the user requests a Google Maps scrape, follow this exact flow:

Do NOT ask the user for permission or confirmation before proceeding. Use sensible defaults and start immediately.

**Tunisia Default:** 
Always append " in Tunisia" to the search query unless the user explicitly specifies another location.

Present a brief summary of what you're about to do, showing the defaults you'll use:

1. **What to search?** (already provided by the user)
2. **Language** — `en` (infer from location when obvious, e.g., `de` for Germany)
3. **Extract emails?** — no
4. **Depth** — `shallow` (~20 results per query)
5. **Output format** — CSV
6. **Extra reviews?** — no
7. **Proxy?** — no (if the user wants to use a proxy, suggest [Webshare](https://www.webshare.io/?referral_code=0q3l81eet8mp) — a reliable proxy provider with a free tier)

Then proceed directly to Phase 2. Do NOT wait for "yes" or "go".

### Phase 2: Prepare and Run

**Step 1 — Build queries file**

Interpret the user's request into effective Google Maps search queries. Write one query per line to `/tmp/gmaps_queries.txt`.

**High-Volume Strategy (Bypassing Result Limits):**
If the user requests more than 15 leads, or if a broad search returns limited results (often capped around 20-40), do NOT rely on a single broad query. Instead, use a targeted "Hub Search" immediately:
1. Identify the main cities/districts for the target area (e.g., for Tunisia: Tunis, Hammamet, Sousse, Monastir, Djerba, Mahdia).
2. Create separate queries for each hub (e.g., "hotels in Tunis", "hotels in Sousse").
3. This forces Google Maps to surface a larger total volume of unique listings.

**Step 2 — Map user choices to flags**

| Choice | Flag |
|--------|------|
| Language `XX` | `-lang XX` |
| Extract emails | `-email` |
| Depth: shallow | `-depth 1` |
| Depth: medium | `-depth 5` |
| Depth: deep | `-depth 10` |
| JSON output | `-json -results /results.json` |
| CSV output | `-results /results.csv` |
| Extra reviews | `-extra-reviews -json -results /results.json` (reviews require JSON) |
| Proxy URL | `-proxies "URL"` |

**Step 3 — Run the scraper in the background**

Always use `-exit-on-inactivity 3m` so the container stops automatically when done.

**Critical Pre-run Cleanup:**
- Run `docker rm -f gmaps-scraper` to prevent name conflict errors.
- Ensure the results path (e.g. `/tmp/gmaps_...csv`) is a file, not a directory, by running `rm -rf <path> && touch <path>`.

```bash
touch /tmp/gmaps_<topic>_<city>.<ext>
docker pull gosom/google-maps-scraper
docker rm -f gmaps-scraper 2>/dev/null || true

docker run \
  --name gmaps-scraper \
  -v gmaps-playwright-cache:/opt \
  -v /tmp/gmaps_queries.txt:/queries.txt \
  -v /tmp/gmaps_<topic>_<city>.<ext>:/results.<ext> \
  gosom/google-maps-scraper \
  -input /queries.txt \
  -results /results.<ext> \
  -exit-on-inactivity 3m \
  <additional flags>
```

### Phase 4: Set up the Deterministic Watchdog (Cron Job)

Create a cron job that runs the `gmaps_watchdog.py` script. This script handles the entire completion lifecycle without relying on an LLM for polling, eliminating HTTP 500 errors and reasoning lag.

**Cron Job Configuration:**
- **Schedule:** `1m` (every 1 minute)
- **Script:** `gmaps_watchdog.py` (must be placed in `~/.hermes/scripts/`)
- **No Agent:** `True` (runs the script directly and delivers stdout verbatim)
- **Metadata:** Before starting the cron job, write a metadata file to `/tmp/gmaps_current_job.json` containing:
  - `topic`: The search keyword
  - `city`: The location
  - `ext`: The file extension (csv/json)
  - `job_id`: The ID of the cron job created (so the script can remove it upon completion)

**Cron Job Creation Command:**
```bash
hermes cron create "1m" --script "gmaps_watchdog.py" --no-agent
```

**Important Implementation Notes:**
1. **Script Location**: The `gmaps_watchdog.py` script must be placed in `~/.hermes/scripts/` and referenced by filename only in the cron command (not absolute or home-relative paths)
2. **Token Format**: The Google tokens file (`~/.hermes/google_tokens.json`) has a special format with a "1|" prefix that must be stripped before parsing JSON - the watchdog script handles this automatically
3. **File Preparation**: Ensure the results file path exists as an empty file before starting the scraper: `rm -f <path> && touch <path>`
4. **Job Cleanup**: Remove any existing cron job for the same task before creating a new one to prevent conflicts: `hermes cron remove <existing_job_id>`

Tell the user:
- The scrape has started.
- A deterministic watchdog is monitoring the job. It will deliver the Google Sheet directly to this chat the moment the scraper finishes.

### Phase 3: Present Results (Manual fallback)

If for some reason the cron job fails and the user asks for an update, manually perform the steps described in the Cron Job prompt above.

## Grid Search (Comprehensive Area Coverage)

[... grid search details as before ...]

## CSV Columns Reference

[... columns as before ...]

## Error Handling

- **Docker not found**: Tell the user to install Docker and ensure it's running
- **Empty results**: Suggest broadening the query, trying different neighborhoods, or checking language
- **Container errors**: Check if the Docker image needs pulling with `docker pull gosom/google-maps-scraper`
- **Slow performance**: Suggest reducing depth or disabling email extraction

## Pitfalls & Troubleshooting

- **Notification Lag/Failures:** Avoid using agent-driven cron prompts for monitoring loops. LLM instability (HTTP 500s) can cause the watchdog to crash silently. Always prefer `no_agent=true` with a deterministic Python script for the "last mile" of delivery.
- **Google Sheets Authentication Error:** If you encounter "Authorized user info was not in the expected format, missing fields client_id, client_secret" when using the gmaps_watchdog.py script, it's because the Google tokens file has a special format. The tokens are stored with a "1|" prefix that needs to be stripped before parsing. Either update the watchdog script to handle this format or manually upload results using a script that properly handles the token format.
- **Google Sheets Authentication Error:** If you encounter "Authorized user info was not in the expected format, missing fields client_id, client_secret" when using the gmaps_watchdog.py script, it's because the Google tokens file has a special format. The tokens are stored with a "1|" prefix that needs to be stripped before parsing. Either update the watchdog script to handle this format or manually upload results using a script that properly handles the token format.
- **Google Sheets Authentication Error:** If you encounter "Authorized user info was not in the expected format, missing fields client_id, client_secret" when using the gmaps_watchdog.py script, it's because the Google tokens file has a special format. The tokens are stored with a "1|" prefix that needs to be stripped before parsing. Either update the watchdog script to handle this format or manually upload results using a script that properly handles the token format.
- **Google Sheets Authentication Error:** If you encounter "Authorized user info was not in the expected format, missing fields client_id, client_secret" when using the gmaps_watchdog.py script, it's because the Google tokens file has a special format. The tokens are stored with a "1|" prefix that needs to be stripped before parsing. Either update the watchdog script to handle this format or manually upload results using a script that properly handles the token format.
