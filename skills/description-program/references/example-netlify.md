# Netlify Bug Bounty — Program Description

## In-scope assets

Wildcard (max severity: critical):

- `*.infra-prod.nsvcs.net`
- `*.ops.netlify.com`
- `*.services-prod.nsvcs.net`
- `*.services.netlify.com`

URL:

| Asset | Max severity | Notes |
|---|---|---|
| `api.netlify.com` | critical | API; list endpoints with `netlify api --list` after installing the CLI (https://docs.netlify.com/cli/get-started/), see also https://open-api.netlify.com/ |
| `app.netlify.com` | critical | Main app; see https://docs.netlify.com/get-started/, use `netlify init` after installing the CLI |
| `internal.netlify.com` | critical | |
| `netlify-cdp-loader.netlify.app` | critical | Powers Collaborative Deploy Previews (https://docs.netlify.com/site-deploys/deploy-previews/#collaborative-deploy-previews) |
| `answers.netlify.com` | high | |
| `docs.netlify.com` | high | |
| `www.netlify.com` | high | Marketing website |
| `internal-docs.netlify.com` | medium | |
| `list-v2--netlify-plugins.netlify.app` | medium | Powers templates on app.netlify.com (https://www.netlify.com/integrations/templates/) |
| `netlify-rum.netlify.app` | medium | |

All listed assets are eligible for bounty.

## Out-of-scope

- `*.netlify.app` — all subdomains **except** the subdomains listed in scope above (`netlify-cdp-loader.netlify.app`, `list-v2--netlify-plugins.netlify.app`, `netlify-rum.netlify.app`).
