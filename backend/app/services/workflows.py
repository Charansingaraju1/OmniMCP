"""Honest, configurable workflow templates powered by connected OmniMCP accounts.

No fake APIs: templates map activities (Stickman, Career, College, YouTube, Affiliate,
Development, Personal Finance) to real supported providers plus explicit manual handoffs
and safety guardrails.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.schemas.api import ConnectionOut
from app.services.connection_registry import ConnectionRegistry

ACTIVITY_TAGS: list[str] = [
    "Stickman",
    "YouTube",
    "Affiliate Marketing",
    "Career",
    "College",
    "Personal Projects",
    "Personal Finance",
]

WORKFLOW_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "stickman",
        "tag": "Stickman",
        "title": "Stickman Content Workflow",
        "summary": "No public Stickman API exists — organize scripts, assets, tracking, and channel metadata using connected accounts.",
        "providers": ["google_docs", "google_drive", "google_sheets", "youtube", "github", "zapier_mcp"],
        "steps": [
            "Store scripts and scene prompts in Google Docs / Drive.",
            "Track episode status and asset links in Google Sheets.",
            "Keep automation code or templates in GitHub.",
            "Prepare video title, description, and tags with YouTube (draft-only).",
        ],
        "manual_handoffs": [
            "Image/video rendering uses your own local/external creative tools (no mandatory paid generation APIs).",
            "Final video upload and publishing always require explicit human approval.",
        ],
        "safety_note": "Never replaces your account email identity with the Stickman label.",
    },
    {
        "id": "youtube",
        "tag": "YouTube",
        "title": "YouTube Channel Management",
        "summary": "Monitor uploads, analytics, playlists, and comments across multiple independently authorized channels.",
        "providers": ["youtube", "google_sheets", "google_drive"],
        "steps": [
            "Inspect channel info, recent uploads, and analytics reports (read-only).",
            "Review comments and draft replies locally.",
            "Prepare titles, descriptions, and tags with prepare_video_metadata (0 quota).",
        ],
        "manual_handoffs": [
            "Video uploads, visibility changes, scheduling, deletions, and posting comments require human approval.",
        ],
        "safety_note": "No artificial engagement, spam, fake views, or unauthorized mass actions.",
    },
    {
        "id": "affiliate",
        "tag": "Affiliate Marketing",
        "title": "Affiliate Commission Tracker",
        "summary": "Track reported vs received commissions using Gmail notifications, Sheets, Zapier, or official affiliate reporting MCPs.",
        "providers": ["gmail", "google_sheets", "zapier_mcp", "affiliate_reporting_mcp"],
        "steps": [
            "Search Gmail for commission/payout alert emails.",
            "Log entries in Google Sheets keeping 'reported' and 'received' columns separate.",
            "Attach any official affiliate network MCP/API via Custom MCP.",
        ],
        "manual_handoffs": [
            "Confirm bank payouts manually — do not treat reported commissions as cash received.",
            "Publishing promotions or modifying campaigns requires explicit approval.",
        ],
        "safety_note": "No unauthorized dashboard scraping or invented metrics.",
    },
    {
        "id": "career",
        "tag": "Career",
        "title": "Career & Placements",
        "summary": "Organize placement notices, internship leads, resumes, portfolio repos, and deadlines.",
        "providers": ["gmail", "google_drive", "google_docs", "google_sheets", "google_calendar", "github"],
        "steps": [
            "Search placement emails and list attachment metadata in Gmail.",
            "Find resume versions and prep notes in Google Drive / Docs.",
            "Track application deadlines in Google Sheets and Calendar (write approval-gated).",
            "Review portfolio repositories on GitHub.",
        ],
        "manual_handoffs": [
            "Job portals (e.g., LinkedIn, college portals) without official APIs remain manual imports.",
        ],
        "safety_note": "Never auto-applies to jobs, sends recruiter messages, or uploads resumes externally without approval.",
    },
    {
        "id": "college",
        "tag": "College",
        "title": "College Projects & Academics",
        "summary": "Coordinate coursework emails, assignment docs, deadlines, repos, and free-tier deployments.",
        "providers": ["gmail", "google_drive", "google_calendar", "google_tasks", "github", "vercel", "cloudflare"],
        "steps": [
            "Search college inbox and Drive for assignment specs.",
            "Review deadlines on Google Calendar / Tasks.",
            "Inspect project GitHub commits, PRs, and Actions status.",
            "Check Vercel or Cloudflare deployment health.",
        ],
        "manual_handoffs": [
            "Follow institutional account OAuth policies; some university Workspace admins block third-party apps.",
        ],
        "safety_note": "Respects student/free-tier limits; no billable resource creation.",
    },
    {
        "id": "development",
        "tag": "Personal Projects",
        "title": "Software & Deployment Workflow",
        "summary": "Inspect GitHub code, CI runs, Vercel builds, and Cloudflare DNS/Workers/Pages across multiple accounts.",
        "providers": ["github", "github_mcp", "vercel", "vercel_mcp", "cloudflare", "cloudflare_mcp"],
        "steps": [
            "Inspect GitHub branches, commits, PRs, and workflow runs.",
            "List Vercel projects/deployments and read build event logs.",
            "Inspect Cloudflare zones, DNS records, Workers, and Pages status.",
        ],
        "manual_handoffs": [
            "Production redeploys, DNS edits, and deletions always require human approval.",
        ],
        "safety_note": "Vercel env var secret values are stripped before returning to AI clients.",
    },
    {
        "id": "finance",
        "tag": "Personal Finance",
        "title": "Personal Expense Tracking (Optional)",
        "summary": "Summarize transaction alert emails into a spreadsheet while separating confirmed vs inferred data.",
        "providers": ["gmail", "google_sheets"],
        "steps": [
            "Search Gmail for bank/receipt notification emails.",
            "Flag duplicate alerts and mark uncertain categories explicitly.",
            "Append reviewed totals to a Google Sheet (approval-gated).",
        ],
        "manual_handoffs": [
            "Verify final monthly reconciliation against official bank statements.",
        ],
        "safety_note": "Never collects banking passwords, PINs, or OTPs and never initiates financial transactions.",
    },
]


def build_workflows_status(db: Session, *, owner_user_id: str | None = None) -> list[dict[str, Any]]:
    conns: list[ConnectionOut] = ConnectionRegistry().list_connections(db, owner_user_id=owner_user_id)
    by_provider: dict[str, list[ConnectionOut]] = {}
    by_tag: dict[str, list[ConnectionOut]] = {}
    for c in conns:
        by_provider.setdefault(c.provider_id, []).append(c)
        tags = c.config_json.get("activity_tags")
        if isinstance(tags, list):
            for t in tags:
                if isinstance(t, str):
                    by_tag.setdefault(t, []).append(c)

    out: list[dict[str, Any]] = []
    for tpl in WORKFLOW_TEMPLATES:
        matching_providers = [p for p in tpl["providers"] if p in by_provider]
        tagged = by_tag.get(tpl["tag"], [])
        tagged_ids = {c.id for c in tagged}
        primary_fallbacks = [
            {
                "id": c.id,
                "display_name": c.display_name,
                "provider_id": c.provider_id,
                "account_identity": c.account_identity or c.account_alias,
                "status": c.status,
                "is_primary": True,
            }
            for p in matching_providers
            for c in by_provider.get(p, [])
            if bool((c.config_json or {}).get("is_primary")) and c.id not in tagged_ids
        ]
        out.append(
            {
                **tpl,
                "connected_providers": matching_providers,
                "missing_providers": [p for p in tpl["providers"] if p not in by_provider],
                "tagged_connections": [
                    {
                        "id": c.id,
                        "display_name": c.display_name,
                        "provider_id": c.provider_id,
                        "account_identity": c.account_identity or c.account_alias,
                        "status": c.status,
                        "is_primary": bool((c.config_json or {}).get("is_primary")),
                    }
                    for c in tagged
                ],
                "primary_fallbacks": primary_fallbacks,
                "ready_ratio": f"{len(matching_providers)}/{len(tpl['providers'])}",
            }
        )
    return out
