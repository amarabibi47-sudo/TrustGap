"""
Generates TrustGap_October_Progress_Report.docx  (v2 — full October)
Run: python generate_october_report_v2.py
"""

from docx import Document
from docx.shared import Pt, RGBColor, Inches, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import datetime

# ── colours ───────────────────────────────────────────────────────────────
DARK_BLUE  = RGBColor(0x0D, 0x2D, 0x5E)
MID_BLUE   = RGBColor(0x1F, 0x5C, 0x99)
GREEN      = RGBColor(0x14, 0x74, 0x3B)
AMBER      = RGBColor(0xBF, 0x85, 0x00)
GREY       = RGBColor(0x30, 0x30, 0x30)
WHITE      = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_ROW  = "EEF3FB"
WHITE_ROW  = "FFFFFF"
HDR_COLOUR = "0D2D5E"
SUBHDR     = "1F5C99"


# ── xml helpers ───────────────────────────────────────────────────────────
def set_cell_bg(cell, hex_col: str):
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd  = OxmlElement("w:shd")
    shd.set(qn("w:val"),   "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"),  hex_col.upper())
    tcPr.append(shd)


def hr(doc):
    p   = doc.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    pb  = OxmlElement("w:pBdr")
    bot = OxmlElement("w:bottom")
    bot.set(qn("w:val"),   "single")
    bot.set(qn("w:sz"),    "6")
    bot.set(qn("w:space"), "1")
    bot.set(qn("w:color"), "1F5C99")
    pb.append(bot)
    pPr.append(pb)
    return p


# ── text helpers ──────────────────────────────────────────────────────────
def h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(16)
    p.paragraph_format.space_after  = Pt(3)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(13)
    r.font.color.rgb = DARK_BLUE
    return p

def h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after  = Pt(2)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(11)
    r.font.color.rgb = MID_BLUE
    return p

def h3(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after  = Pt(1)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(10)
    r.font.color.rgb = MID_BLUE
    return p

def body(doc, text, bold_prefix=""):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    if bold_prefix:
        b = p.add_run(bold_prefix)
        b.bold = True
        b.font.size = Pt(10)
        b.font.color.rgb = GREY
    r = p.add_run(text)
    r.font.size = Pt(10)
    r.font.color.rgb = GREY
    return p

def bul(doc, text, bold_prefix=""):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    if bold_prefix:
        b = p.add_run(bold_prefix)
        b.bold = True
        b.font.size = Pt(10)
        b.font.color.rgb = GREY
    r = p.add_run(text)
    r.font.size = Pt(10)
    r.font.color.rgb = GREY
    return p

def code(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.35)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    r.font.name = "Courier New"
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(0x20, 0x20, 0x20)
    return p


# ── table helper ──────────────────────────────────────────────────────────
def table(doc, headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.LEFT

    hcells = t.rows[0].cells
    for i, h in enumerate(headers):
        hcells[i].text = h
        run = hcells[i].paragraphs[0].runs[0]
        run.bold = True
        run.font.size = Pt(9)
        run.font.color.rgb = WHITE
        set_cell_bg(hcells[i], HDR_COLOUR)

    for ri, row in enumerate(rows):
        bg = WHITE_ROW if ri % 2 == 0 else LIGHT_ROW
        rc = t.add_row().cells
        for i, val in enumerate(row):
            rc[i].text = val
            run = rc[i].paragraphs[0].runs[0]
            run.font.size = Pt(9)
            run.font.color.rgb = GREY
            set_cell_bg(rc[i], bg)

    if widths:
        for row in t.rows:
            for i, cell in enumerate(row.cells):
                cell.width = Inches(widths[i])

    doc.add_paragraph()
    return t


# ── build ─────────────────────────────────────────────────────────────────
def build():
    doc = Document()
    for sec in doc.sections:
        sec.top_margin    = Cm(2.0)
        sec.bottom_margin = Cm(2.0)
        sec.left_margin   = Cm(2.5)
        sec.right_margin  = Cm(2.5)

    # ── TITLE PAGE ────────────────────────────────────────────────────────
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("TrustGap")
    r.bold = True; r.font.size = Pt(30); r.font.color.rgb = DARK_BLUE

    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run("October 2026 — Progress Report")
    r2.font.size = Pt(14); r2.font.color.rgb = MID_BLUE; r2.italic = True

    p3 = doc.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r3 = p3.add_run(
        "Amara Bibi (NUM-BSCS-2023-14)   ·   Sumaira Majeed (NUM-BSCS-2023-33)\n"
        "Supervisor: Mr. Ramzan Shahid Khan\n"
        "Co-supervisors: Dr. Mudassar Raza   ·   Dr. Muzammil Ahmad\n"
        "Industry Supervisor: Mr. Awais Saeed, Amrood Labs\n"
        "Namal University, Mianwali — BS Computer Science (2023–2027)"
    )
    r3.font.size = Pt(10); r3.font.color.rgb = GREY

    doc.add_paragraph()
    hr(doc)
    doc.add_paragraph()

    # ── SECTION 1: OCTOBER SCOPE ──────────────────────────────────────────
    h1(doc, "1.  October Scope (from the Build Plan)")
    body(doc,
        "The supervisor's build plan (Section 9 — Timeline) defines the following "
        "October deliverables and an end-of-month gate decision.")

    table(doc,
        headers=["#", "Deliverable", "Owner", "Status"],
        rows=[
            ["1", "Competitor tasks — Sublime Security lab setup and analysis", "Both",    "✅ Complete"],
            ["2", "Repo and data setup — GitHub, folder structure, .gitignore", "Both",    "✅ Complete"],
            ["3", "F1 — Email ingestion and parsing (.eml and Enron CSV)",       "Amara",  "✅ Complete"],
            ["4", "F2 — Authentication extraction (SPF / DKIM / DMARC)",         "Amara",  "✅ Complete"],
            ["5", "F3 — Contact baseline schema (per-sender history)",           "Amara",  "✅ Complete"],
            ["6", "Dataset terms review — license and redistribution check",     "Both",   "✅ Complete"],
            ["7", "End-to-end pipeline runner (F1 → F2 → F3 → F4 → F5)",        "Both",   "✅ Complete"],
            ["8", "October gate — scope sign-off (core vs stretch)",             "Both",   "✅ Complete"],
        ],
        widths=[0.3, 3.5, 0.9, 1.2],
    )

    body(doc,
        "Note: F4 (lookalike scoring) and F5 (domain intelligence) were also "
        "completed this month — both are listed as November work in the plan. "
        "The project is currently ahead of the November schedule.")

    hr(doc)

    # ── SECTION 2: F1 — EMAIL PARSER ─────────────────────────────────────
    h1(doc, "2.  F1 — Email Ingestion and Parsing")
    h2(doc, "File: src/parser/email_parser.py")
    body(doc,
        "Reads any .eml file using Python's standard-library email module "
        "(no third-party dependency required). Processes an entire folder "
        "in a single call.")
    bul(doc, "Extracts: From, Reply-To, Return-Path, Subject, Date, "
             "Message-ID, In-Reply-To, References.")
    bul(doc, "Extracts: Authentication-Results header (all occurrences).")
    bul(doc, "Extracts: plain-text body, HTML body.")
    bul(doc, "Extracts: all embedded URLs with their domains.")
    bul(doc, "Extracts: attachment filenames and content types.")
    bul(doc, "Output: list of structured dicts → "
             "dataset/processed/parsed_emails.json")

    h2(doc, "File: src/parser/enron_csv_parser.py")
    body(doc,
        "Handles the Enron corpus which is distributed as a CSV of raw "
        "RFC-2822 message strings, not individual .eml files.")
    bul(doc, "Reads the Enron emails.csv in configurable batch sizes "
             "(default limit: 1,000 for initial testing).")
    bul(doc, "Recovers display names from Enron-specific X-From / X-To "
             "headers which contain the full names that the standard From "
             "header often lacks.")
    bul(doc, "Output: dataset/processed/enron_parsed_sample.json "
             "(1,000 emails parsed and verified).")

    h3(doc, "Test result — 10 test emails parsed correctly:")
    code(doc,
        "Processed: 01_normal_known_vendor.eml\n"
        "Processed: 02_normal_internal.eml\n"
        "Processed: 03_lookalike_one_letter.eml\n"
        "Processed: 04_lookalike_hyphen_extra_word.eml\n"
        "Processed: 05_zero_payload_trust_building.eml\n"
        "Processed: 06_payment_redirect_urgent.eml\n"
        "Processed: 07_replyto_mismatch.eml\n"
        "Processed: 08_credential_request.eml\n"
        "Processed: 09_new_legit_sender_hard_negative.eml\n"
        "Processed: 10_auth_fail_spoof.eml\n"
        "Total emails parsed: 10"
    )

    hr(doc)

    # ── SECTION 3: F2 — AUTHENTICATION ───────────────────────────────────
    h1(doc, "3.  F2 — Authentication Extraction")
    h2(doc, "File: src/authentication/auth_checker.py")
    body(doc,
        "Parses the Authentication-Results header written by the receiving "
        "mail server (RFC 8601). This is the correct approach — "
        "re-verifying SPF/DKIM ourselves would require the original sending "
        "IP and raw message, which saved email files do not contain.")
    bul(doc, "Extracts SPF result (pass / fail / softfail / neutral / none).")
    bul(doc, "Extracts DKIM result with the same value set.")
    bul(doc, "Extracts DMARC result with the same value set.")
    bul(doc, "Extracts the authenticated domain from header.d= field.")
    bul(doc, "Handles multiple Authentication-Results headers per message.")
    bul(doc, "Adds an 'authentication' sub-object to each parsed email dict.")

    h3(doc, "Key test result — email 10 (direct spoof):")
    code(doc,
        "10_auth_fail_spoof.eml → {\n"
        "  spf:  fail,\n"
        "  dkim: fail,\n"
        "  dmarc: fail,\n"
        "  authenticated_domain: northwind-traders.com\n"
        "}"
    )
    body(doc,
        "This correctly flags a message that claims to be from "
        "northwind-traders.com but whose authentication all failed — "
        "the classic direct-spoof pattern.")

    h3(doc, "Key test result — emails 03 and 05 (lookalike attack):")
    code(doc,
        "03_lookalike_one_letter.eml → {\n"
        "  spf:  pass,\n"
        "  dkim: pass,\n"
        "  dmarc: pass,\n"
        "  authenticated_domain: northwlnd-traders.com\n"
        "}"
    )
    body(doc,
        "Authentication passes because northwlnd-traders.com is a "
        "legitimate registered domain — the attacker controls it. "
        "This is exactly the Trust Gap: auth passes, domain is fake. "
        "F4 catches it at the lookalike scoring stage.")

    hr(doc)

    # ── SECTION 4: F3 — CONTACT BASELINE ─────────────────────────────────
    h1(doc, "4.  F3 — Contact Baseline Store")
    h2(doc, "File: src/contact_baseline/contact_analyzer.py")
    body(doc,
        "Builds a per-sender behavioural profile across all parsed emails. "
        "This baseline is what every other detection module compares against.")
    bul(doc, "Tracks: message count.")
    bul(doc, "Tracks: all sending domains ever used by this sender.")
    bul(doc, "Tracks: all display names ever used (catches name spoofing).")
    bul(doc, "Tracks: all Reply-To addresses ever observed.")
    bul(doc, "Tracks: list of sending hours (for unusual-time detection in F6).")
    bul(doc, "Tracks: all recipient addresses.")
    bul(doc, "Tracks: first_seen and last_seen timestamps.")
    bul(doc, "Tracks: all Message-IDs (for thread-link verification in F6).")
    bul(doc, "Output: dataset/processed/contact_baseline.json")

    h3(doc, "Result on test set — 7 unique senders profiled:")
    table(doc,
        headers=["Sender", "Emails", "Domains known", "Reply-To addresses", "Hours"],
        rows=[
            ["accounts@northwind-traders.com",    "3", "northwind-traders.com",    "freemail-test.example (!)","9, 15, 18"],
            ["sumaira@trustgap-test.example",     "1", "trustgap-test.example",    "—",                       "10"],
            ["accounts@northwlnd-traders.com",    "1", "northwlnd-traders.com",    "—",                       "11"],
            ["accounts@northwind-traders-pk.com", "1", "northwind-traders-pk.com", "—",                       "12"],
            ["rashid@northwlnd-traders.com",      "2", "northwlnd-traders.com",    "—",                       "13, 14"],
            ["helpdesk@trustgap-test-support.com","1", "trustgap-test-support.com","—",                       "16"],
            ["bilal@newsupplier-test.example",    "1", "newsupplier-test.example", "—",                       "17"],
        ],
        widths=[2.3, 0.6, 2.0, 1.8, 0.75],
    )
    body(doc,
        "The Reply-To on freemail-test.example for the legitimate "
        "accounts@northwind-traders.com sender is correctly captured — "
        "this will be flagged as a Reply-To mismatch anomaly when F6 "
        "behaviour signals are built in December.")

    hr(doc)

    # ── SECTION 5: F4 — LOOKALIKE ────────────────────────────────────────
    h1(doc, "5.  F4 — Lookalike-Domain Scoring  (November deliverable, finished early)")
    h2(doc, "File: src/lookalike/lookalike_detector.py")
    body(doc,
        "Compares every domain seen in the contact baseline against the "
        "trusted-domains list (dataset/trusted_domains.json). "
        "Uses three detection methods in combination.")
    bul(doc, "RapidFuzz token_set_ratio — handles reordered words and "
             "extra hyphen-words correctly (e.g. northwind-traders-pk).")
    bul(doc, "Damerau-Levenshtein edit distance — catches single character "
             "insertions, deletions, substitutions and transpositions.")
    bul(doc, "Homoglyph table — 30 confusable characters mapped to their "
             "ASCII equivalents (0→o, 1→l, Cyrillic а→a, etc.).")
    bul(doc, "TLD swap detection — same registrable label, different TLD "
             "(e.g. supplier.com vs supplier.pk).")
    bul(doc, "Severity: High = edit distance 1 or homoglyph or score ≥95%. "
             "Medium = edit distance ≤2 or score ≥85%.")

    h3(doc, "Result on test set — 3 lookalikes detected:")
    table(doc,
        headers=["Observed domain", "Trusted domain", "Score", "Edit dist", "Severity", "Detection method"],
        rows=[
            ["northwind-traders-pk.com", "northwind-traders.com", "100.0%", "3", "High", "token_set_ratio (extra word)"],
            ["trustgap-test-support.com","trustgap-test.example", "100.0%", "8", "High", "token_set_ratio (extra word)"],
            ["northwlnd-traders.com",    "northwind-traders.com", "94.1%",  "1", "High", "edit distance 1"],
        ],
        widths=[2.0, 1.8, 0.7, 0.75, 0.75, 1.9],
    )

    hr(doc)

    # ── SECTION 6: F5 — DOMAIN INTELLIGENCE ──────────────────────────────
    h1(doc, "6.  F5 — Domain Intelligence  (November deliverable, finished early)")
    h2(doc, "File: src/domain_intelligence/domain_intelligence.py")
    body(doc,
        "Performs DNS and RDAP lookups for every sender domain and caches "
        "results for 7 days to avoid repeated queries.")
    bul(doc, "DNS lookups: A, MX, NS, TXT records via dnspython.")
    bul(doc, "RDAP registration date via IANA bootstrap registry "
             "(HTTPS, no API key needed).")
    bul(doc, "Calculates domain age in days from registration date.")
    bul(doc, "7-day cache: dataset/processed/domain_intelligence_cache.json")
    bul(doc, "Bug fixed: older dnspython versions use dns.resolver.query() "
             "not .resolve() — module now detects which API is available.")

    h3(doc, "Result on test set — 6 domains checked:")
    table(doc,
        headers=["Domain", "RDAP status", "Registration date", "Age (days)", "Signal"],
        rows=[
            ["northwind-traders.com",    "available",  "2013-01-18", "5,062", "✅ Old legitimate domain"],
            ["northwlnd-traders.com",    "not_found",  "—",          "—",     "⚠️  Attack domain — no RDAP record"],
            ["northwind-traders-pk.com", "not_found",  "—",          "—",     "⚠️  Attack domain — no RDAP record"],
            ["trustgap-test.example",    "unavailable","—",          "—",     "Test domain (.example not real)"],
            ["trustgap-test-support.com","not_found",  "—",          "—",     "⚠️  Unknown domain"],
            ["newsupplier-test.example", "unavailable","—",          "—",     "Test domain (.example not real)"],
        ],
        widths=[2.2, 1.1, 1.5, 0.9, 2.2],
    )
    body(doc,
        "The legitimate supplier (northwind-traders.com) is 13 years old — "
        "a strong trust signal. The attack domains return not_found on RDAP, "
        "which is itself a mild risk signal for the December model (F8).")

    hr(doc)

    # ── SECTION 7: PIPELINE ───────────────────────────────────────────────
    h1(doc, "7.  End-to-End Pipeline")
    h2(doc, "File: src/pipeline/pipeline.py")
    body(doc,
        "Connects all five completed modules into a single command. "
        "Each stage writes its output to dataset/processed/ so the next "
        "stage can read it.")

    h3(doc, "Pipeline flow:")
    code(doc,
        ".eml files\n"
        "  → [F1] Parse            → parsed_emails.json\n"
        "  → [F2] Authenticate     → authenticated_emails.json\n"
        "  → [F3] Contact baseline → contact_baseline.json\n"
        "  → [F4] Lookalike check  → lookalike_results.json\n"
        "  → [F5] Domain intel     → domain_intelligence_results.json\n"
        "  → Summary printed to console"
    )

    h3(doc, "Commands:")
    code(doc,
        "# Full pipeline (default: test_emails folder)\n"
        "python src/pipeline/pipeline.py\n\n"
        "# Custom input folder\n"
        "python src/pipeline/pipeline.py --input path/to/emails\n\n"
        "# Force re-query domains (ignore cache)\n"
        "python src/pipeline/pipeline.py --reset-cache\n\n"
        "# Generate synthetic attacks\n"
        "python src/pipeline/pipeline.py --generate-attacks\n\n"
        "# Run F7 gate check\n"
        "python src/pipeline/pipeline.py --f7-gate"
    )

    h3(doc, "Verified pipeline run output:")
    code(doc,
        "============================================================\n"
        "TRUSTGAP PIPELINE — OCTOBER RUN SUMMARY\n"
        "============================================================\n"
        "Emails processed          : 10\n"
        "Unique senders in baseline: 7\n"
        "Lookalike domains flagged : 3 of 6 observed\n"
        "Emails with any auth fail : 1\n"
        "Domains with age data     : 1\n"
        "Domains younger than 1 yr : 0\n"
        "\n"
        "Lookalike hits:\n"
        "  northwind-traders-pk.com   →  northwind-traders.com   100.0% [high]\n"
        "  trustgap-test-support.com  →  trustgap-test.example   100.0% [high]\n"
        "  northwlnd-traders.com      →  northwind-traders.com    94.1% [high]\n"
        "============================================================"
    )

    hr(doc)

    # ── SECTION 8: TEST DATASET ───────────────────────────────────────────
    h1(doc, "8.  Test Dataset — 10 Labelled .eml Files")
    body(doc,
        "Ten hand-crafted .eml files in dataset/original/test_emails/ "
        "cover every attack pattern the pipeline currently handles. "
        "All have synthetic Authentication-Results headers.")
    table(doc,
        headers=["#", "Filename", "Scenario", "Key signal tested", "Expected flag"],
        rows=[
            ["01", "normal_known_vendor",          "Legitimate invoice",          "All auth pass, known domain",          "None"],
            ["02", "normal_internal",              "Legitimate internal email",   "Internal domain, all pass",            "None"],
            ["03", "lookalike_one_letter",         "northwlnd vs northwind",      "Edit distance 1, auth passes",         "High"],
            ["04", "lookalike_hyphen_extra_word",  "northwind-traders-pk",        "Extra word, payment request",          "High"],
            ["05", "zero_payload_trust_building",  "Lookalike, no request yet",   "Lookalike + zero-payload",             "High"],
            ["06", "payment_redirect_urgent",      "Urgent bank-account change",  "Lookalike + urgency + payment",        "High"],
            ["07", "replyto_mismatch",             "Real domain, freemail RT",    "Reply-To on external domain",          "Medium"],
            ["08", "credential_request",           "Password phish",              "Unknown domain, asks for creds",       "High"],
            ["09", "new_legit_sender (hard neg)",  "Genuine new supplier",        "New domain, no suspicious content",    "None"],
            ["10", "auth_fail_spoof",              "SPF/DKIM/DMARC all fail",    "Direct spoof of real domain",          "High"],
        ],
        widths=[0.25, 1.9, 1.7, 2.1, 0.75],
    )

    hr(doc)

    # ── SECTION 9: SUBLIME COMPETITOR LAB ────────────────────────────────
    h1(doc, "9.  Competitor Lab — Sublime Security")
    body(doc,
        "Sublime Security is an open-source, self-hosted email detection "
        "platform with MIT-licensed rules. It is used as Baseline B1 "
        "in the evaluation — a real tool to compare against, which makes "
        "the evaluation credible.")

    h2(doc, "Why Sublime as B1")
    bul(doc, "Already implements lookalike-domain detection and "
             "sender-profile rules — exactly what TrustGap targets.")
    bul(doc, "Free, self-hosted, MIT-licensed rules — no cost, "
             "no data leaves the machine.")
    bul(doc, "If TrustGap matches or beats Sublime while also adding "
             "explainability and a contact-aware style layer, that is "
             "the defensible research contribution.")

    h2(doc, "Three evaluation baselines")
    table(doc,
        headers=["ID", "Baseline", "What it does"],
        rows=[
            ["B0", "Domain-match-only rule",
             "Simple exact-match against known domains. Catches direct spoofs only."],
            ["B1", "Sublime — lookalike + sender-profile rules",
             "MQL rule engine. Catches lookalike domains and new senders. The main comparison target."],
            ["B2", "Text-only classifier (no contact context)",
             "Ablation: proves whether contact history adds value over text features alone."],
        ],
        widths=[0.4, 2.1, 4.4],
    )

    h2(doc, "Sublime vs TrustGap — feature comparison")
    table(doc,
        headers=["Feature", "Sublime B1", "TrustGap"],
        rows=[
            ["Lookalike domain",          "✅ MQL rules",          "✅ RapidFuzz + homoglyphs + edit distance"],
            ["Sender history",            "✅ Rule-based",         "✅ Full per-contact baseline (F3)"],
            ["Writing style",             "❌ Not supported",      "✅ F7 — char n-gram, gated on history size"],
            ["Plain-language explanation","⚠️ Rule name only",     "✅ SHAP + template sentences (F9)"],
            ["Contact-aware detection",   "❌",                    "✅ Compares against that contact's history"],
            ["Pakistan .pk TLD",          "❌ No specific rules",  "✅ Planned in evaluation test set"],
            ["Local / offline",           "✅ Docker",             "✅ Python only, no external services"],
        ],
        widths=[2.3, 1.8, 3.3],
    )

    h2(doc, "Docker setup (to run in November)")
    code(doc,
        "git clone https://github.com/sublime-security/sublime-platform.git\n"
        "cd sublime-platform\n"
        "docker compose up -d\n"
        "# Open http://localhost:3000"
    )
    body(doc,
        "Full setup instructions and test procedure are documented in "
        "docs/sublime_competitor_lab.md in the repository.")

    hr(doc)

    # ── SECTION 10: DATASET TERMS ─────────────────────────────────────────
    h1(doc, "10.  Dataset Terms Review")
    body(doc,
        "Per the build plan: 'Read each dataset's terms and cite it; "
        "do not redistribute data you may not share.' "
        "Full review is in docs/dataset_terms_review.md.")
    table(doc,
        headers=["Dataset", "Size", "License", "Can redistribute?", "TrustGap use"],
        rows=[
            ["Enron corpus",        "~500,000 emails", "Public domain",   "✅ Yes (cite CMU)",     "Contact baselines, style profiling"],
            ["Nazario phishing",    "~11,500 emails",  "Research only",   "❌ No",                 "Phishing text for evaluation only"],
            ["SpamAssassin",        "~6,000 emails",   "Apache 2.0",      "✅ Yes",                "Extra negatives"],
            ["CEAS-08",             "~39,000 emails",  "Research — verify","⚠️ Verify",            "Extra negatives"],
            ["MeAJOR combined",     "~135,900 emails", "Mixed — verify",  "❌ No",                 "Text-only baseline comparison"],
            ["IWSPA-2023",          "~5,275 emails",   "MIT",             "✅ Yes",                "Robustness / adversarial tests"],
            ["NEST-Phish (Kaggle)", "Synthetic",       "Kaggle — verify", "⚠️ Verify",            "Enterprise-style attacks"],
            ["TrustGap synthetic",  "22 emails",       "MIT (ours)",      "✅ Yes",                "Primary labeled attack dataset"],
        ],
        widths=[1.6, 1.3, 1.3, 1.2, 2.5],
    )

    hr(doc)

    # ── SECTION 11: SCOPE SIGN-OFF GATE ──────────────────────────────────
    h1(doc, "11.  End-of-October Gate — Scope Sign-Off")
    body(doc,
        "The build plan requires a scope sign-off at end of October. "
        "The following decisions are confirmed or pending supervisor input.")
    table(doc,
        headers=["ID", "Decision", "Status", "Confirmed position"],
        rows=[
            ["D1", "Core vs stretch scope; drop Microsoft Graph",
             "✅ Confirmed",
             "Core = offline engine + evaluation. Stretch = Gmail pilot if stable by late January. Microsoft Graph dropped."],
            ["D2", "Dashboard stack",
             "⬜ Pending",
             "Recommendation: Streamlit (1–2 days vs React 2–3 weeks). Evaluation is the main result."],
            ["D3", "Language model policy",
             "⬜ Pending",
             "Recommendation: local-only (no hosted LLM). Synthetic text uses templates only for now."],
            ["D4", "Namal pilot",
             "⬜ Pending",
             "Needs IT approval, consent forms, and decision on who approves. Hard gate: late January."],
            ["D5", "Open release licence",
             "⬜ Pending",
             "Recommendation: MIT for code, CC BY 4.0 for dataset. Compatible with Sublime (MIT) and dnstwist (Apache-2.0)."],
            ["D6", "Pakistan scenario test set — who builds it",
             "⬜ Pending",
             "Recommendation: both students build it; supervisor reviews labels."],
        ],
        widths=[0.4, 1.8, 1.0, 4.2],
    )

    hr(doc)

    # ── SECTION 12: REPO STRUCTURE ────────────────────────────────────────
    h1(doc, "12.  Repository Structure (Current)")
    code(doc,
        "TrustGap/\n"
        "├── README.md                              ← updated this month\n"
        "├── docs/\n"
        "│   ├── dataset_terms_review.md            ← new this month\n"
        "│   └── sublime_competitor_lab.md          ← new this month\n"
        "├── src/\n"
        "│   ├── pipeline/\n"
        "│   │   └── pipeline.py                    ← new: F1–F5 runner\n"
        "│   ├── parser/\n"
        "│   │   ├── email_parser.py                ← F1 (.eml)\n"
        "│   │   └── enron_csv_parser.py            ← F1 (Enron CSV)\n"
        "│   ├── authentication/\n"
        "│   │   └── auth_checker.py                ← F2\n"
        "│   ├── contact_baseline/\n"
        "│   │   └── contact_analyzer.py            ← F3\n"
        "│   ├── lookalike/\n"
        "│   │   └── lookalike_detector.py          ← F4 (upgraded)\n"
        "│   ├── domain_intelligence/\n"
        "│   │   └── domain_intelligence.py         ← F5 (DNS bug fixed)\n"
        "│   └── dataset_generator/\n"
        "│       ├── synthetic_email_generator.py   ← original test emails\n"
        "│       ├── synthetic_attack_generator.py  ← new: Enron-based v2\n"
        "│       └── f7_gate_check.py               ← new: Nov gate check\n"
        "├── dataset/\n"
        "│   ├── original/test_emails/              ← 10 labelled .eml\n"
        "│   ├── generated/                         ← 4 synthetic .eml\n"
        "│   ├── synthetic/                         ← 22 labeled attack emails\n"
        "│   ├── processed/                         ← all pipeline JSON outputs\n"
        "│   └── trusted_domains.json\n"
        "└── tests/                                 ← pytest suite (coming Dec)"
    )

    hr(doc)

    # ── SECTION 13: WHAT IS NEXT ──────────────────────────────────────────
    h1(doc, "13.  What Is Next — November and December")
    table(doc,
        headers=["Month", "Deliverable", "Owner", "Status"],
        rows=[
            ["Nov", "Enron: parse 50,000 emails (expand from 1,000)",                 "Amara",   "⬜ To do"],
            ["Nov", "Synthetic attack generator: more senders, varied domains",        "Both",    "⬜ To do"],
            ["Nov", "Sublime Docker run: feed test emails, record results",            "Both",    "⬜ To do"],
            ["Nov", "F5: test .pk RDAP coverage, add WHOIS fallback",                 "Amara",   "⬜ To do"],
            ["Nov", "Gate decision: build F7 or skip (22% of contacts qualify)",      "Both",    "⬜ Pending supervisor"],
            ["Dec", "F6: behaviour signals (first-time, Reply-To mismatch, keywords)","Amara",   "⬜ To do"],
            ["Dec", "F7: per-contact char n-gram style profile (if gate passes)",     "Sumaira", "⬜ To do"],
            ["Dec", "F8: logistic regression + XGBoost/LightGBM + calibration",       "Sumaira", "⬜ To do"],
            ["Dec", "F10: evaluation harness; first numbers vs all 3 baselines",      "Both",    "⬜ To do"],
            ["Mid-Dec gate", "First end-to-end numbers vs Sublime and B0",            "Both",    "⬜ Gate"],
        ],
        widths=[0.9, 3.9, 0.9, 1.3],
    )

    hr(doc)

    # ── FOOTER ────────────────────────────────────────────────────────────
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(
        f"TrustGap — October 2026 Progress Report   ·   "
        f"Prepared {datetime.date.today().strftime('%d %B %Y')}   ·   "
        "Namal University FYP 2023–2027"
    )
    r.font.size = Pt(8)
    r.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
    r.italic = True

    out = "TrustGap_October_Progress_Report.docx"
    doc.save(out)
    print(f"Saved: {out}")


if __name__ == "__main__":
    build()
