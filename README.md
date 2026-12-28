# Bounty Radar

A read-only GitHub issue monitor with private Telegram alerts. It never posts an application, signs a transaction or uses a paid AI service. Drafts use task-specific templates.

## Run

Use a public GitHub repository and standard Ubuntu runners. Enable Actions and add TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID as repository Actions secrets. Use a dedicated Telegram bot and start a private conversation first. Never paste tokens into issues or workflow inputs. The optional Pair Telegram workflow is specific to the original repository's public encryption key and requires its owner's one-time challenge.

Run Bounty Radar manually with the connection check to test. Without both secrets the workflow scans in preview mode. Disable the workflow from the Actions tab to stop. Locally, Python 3.11+ needs no packages.

    python -m unittest -v
    python radar.py --preview

## Scope

- Runs at minutes 02, 07, 12 and so on in UTC. GitHub can delay or skip runs. Scheduled workflows may stop after 60 days without repo activity.
- Checks the latest 100 open Crust issues plus up to 300 hits each for GitHub bounty labels and titles. The search window is 24 hours. Some noisy mirrors are excluded.
- Looks for owner, member or collaborator posts with a stated $10–50 reward. Treats USD stablecoins at face value. Uses CoinGecko public SOL/USD pricing when available. During price outages, includes 0.1–1 SOL with no USD estimate. Dollar signs are assumed USD. Powered by [CoinGecko](https://www.coingecko.com/).
- Screens common fee requests, assignments, proposals and AI bans. Counts distinct non-team GitHub commenters who appear to be applying. Skips over 9 estimated applicants or 100 comments. The least crowded matches come first, up to eight per run.
- Drafts, effort estimates and filters are heuristics. Check the current comments, eligibility, deadline, AI rules, required tools and payment terms. Wait for a written assignment before working. Never pay to apply or claim a reward.
- Only successful deliveries are recorded. Actions cache contains public issue IDs and timestamps only. Cache loss can cause repeat alerts. GitHub Actions logs contain counts, not private Telegram messages or credentials.

[Actions schedule limits](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) · [Telegram bots](https://core.telegram.org/bots/tutorial)
