# Bounty Radar

A GitHub issue monitor with private Telegram alerts and optional automatic applications. Drafts use task-specific templates. No paid AI service is required.

## Automatic applications and follow-up

Set the repository variable AUTO_APPLY to enabled and add the Actions secret BOUNTY_APPLY_TOKEN for the GitHub repository owner. To pause posting, change AUTO_APPLY to disabled or remove the secret. Alerts and existing watches stay active. A classic public_repo token has broad public repository write permissions. Use a dedicated short expiration, trust only reviewed workflow code and revoke unused tokens.

Only the main branch gets the application token. Both scheduled and manually dispatched main runs can post. The scanner checks for a matching skill, an invitation to apply by comment, affirmative AI language and fewer than three distinct outside commenters. It counts even ambiguous outside comments against that limit. It rejects known fee, closed, claimed and restricted listings, checks current comments again and skips issues already commented on by the account. These heuristics cannot detect private applications, guarantee payment, enforce unseen rules or prevent a concurrent applicant arriving during submission.

Successful applications get a Telegram receipt and an issue watch. The monitor checks direct assignment and new or edited maintainer replies. It periodically looks for the application marker in open GitHub issues to recover watches after cache eviction. The optional ISSUE_WATCH variable independently tracks an existing manual application using owner/repo#number@login:UTCtimestamp.

## Cloudflare backup scheduler

The scheduled-only Worker in scheduler/ runs every five minutes UTC. It has no web endpoint. Its only credential is the Worker secret RADAR_DISPATCH_TOKEN, a fine-grained token limited to this repository with Actions write access. Keep it separate from the application and Telegram credentials. Deploy from scheduler/ using Wrangler. Rotating the Worker secret does not require changing the GitHub workflow.

Check the Actions history for **Cloudflare tick** and compare consecutive UTC trigger timestamps. GitHub classifies these as workflow_dispatch. Check the actual job conclusions as well as the timestamps because runners can queue. Native schedule events remain enabled as a fallback. The workflow serializes runs, checks for existing comments and shares the alert cache. If dispatch stops, check Worker logs for HTTP 401 or 403 and verify token expiry and repository access.

## Run

Use a public GitHub repository and standard Ubuntu runners. Enable Actions and add TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID as repository Actions secrets. Use a dedicated Telegram bot and start a private conversation first. Never paste tokens into issues or workflow inputs. The optional Pair Telegram workflow is specific to the original repository's public encryption key and requires its owner's one-time challenge.

Run Bounty Radar manually with the connection check to test. Without both secrets the workflow scans in preview mode. Disable the workflow from the Actions tab to stop. Locally, Python 3.11+ needs no packages.

    python -m unittest -v
    python radar.py --preview

## Scope

- Both schedules target minutes 00, 05, 10 and so on in UTC. GitHub can delay or skip runs. Native scheduled workflows may stop after 60 days without repo activity.
- Checks the latest 100 open Crust issues plus up to 300 hits each for GitHub bounty labels and titles. The search window is seven days. GitHub search uses fewer than three comments and rotates overflow pages. Some noisy mirrors are excluded.
- Looks for owner, member or collaborator posts with a stated $10–50 reward. Treats USD stablecoins at face value. Uses CoinGecko public SOL/USD pricing when available. During price outages, includes 0.1–1 SOL with no USD estimate. Dollar signs are assumed USD. Powered by [CoinGecko](https://www.coingecko.com/).
- Screens common fee requests, assignments, proposals and AI bans. Counts distinct non-team GitHub commenters who appear to be applying. Skips over 2 estimated applicants or 100 comments. The least crowded matches come first, up to eight per run.
- Drafts, effort estimates and filters are heuristics. Check the current comments, eligibility, deadline, AI rules, required tools and payment terms. Wait for a written assignment before working. Never pay to apply or claim a reward.
- Actions cache contains public issue and application identifiers and timestamps. Cache loss can cause repeat alerts. GitHub Actions logs contain counts, not private Telegram messages or credentials.

[Actions schedule limits](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) · [Telegram bots](https://core.telegram.org/bots/tutorial)

## Platform coverage
The GitHub poster requires affirmative evidence of free entry and a concrete deliverable.
Drafts use local rules to extract requirements and select checks. No hosted model or Dot is connected.
Only GitHub auto-posts are automatically tracked. Public Superteam and OSS IssueHunt
listing snapshots and GitHub references to all four external sites are discovery only.
These sources are partial. Submission and comment counts are not applicant totals.
See the platform step for per-source warnings. No application credential is passed to it.

## Crust BS-01 lock
The scanner and the final posting step check Crust's bounties/ledger.json.
Issue 949 must be recorded for the configured owner as accepted or paid with
a completion timestamp, and the owner must have no unfinished Crust slots.
Missing or unexpected data pauses only Crust. Alerts continue and a transition
message is sent when eligibility changes. Existing cost, AI and applicant rules
still apply. An issue closure or PR merge by itself cannot release the lock.
Keep ISSUE_WATCH on #949 for review alerts. Mention BS-01 or #949 in the PR
title or description. Reviews and comments are checked for matching PRs among
the 100 most recently updated Crust PRs.

## Payment hold and receipt watch
CRUST_PAYMENT_HOLD must explicitly be set to released after review before the
assignment check can allow posting. A payment alert never lifts this hold.
The scheduled radar checks published Crust receipts Dec 30 and 31 2026
across IST and UTC. It matches unique paid signatures to finalized mainnet
transactions, amounts and recipient balance increases for direct SOL or USDC
transfers. It does not verify private wallet identities, exchange rates or
unpublished payments. Ambiguous or failed matches do not generate payment
alerts. Cache loss can cause repeats. Test mode also probes a public mainnet
transaction without representing it as a payout.

## Previous payout evidence

Only GitHub can auto-post. Before any application, inspect the same project's
100 most recently updated closed issues and up to five matching completed bounties.
Require the same sponsor account, a single SOL or USDC amount in the title,
a public Solscan receipt identifying the assigned winner, and a separate winner
acknowledgment referencing that signature. Verify the finalized mainnet transfer,
amount, time and recipient balance increase. This corroborates a past payout only.
Private payments, other chains, missing history or verification outages stay
unverified. No evidence guarantees future payment or independently identifies
private wallet owners. Applicant counts reflect visible GitHub activity only.
Matching leads without verification get a Telegram draft. Known fee requests
are screened out. Crust remains subject to its separate manual hold.
