# Electronics RD — Free-first Instagram Bot (starter implementation)

This is a **working starter codebase, not a deployed service**. Default is REVIEW-ONLY and auto publishing is DISABLED. No credentials are in this package.

## What it does now
- Monitors Google News RSS electronics / embedded / PCB / Indian product-launch headlines.
- Requests structured English educational post copy from Gemini, using RSS headlines/snippets as **leads**, not independently verified full articles.
- Creates a 1080 x 1350 JPEG technical design card using Pillow.
- Writes drafts/history to `output/`; prevents duplicate use of the same source URL.
- Can publish a publicly accessible JPEG through Meta's Instagram API (`/media`, poll media status, `/media_publish`).
- Provides 18 scheduled slots/week, Sunday report on counts, and review-only / auto toggles.

## Not implemented yet
- Independently verifying the FULL articles and manufacturer claims (RSS is not deep research).
- Real AI-generated photography or AI video Reels; multi-image carousels.
- Follower analytics / Instagram Insights / actual strategy auto-optimization.
- Real-time launch detection or unlimited extra posts; built-in approve/reject website.
- OAuth token generation and refresh for the specific Meta Unified Login app configuration.
- Exactly-on-time publishing (GitHub Actions cron can be delayed, and public-repo schedules can be disabled after 60 days of inactivity).

## Your setup (no code editing needed for initial review demonstration)
1. Create a **GitHub** account at https://github.com/signup (only you can accept terms and verify identity).
2. Create a public repository called `electronics-rd-bot`. **Do NOT commit API keys into it.** Upload the unzipped contents *including the hidden `.github` directory* to the repo's `main` branch. Public repo is needed here for free Actions and public media URLs; note drafts and image/caption history become public too. If you require privacy, choose private repo + paid/public media host instead.
3. In **Settings > Actions > General**, allow Actions to run and grant Read and write permissions to `GITHUB_TOKEN` if needed.
4. On **Actions > Electronics RD AutoPost > Run workflow**, choose `demo`. It creates an example image and draft without touching Gemini or Instagram.
5. Create a Gemini API key at https://aistudio.google.com/app/apikey. Check your own free quota and privacy terms; free use is not guaranteed for every model or workload. Add it under repository **Settings > Secrets and variables > Actions > New repository secret** as `GEMINI_API_KEY`. The model can be specified in variable `GEMINI_MODEL` (default `gemini-2.5-flash`, subject to free-tier availability).
6. Run the `draft` workflow. It gathers RSS leads and generates a candidate post; it **does not publish**.
7. When Meta app authorization for @electronics_rd_ is actually completed, place your real Instagram token in repository secret `INSTAGRAM_ACCESS_TOKEN` and the API user ID (not Instagram handle) in `INSTAGRAM_USER_ID`. Meta professional account and content-publishing permission are required. NEVER share these in chat. Note that the Meta Unified Login interface may use a different token flow; validate that the token is accepted by `graph.instagram.com` before going live.
8. To enable fully automated publishing, in `config/settings.json` switch `approval_mode` from `review` to `auto` and `auto_publish_enabled` to `true`, then set repo Action variable `AUTO_PUBLISH=true` and `REPO_IS_PUBLIC=true`. **Do this only after a successful end-to-end private test.**
9. To return to review-only at any point, set `AUTO_PUBLISH=false` in repository Actions variables; this overrides file configuration.
10. For a manually approved draft, edit the desired entry in `output/drafts.json` from `pending` to `approved`, commit, set `AUTO_PUBLISH=true` and choose `publish_approved` workflow. This requires the Meta credentials and `REPO_IS_PUBLIC=true` and is not a web dashboard.

## Security, cost and content caution
- Do not provide access tokens, passwords, app secrets or API keys in this chat or commit them to GitHub.
- This no-cost architecture relies on publicly accessible GitHub content, which is unsuitable for confidential drafts and unpublished business material.
- Meta must retrieve a public image URL. GitHub raw URLs sometimes incur caching/delivery delays; verify the generated image URL is reachable before publishing.
- Source links are stored in post metadata, and AI generated posts can have errors; review posts during pilot phase. Never present a first-look as a tested review.
- Free tiers and API scopes/rate limits can change. Video/Reels and professional investigative research are NOT promised for ₹0.
- Token refresh or credential revocation is still your responsibility until a secure OAuth module is added.
- Approximate posting is not guaranteed at the exact minute. Cron is expressed in UTC.

## Sources for integration
- Meta Instagram platform documentation https://developers.facebook.com/docs/instagram-platform/
- GitHub Actions documentation https://docs.github.com/en/actions
- Gemini API pricing https://ai.google.dev/gemini-api/docs/pricing
