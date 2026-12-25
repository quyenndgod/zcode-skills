---
name: description-program
description: Write a compact bug bounty program description for the AI/testing tool (Artex), keeping only testing-relevant information such as scope, out-of-scope, and access notes. Use when the user pastes bug bounty program content (scope, payout table, stats...) and asks for a description or condensed summary for a testing tool; strip overview, statistics, payout tables, and other info that does not support testing.
---

# Description Program

Turn bug bounty program content into a short, practical description for the AI/testing tool (Artex). The goal is that the tool can read it and know exactly what it may test, what to skip, and what technical hints exist for access — not a marketing summary of the program.

## Keep

- **In-scope assets**: wildcards and specific URLs, with access/enumeration notes from the source (documentation links, CLI commands, related features).
- **Max severity** per asset if the source provides it, because it shows where deeper testing is worth prioritizing.
- **Out-of-scope**, especially wildcard exclusions (e.g. `*.netlify.app` except the listed subdomains) — the part tools most often miss.
- **Status** (eligible / not eligible) only when it distinguishes which assets may be tested.
- **No bounty**: if the program has a no-bounty section (assets or finding types that are not rewarded), put all of it under `## Out-of-scope` — do not create a separate section, since it has no value for the tool.

## Drop

- Program overview/introduction, submission invitations, scope subscribe, share.
- Statistics: report count, resolved, median response/time to bounty, researcher count.
- Payout tables, money/credit amounts, security/product tracks, program timeline.
- Published disclosures, Hall of Fame, marketing notes, or historical info that does not help testing.
- Clauses banning **automatic scanners**, **automated tooling**, or **using AI** — drop only these clauses; keep all other restrictions.
- Administrative process: report format, report language, response times, disclosure policy, account/ID-check requirements.
- Still keep other technical limits and prohibitions if present in the source: rate limits, required headers (e.g. `X-Bug-Bounty`), bans on brute-force, DoS/DDoS, social engineering...

## Output format

Short Markdown, no filler:

```markdown
# <Program Name> — Program Description

## In-scope assets
| Asset | Notes |
|---|---|
| `asset` | access notes / max severity if available |

## Out-of-scope
- ...

## Notes
- (keep only technical notes that help testing, if any)
```

Writing rules:

- Keep domains, URLs, paths, CLI command names, and feature names exactly as they appear in the source.
- Do not invent assets, notes, endpoints, or severities that are not in the source. If the source is missing something, leave that part out rather than guessing.
- Group similar assets for compactness (wildcards in one group, URLs in a table) but never omit an in-scope asset.
- If an asset has multiple notes, keep only notes directly relevant to testing (how to enumerate, API docs, the feature it serves).

Complete output example: [references/example-netlify.md](references/example-netlify.md).
