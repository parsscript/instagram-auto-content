# Instagram AI Content Automation

A configurable Python automation that creates Instagram Stories, carousel posts and Reels using Gemini, renders visual assets, and schedules them through Buffer. Each user gets an independent GitHub repository and GitHub Actions secrets.

## What it can create

Set independent daily quantities in `config.json`:

```json
"daily_content": { "stories": 3, "posts": 1, "reels": 1 }
```

Each count can be from 0 to 10. Set matching publication times in `schedule` using `story_1`, `post_1`, `reel_1`, etc. The `content_topics`, `content_type`, and `custom_prompt` fields guide Gemini on the business niche, subject matter, tone and content requirements.

## Quick setup (manual)

1. Fork or copy this repository.
2. Add GitHub Actions repository secrets: `GEMINI_API_KEY` and `BUFFER_ACCESS_TOKEN`.
3. Optional image generation secrets: `CF_ACCOUNT_ID` and `CF_API_TOKEN`.
4. Customize `config.json` and `prompt_memory.md`.
5. Open **Actions → Daily Instagram Content → Run workflow**.

The first run schedules real content in Buffer. Use a test account or review the generated files before enabling automatic scheduling.

## One-click setup portal

The `setup-portal/` directory contains a self-hosted web application. A user connects GitHub with OAuth, fills in business details, content counts, topics and custom prompt, supplies their own Gemini and Buffer credentials, and provisions a new repository. The portal uploads the configured project and stores API credentials as encrypted GitHub Actions secrets. It does not publish any Instagram content during provisioning.

### Run the portal locally

Requirements: Node.js 20+ and a GitHub OAuth App.

1. Create a GitHub OAuth App at https://github.com/settings/developers.
2. Set its Authorization callback URL to `http://localhost:3000/auth/github/callback`.
3. Copy `setup-portal/.env.example` to `setup-portal/.env` and set `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_CALLBACK_URL`, `APP_BASE_URL`, and a long random `SESSION_SECRET`.
4. Run:

```bash
cd setup-portal
npm install
npm start
```

5. Open http://localhost:3000.

### Deployment security

- Deploy behind HTTPS. Never expose `.env` or server logs publicly.
- Use a persistent production session store (Redis or a database-backed store); Express MemoryStore is for local testing only.
- Restrict OAuth access to the minimum audience you intend to serve and monitor GitHub API usage.
- The portal does not ask for Instagram passwords. Users connect an eligible Instagram Creator/Business account to Buffer themselves.
- Gemini and Buffer credentials are encrypted using the GitHub Actions repository public key before being sent to GitHub's Secrets API. The portal does not save these values in its database.
- The GitHub OAuth token exists in the server-side session. Use a secure session store, HTTPS, strong secret, and short session lifetime in production.

## Requirements and limitations

- Automatic publishing uses Buffer; a connected Instagram Creator or Business channel is required.
- Buffer account capabilities, Instagram media requirements and queue limits apply.
- Instagram Stories automation has platform/provider limitations; stickers, polls and link stickers are not generated.
- `config.json` schedule times are interpreted in the selected IANA timezone. GitHub Actions cron itself runs in UTC; a scheduled run that starts after a requested local slot will be moved to a safe near-future time.
- Generated media and daily JSON are uploaded as GitHub Actions artifacts (7-day retention) and selected state files are committed to the repository.
- A workflow retry can interact with Buffer's queue. Check Buffer before manually retrying a failed run.

## License

Add a license only after confirming the licensing terms for all included source code, fonts and third-party assets.
