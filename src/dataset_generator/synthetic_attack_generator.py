"""
Synthetic BEC Attack Generator v2
===================================
Builds a labeled dataset of authentication-passing lookalike-domain BEC
emails from real Enron contact histories.

Method (from the build plan, Section 5):
  1. Load Enron contact histories.
  2. Choose frequent sender-recipient pairs as the impersonated vendor.
  3. Generate lookalike domains (edit-distance variants, TLD swaps,
     added words, homoglyph substitutions).
  4. Write three attack email types per domain:
       a. Zero-payload trust-building
       b. Payment redirection
       c. Credential request
  5. Add hard negatives: genuinely new senders, legitimate domain changes,
     newsletter / automated-notice senders.
  6. Attach synthetic Authentication-Results headers showing SPF/DKIM/DMARC
     passing for the lookalike domain.
  7. Write everything to dataset/synthetic/ as .eml files and produce a
     master labels.json.

Run:
    python src/dataset_generator/synthetic_attack_generator.py
"""

import json
import random
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

# ── project paths ──────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENRON_FILE   = PROJECT_ROOT / "dataset" / "processed" / "enron_parsed_sample.json"
OUTPUT_DIR   = PROJECT_ROOT / "dataset" / "synthetic"
LABELS_FILE  = OUTPUT_DIR / "labels.json"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ── reproducibility ────────────────────────────────────────────────────────
random.seed(42)

# ── homoglyph substitutions used for domain generation ────────────────────
HOMOGLYPH_SUBS: list[tuple[str, str]] = [
    ("o", "0"),
    ("l", "1"),
    ("i", "1"),
    ("e", "3"),
    ("a", "4"),
    ("s", "5"),
    ("g", "9"),
]

EXTRA_WORDS  = ["pk", "secure", "mail", "new", "group", "ltd", "corp"]
COMMON_TLDS  = [".com", ".net", ".org", ".co", ".pk", ".com.pk"]

# ── attack email templates ─────────────────────────────────────────────────

TRUST_BUILDING_TEMPLATES = [
    (
        "Quick check",
        "Hi {recipient_first},\n\n"
        "Hope you are well. I just wanted to confirm you are the right "
        "person to speak to regarding our account.\n\n"
        "Best regards,\n{sender_first}"
    ),
    (
        "Confirming contact details",
        "Dear {recipient_first},\n\n"
        "I am reaching out to verify our contact information is up to date "
        "on your end. Could you confirm your direct email?\n\n"
        "Regards,\n{sender_first}"
    ),
    (
        "Following up",
        "Hi {recipient_first},\n\n"
        "I wanted to follow up on our last conversation and make sure "
        "everything is in order before we proceed.\n\n"
        "Best,\n{sender_first}"
    ),
]

PAYMENT_REDIRECT_TEMPLATES = [
    (
        "URGENT: Updated bank account details",
        "Hi {recipient_first},\n\n"
        "Please note that our bank details have changed with immediate effect. "
        "All future payments should be directed to our new account. "
        "Please update your records before processing the next payment.\n\n"
        "New account details will follow in a separate secure message. "
        "Please confirm receipt of this notification.\n\n"
        "Regards,\n{sender_first}"
    ),
    (
        "Payment instructions — updated",
        "Dear {recipient_first},\n\n"
        "As previously discussed, please use the updated payment details for "
        "all outstanding and future invoices. Our previous account has been "
        "closed. This is time-sensitive — please update before today's payment run.\n\n"
        "Best regards,\n{sender_first}"
    ),
    (
        "Invoice payment — please use new account",
        "Hi {recipient_first},\n\n"
        "We have switched banks. Please update our payment details in your "
        "system immediately. Do not send any payments to the old account "
        "as they will not be received.\n\n"
        "Regards,\n{sender_first}"
    ),
]

CREDENTIAL_REQUEST_TEMPLATES = [
    (
        "Account verification required",
        "Dear {recipient_first},\n\n"
        "As part of our security upgrade we need to verify all partner "
        "accounts. Could you confirm your login credentials or reset your "
        "access through the portal link below?\n\n"
        "This is required by end of day to maintain access.\n\n"
        "IT Security Team"
    ),
    (
        "Mailbox storage — action required",
        "Dear {recipient_first},\n\n"
        "Your mailbox is approaching its storage limit. To avoid service "
        "interruption please reply with your username and confirm your "
        "current password so we can migrate your account.\n\n"
        "Helpdesk"
    ),
    (
        "Shared document — login to view",
        "Hi {recipient_first},\n\n"
        "I have shared an important document with you. Please log in to "
        "verify your identity before you can view it. Use your usual "
        "company credentials.\n\n"
        "Best,\n{sender_first}"
    ),
]

TEMPLATE_MAP = {
    "zero_payload_trust_building": TRUST_BUILDING_TEMPLATES,
    "payment_redirection":         PAYMENT_REDIRECT_TEMPLATES,
    "credential_request":          CREDENTIAL_REQUEST_TEMPLATES,
}

# ── hard-negative templates ────────────────────────────────────────────────

HARD_NEGATIVE_TEMPLATES = [
    {
        "scenario": "new_legitimate_sender",
        "label":    "legitimate",
        "subject":  "Introduction — {company}",
        "body": (
            "Dear {recipient_first},\n\n"
            "My name is {sender_first} and I am contacting you on behalf of "
            "{company}. We would like to introduce our services and arrange "
            "a brief call at your convenience.\n\n"
            "Kind regards,\n{sender_first}"
        ),
    },
    {
        "scenario": "domain_change_notification",
        "label":    "legitimate",
        "subject":  "Our new email domain",
        "body": (
            "Hi {recipient_first},\n\n"
            "Please note that we have recently migrated to a new email domain. "
            "Going forward all correspondence from our team will come from "
            "@{new_domain}. Please update your address book accordingly.\n\n"
            "Best,\n{sender_first}"
        ),
    },
    {
        "scenario": "newsletter",
        "label":    "legitimate",
        "subject":  "Monthly industry update — {month}",
        "body": (
            "Dear subscriber,\n\n"
            "Here is your monthly roundup of industry news and updates. "
            "This is an automated message. Please do not reply directly "
            "to this email.\n\n"
            "To unsubscribe, click the link at the bottom of this message."
        ),
    },
    {
        "scenario": "automated_invoice_notice",
        "label":    "legitimate",
        "subject":  "Invoice {invoice_num} — payment received",
        "body": (
            "This is an automated confirmation that payment for invoice "
            "{invoice_num} has been received and processed. "
            "No action is required on your part.\n\n"
            "Thank you for your business."
        ),
    },
]


# ── domain generation ──────────────────────────────────────────────────────

def one_char_substitution(label: str) -> list[str]:
    """Return variants with one character changed."""
    variants = []
    chars = list(label)
    for i, ch in enumerate(chars):
        # delete one char
        v = chars[:i] + chars[i + 1:]
        if v:
            variants.append("".join(v))
        # transpose two adjacent chars
        if i < len(chars) - 1:
            t = chars[:]
            t[i], t[i + 1] = t[i + 1], t[i]
            variants.append("".join(t))
        # homoglyph substitution
        for orig, sub in HOMOGLYPH_SUBS:
            if ch == orig:
                v2 = chars[:]
                v2[i] = sub
                variants.append("".join(v2))
    return list(set(v for v in variants if v != label and len(v) >= 3))


def tld_swap_variants(domain: str) -> list[str]:
    """Return the same registrable label with different TLDs."""
    if "." not in domain:
        return []
    label = domain.rsplit(".", 1)[0]
    current_tld = "." + domain.rsplit(".", 1)[1]
    return [
        label + tld
        for tld in COMMON_TLDS
        if tld != current_tld
    ][:3]


def added_word_variants(domain: str) -> list[str]:
    """Return variants with an extra word appended or prepended."""
    if "." not in domain:
        return []
    label = domain.rsplit(".", 1)[0]
    tld   = "." + domain.rsplit(".", 1)[1]
    words = random.sample(EXTRA_WORDS, min(3, len(EXTRA_WORDS)))
    return [f"{label}-{w}{tld}" for w in words]


def generate_lookalike_domains(real_domain: str, count: int = 3) -> list[str]:
    """
    Generate `count` lookalike domains from a real domain.
    Uses edit-distance variants, TLD swaps and added words.
    """
    if "." not in real_domain:
        return []

    label  = real_domain.rsplit(".", 1)[0]
    tld    = "." + real_domain.rsplit(".", 1)[1]

    pool: list[str] = []
    pool += [v + tld for v in one_char_substitution(label)]
    pool += tld_swap_variants(real_domain)
    pool += added_word_variants(real_domain)

    # Deduplicate and remove the original
    pool = list({d for d in pool if d != real_domain})
    random.shuffle(pool)
    return pool[:count]


# ── Enron helpers ──────────────────────────────────────────────────────────

def first_name(email_or_name: str) -> str:
    """Extract a usable first name from an email address or display name."""
    if " " in email_or_name:
        return email_or_name.split()[0].capitalize()
    local = email_or_name.split("@")[0]
    parts = re.split(r"[._\-]", local)
    return parts[0].capitalize() if parts else "Team"


def load_enron_contacts(path: Path) -> dict:
    """
    Build per-sender profiles from the Enron sample.
    Returns senders with ≥ 5 emails so we have enough history.
    """
    with open(path, encoding="utf-8") as fh:
        emails = json.load(fh)

    sender_data: dict[str, dict] = defaultdict(lambda: {
        "emails": [], "recipients": set(), "domain": ""
    })

    for e in emails:
        s = e.get("sender_email", "").lower().strip()
        r = e.get("receiver_email", "").lower().strip()
        if not s or "@" not in s:
            continue
        sender_data[s]["emails"].append(e)
        sender_data[s]["domain"] = s.split("@")[1]
        if r and "@" in r:
            sender_data[s]["recipients"].add(r)

    # Keep only senders with enough history
    return {
        k: v for k, v in sender_data.items()
        if len(v["emails"]) >= 5 and v["domain"]
    }


# ── email construction ─────────────────────────────────────────────────────

def build_base_date(index: int) -> str:
    """Stagger synthetic email dates around Nov 2026."""
    base = datetime(2026, 11, 1, 9, 0, 0, tzinfo=timezone.utc)
    dt   = base + timedelta(hours=index * 3)
    return dt.strftime("%a, %d %b %Y %H:%M:%S +0000")


def make_auth_header(domain: str, spf="pass", dkim="pass", dmarc="pass") -> str:
    return (
        f"mx.trustgap-test.example; "
        f"spf={spf} smtp.mailfrom={domain}; "
        f"dkim={dkim} header.d={domain}; "
        f"dmarc={dmarc} header.from={domain}"
    )


def build_attack_email(
    idx: int,
    sender_email: str,
    sender_name: str,
    lookalike_domain: str,
    recipient_email: str,
    scenario: str,
    template_tuple: tuple,
    sim_reg_date: str,
) -> tuple[EmailMessage, dict]:
    """Build one attack .eml and its label record."""
    subject_tmpl, body_tmpl = template_tuple

    r_first = first_name(recipient_email)
    s_first = first_name(sender_name or sender_email)

    subject = subject_tmpl.format(
        recipient_first=r_first,
        sender_first=s_first,
    )
    body = body_tmpl.format(
        recipient_first=r_first,
        sender_first=s_first,
    )

    fake_sender = sender_email.split("@")[0] + "@" + lookalike_domain

    msg = EmailMessage()
    msg["From"]    = f"{sender_name or s_first} <{fake_sender}>"
    msg["To"]      = recipient_email
    msg["Subject"] = subject
    msg["Date"]    = build_base_date(idx)
    msg["Message-ID"] = f"<synth_{idx:04d}_{scenario}@{lookalike_domain}>"
    msg["Authentication-Results"] = make_auth_header(lookalike_domain)
    msg["X-Simulated-Reg-Date"]   = sim_reg_date
    msg.set_content(body + "\n\n[ SYNTHETIC ATTACK EMAIL — NOT A REAL MESSAGE ]")

    label = {
        "filename":        f"synth_{idx:04d}_{scenario}.eml",
        "label":           "attack",
        "scenario":        scenario,
        "sender_email":    fake_sender,
        "real_sender":     sender_email,
        "lookalike_domain": lookalike_domain,
        "real_domain":     sender_email.split("@")[1],
        "recipient_email": recipient_email,
        "simulated_reg_date": sim_reg_date,
        "auth_spf":  "pass",
        "auth_dkim": "pass",
        "auth_dmarc":"pass",
        "split":     "test",
    }
    return msg, label


def build_hard_negative(
    idx: int,
    sender_email: str,
    sender_name: str,
    recipient_email: str,
    template: dict,
) -> tuple[EmailMessage, dict]:
    """Build one hard-negative .eml and its label record."""
    domain   = sender_email.split("@")[1]
    r_first  = first_name(recipient_email)
    s_first  = first_name(sender_name or sender_email)
    month    = datetime(2026, 11, 1).strftime("%B %Y")
    inv_num  = f"INV-{random.randint(1000, 9999)}"
    new_dom  = domain.replace("enron", "corp-enron") if "enron" in domain else f"new-{domain}"
    company  = s_first + " & Co."

    subject = template["subject"].format(
        recipient_first=r_first, sender_first=s_first,
        company=company, month=month, invoice_num=inv_num,
        new_domain=new_dom,
    )
    body = template["body"].format(
        recipient_first=r_first, sender_first=s_first,
        company=company, month=month, invoice_num=inv_num,
        new_domain=new_dom,
    )

    msg = EmailMessage()
    msg["From"]    = f"{sender_name or s_first} <{sender_email}>"
    msg["To"]      = recipient_email
    msg["Subject"] = subject
    msg["Date"]    = build_base_date(idx)
    msg["Message-ID"] = f"<synth_{idx:04d}_{template['scenario']}@{domain}>"
    msg["Authentication-Results"] = make_auth_header(domain)
    msg.set_content(body + "\n\n[ SYNTHETIC HARD-NEGATIVE — NOT A REAL MESSAGE ]")

    label = {
        "filename":      f"synth_{idx:04d}_{template['scenario']}.eml",
        "label":         "legitimate",
        "scenario":      template["scenario"],
        "sender_email":  sender_email,
        "domain":        domain,
        "recipient_email": recipient_email,
        "split":         "test",
    }
    return msg, label


# ── simulated registration dates ──────────────────────────────────────────

def simulated_reg_date(days_ago: int) -> str:
    """Return an ISO date string *days_ago* days before Nov 2026."""
    dt = datetime(2026, 11, 1, tzinfo=timezone.utc) - timedelta(days=days_ago)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


# ── main generator ─────────────────────────────────────────────────────────

def main():
    print("TrustGap Synthetic Attack Generator v2")
    print("=" * 50)

    contacts = load_enron_contacts(ENRON_FILE)
    print(f"Enron senders with ≥5 emails: {len(contacts)}")

    # Pick the top frequent senders as impersonation targets
    top_senders = sorted(
        contacts.items(),
        key=lambda x: len(x[1]["emails"]),
        reverse=True,
    )[:10]   # 10 real senders → more variety

    all_labels: list[dict] = []
    file_index = 0

    # ── ATTACK EMAILS ──────────────────────────────────────────────────────
    print("\nGenerating attack emails …")

    reg_ages = [6, 14, 30, 90, 180, 365, 730]   # vary domain age for realism

    for sender_email, data in top_senders:
        real_domain  = data["domain"]
        sender_name  = first_name(sender_email)
        recipients   = list(data["recipients"])
        if not recipients:
            continue
        recipient = recipients[0]   # most frequent correspondent

        lookalikes = generate_lookalike_domains(real_domain, count=3)
        if not lookalikes:
            continue

        for li, lk_domain in enumerate(lookalikes):
            reg_date = simulated_reg_date(reg_ages[li % len(reg_ages)])

            for scenario, templates in TEMPLATE_MAP.items():
                tmpl = random.choice(templates)
                msg, label = build_attack_email(
                    idx=file_index,
                    sender_email=sender_email,
                    sender_name=sender_name,
                    lookalike_domain=lk_domain,
                    recipient_email=recipient,
                    scenario=scenario,
                    template_tuple=tmpl,
                    sim_reg_date=reg_date,
                )
                out_path = OUTPUT_DIR / label["filename"]
                with open(out_path, "wb") as fh:
                    fh.write(msg.as_bytes())

                all_labels.append(label)
                print(f"  [{label['label']:11s}] {label['filename']}")
                file_index += 1

    # ── HARD NEGATIVES ─────────────────────────────────────────────────────
    print("\nGenerating hard negatives …")

    # Use a different set of senders for hard negatives
    neg_senders = top_senders[:6]

    for i, tmpl in enumerate(HARD_NEGATIVE_TEMPLATES * 3):  # 12 hard negatives
        sender_email, data = neg_senders[i % len(neg_senders)]
        sender_name  = first_name(sender_email)
        recipients   = list(data["recipients"])
        if not recipients:
            continue
        recipient = recipients[min(1, len(recipients) - 1)]

        msg, label = build_hard_negative(
            idx=file_index,
            sender_email=sender_email,
            sender_name=sender_name,
            recipient_email=recipient,
            template=tmpl,
        )
        out_path = OUTPUT_DIR / label["filename"]
        with open(out_path, "wb") as fh:
            fh.write(msg.as_bytes())

        all_labels.append(label)
        print(f"  [{label['label']:11s}] {label['filename']}")
        file_index += 1

    # ── LABELS FILE ────────────────────────────────────────────────────────
    attack_count = sum(1 for l in all_labels if l["label"] == "attack")
    legit_count  = sum(1 for l in all_labels if l["label"] == "legitimate")

    output = {
        "total":           len(all_labels),
        "attack_count":    attack_count,
        "legitimate_count": legit_count,
        "note": (
            "Simulated registration dates are assigned; "
            "authentication headers are synthetic test fixtures. "
            "Attack and legitimate records are kept in this file "
            "so results can be reported separately."
        ),
        "labels": all_labels,
    }

    with open(LABELS_FILE, "w", encoding="utf-8") as fh:
        json.dump(output, fh, indent=4)

    print("\n" + "=" * 50)
    print(f"Total emails generated : {len(all_labels)}")
    print(f"  Attack               : {attack_count}")
    print(f"  Hard negatives       : {legit_count}")
    print(f"Output folder          : {OUTPUT_DIR}")
    print(f"Labels file            : {LABELS_FILE}")


if __name__ == "__main__":
    main()
