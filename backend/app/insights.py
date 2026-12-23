"""Step 5: dashboard numbers for each detection feature.

Everything here is counted from this organization's own scans and engine
memory. Nothing is estimated and no other company's data is read.
"""

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import config, service
from backend.app.db import get_db
from backend.app.models import Scan, User
from backend.app.security import get_current_user

router = APIRouter()

RECENT_SCANS = 1000  # the numbers cover the newest 1000 scans
LEVEL_RANK = {"high": 3, "medium": 2, "low": 1}
INTENTS = ("payment_redirection", "credential_request", "urgency", "impersonation")
BEHAVIOUR = ("first_time_sender", "reply_to_mismatch", "fake_thread_suspected", "unusual_sending_hour", "new_recipient")
YOUNG_DOMAIN_DAYS = 90


def auth_group(value) -> str:
    value = (value or "").lower()
    if value == "pass":
        return "pass"
    if value in ("fail", "softfail", "hardfail", "permerror", "temperror"):
        return "fail"
    return "none"


def threat_state(scans):
    """The gauge: the most dangerous alert that still needs a decision."""
    open_alerts = [s for s in scans if not s.decision and s.risk_level in ("high", "medium")]
    focus = max(open_alerts, key=lambda s: (LEVEL_RANK[s.risk_level], s.risk_score, s.id), default=None)
    if focus is not None:
        level, score = focus.risk_level, focus.risk_score
    elif scans:
        level, score = "low", 0
    else:
        level, score = "clear", 0  # nothing checked yet
    return {
        "level": level,
        "score": score,
        "open_high": sum(1 for s in open_alerts if s.risk_level == "high"),
        "open_medium": sum(1 for s in open_alerts if s.risk_level == "medium"),
        "focus": service.scan_detail(focus) if focus is not None else None,
    }


def _day(value) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).date().isoformat()


@router.get("/api/v1/insights")
def insights(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scans = list(db.scalars(
        select(Scan).where(Scan.org_id == user.org_id).order_by(Scan.id.desc()).limit(RECENT_SCANS)
    ))

    levels = Counter(scan.risk_level for scan in scans)
    decisions = Counter(scan.decision for scan in scans if scan.decision)
    lookalikes = {}
    auth = {name: Counter() for name in ("spf", "dkim", "dmarc")}
    all_pass = all_pass_risky = 0
    intent, behaviour, style = Counter(), Counter(), Counter()
    providers = Counter()
    style_senders, domain_ages = {}, {}
    days = defaultdict(Counter)

    for scan in scans:  # newest first
        result = scan.result or {}

        look = result.get("lookalike")
        if look and look.get("trusted_domain"):
            domain = look.get("observed_domain") or result.get("sender_domain") or ""
            item = lookalikes.setdefault(domain, {
                "observed_domain": domain,
                "trusted_domain": look["trusted_domain"],
                "similarity": look.get("similarity_score"),
                "edit_distance": look.get("edit_distance"),
                "homoglyph": bool(look.get("homoglyph_match")),
                "tld_swap": bool(look.get("tld_swap")),
                "emails": 0,
                "highest_score": -1,
                "highest_level": scan.risk_level,
                "last_seen": scan.created_at,
                "last_scan_id": scan.id,
            })
            item["emails"] += 1
            if scan.risk_score > item["highest_score"]:
                item["highest_score"], item["highest_level"] = scan.risk_score, scan.risk_level

        checks = result.get("authentication") or {}
        groups = {name: auth_group(checks.get(name)) for name in auth}
        for name, group in groups.items():
            auth[name][group] += 1
        if all(group == "pass" for group in groups.values()):
            all_pass += 1
            if scan.risk_level in ("high", "medium"):
                all_pass_risky += 1

        model = result.get("llama_intent") or {}
        providers[model.get("provider") or "rules_fallback"] += 1
        for key in INTENTS:
            if (model.get("intent") or {}).get(key):
                intent[key] += 1

        found = result.get("behaviour") or {}
        for key in BEHAVIOUR:
            if found.get(key):
                behaviour[key] += 1

        writing = result.get("writing_style") or {}
        style[writing.get("status") or "unavailable"] += 1
        if writing.get("anomaly"):
            style["anomaly"] += 1
            sender = scan.sender_email or "unknown"
            entry = style_senders.setdefault(sender, {"sender": sender, "emails": 0, "last_scan_id": scan.id})
            entry["emails"] += 1

        age = result.get("domain_age_days")
        if age is not None and result.get("sender_domain"):
            domain_ages.setdefault(result["sender_domain"], {
                "domain": result["sender_domain"], "days": age, "last_scan_id": scan.id,
            })

        days[_day(scan.created_at)][scan.risk_level] += 1

    store = service.open_store(service.org_store_path(user.org_id))
    try:
        baseline = {
            "contacts": store.count_contacts(),
            "messages": store.count_messages(),
            "trusted_domains": sorted(store.trusted_domains(config.TRUSTED_MIN_MESSAGES)),
        }
    finally:
        store.close()

    today = datetime.now(timezone.utc).date()
    timeline = []
    for back in range(13, -1, -1):
        date = (today - timedelta(days=back)).isoformat()
        timeline.append({"date": date, **{level: days[date][level] for level in ("high", "medium", "low")}})

    for item in lookalikes.values():
        item["highest_score"] = max(item["highest_score"], 0)

    return {
        "totals": {
            "scanned": len(scans),
            "high": levels["high"],
            "medium": levels["medium"],
            "low": levels["low"],
            "needs_decision": sum(1 for s in scans if not s.decision and s.risk_level != "low"),
            "quarantined": decisions["quarantine"],
            "marked_safe": decisions["safe"],
            "escalated": decisions["escalate"],
        },
        "threat": threat_state(scans),
        "lookalikes": sorted(lookalikes.values(), key=lambda x: (-x["highest_score"], -x["emails"]))[:50],
        "authentication": {
            **{name: {group: auth[name][group] for group in ("pass", "fail", "none")} for name in auth},
            "all_pass": all_pass,
            "all_pass_but_risky": all_pass_risky,
        },
        "intent": {key: intent[key] for key in INTENTS},
        "intent_provider": providers.most_common(1)[0][0] if providers else "rules_fallback",
        "llama_enabled": config.ENABLE_LLAMA,
        "behaviour": {key: behaviour[key] for key in BEHAVIOUR},
        "writing_style": {
            "compared": style["analyzed"],
            "anomalies": style["anomaly"],
            "no_history": style["no_profile"] + style["insufficient_history"],
            "too_short": style["message_too_short"],
            "senders": sorted(style_senders.values(), key=lambda x: -x["emails"])[:20],
        },
        "domain_age": {
            "enabled": config.CHECK_DOMAIN,
            "checked": len(domain_ages),
            "young_limit_days": YOUNG_DOMAIN_DAYS,
            "young": sorted(
                (d for d in domain_ages.values() if d["days"] <= YOUNG_DOMAIN_DAYS), key=lambda d: d["days"]
            )[:20],
        },
        "timeline": timeline,
        "baseline": baseline,
    }
