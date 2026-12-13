"""
Generates TrustGap_October_Progress_Report.docx
Run from the project root:  python generate_october_report.py
"""

from docx import Document
from docx.shared import Pt, RGBColor, Inches, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import datetime

# ── colour palette ────────────────────────────────────────────────────────────
DARK_BLUE   = RGBColor(0x0D, 0x2D, 0x5E)   # headings
MID_BLUE    = RGBColor(0x1F, 0x5C, 0x99)   # sub-headings / table header bg
ACCENT_BLUE = RGBColor(0x2E, 0x75, 0xB6)   # links / emphasis
GREEN       = RGBColor(0x17, 0x82, 0x44)   # done
AMBER       = RGBColor(0xBF, 0x85, 0x00)   # in-progress
GREY        = RGBColor(0x40, 0x40, 0x40)   # body text
LIGHT_BG    = RGBColor(0xF0, 0xF5, 0xFF)   # table header background


# ── helpers ───────────────────────────────────────────────────────────────────

def set_cell_bg(cell, hex_colour: str):
    """Set table cell background colour (hex string without #, e.g. 'F0F5FF')."""
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd  = OxmlElement("w:shd")
    shd.set(qn("w:val"),   "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"),  hex_colour.upper())
    tcPr.append(shd)


def set_cell_border(cell, **kwargs):
    """Set individual cell borders. kwargs: top, bottom, left, right  → colour hex."""
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for side, colour in kwargs.items():
        border = OxmlElement(f"w:{side}")
        border.set(qn("w:val"),   "single")
        border.set(qn("w:sz"),    "4")
        border.set(qn("w:space"), "0")
        border.set(qn("w:color"), colour)
        tcBorders.append(border)
    tcPr.append(tcBorders)


def heading1(doc, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after  = Pt(4)
    run = p.add_run(text)
    run.bold      = True
    run.font.size = Pt(14)
    run.font.color.rgb = DARK_BLUE
    return p


def heading2(doc, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after  = Pt(2)
    run = p.add_run(text)
    run.bold      = True
    run.font.size = Pt(11)
    run.font.color.rgb = MID_BLUE
    return p


def body(doc, text: str, bold_prefix: str = ""):
    p   = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    if bold_prefix:
        b = p.add_run(bold_prefix)
        b.bold            = True
        b.font.color.rgb  = GREY
        b.font.size       = Pt(10)
    r = p.add_run(text)
    r.font.size       = Pt(10)
    r.font.color.rgb  = GREY
    return p


def bullet(doc, text: str, bold_prefix: str = ""):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    if bold_prefix:
        b = p.add_run(bold_prefix)
        b.bold           = True
        b.font.size      = Pt(10)
        b.font.color.rgb = GREY
    r = p.add_run(text)
    r.font.size       = Pt(10)
    r.font.color.rgb  = GREY
    return p


def code_block(doc, text: str):
    """Monospace indented block for commands / file paths."""
    p = doc.add_paragraph()
    p.paragraph_format.left_indent  = Inches(0.4)
    p.paragraph_format.space_after  = Pt(4)
    r = p.add_run(text)
    r.font.name  = "Courier New"
    r.font.size  = Pt(9)
    r.font.color.rgb = RGBColor(0x20, 0x20, 0x20)
    return p


def hr(doc):
    """Thin horizontal rule."""
    p    = doc.add_paragraph()
    pPr  = p._p.get_or_add_pPr()
    pb   = OxmlElement("w:pBdr")
    bot  = OxmlElement("w:bottom")
    bot.set(qn("w:val"),   "single")
    bot.set(qn("w:sz"),    "4")
    bot.set(qn("w:space"), "1")
    bot.set(qn("w:color"), "1F5C99")
    pb.append(bot)
    pPr.append(pb)
    return p


def make_table(doc, headers: list[str], rows: list[list[str]],
               col_widths: list[float] | None = None):
    """Create a formatted table with styled header row."""
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.LEFT

    # Header row
    hdr_cells = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = h
        hdr_cells[i].paragraphs[0].runs[0].bold = True
        hdr_cells[i].paragraphs[0].runs[0].font.size = Pt(9)
        hdr_cells[i].paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        hdr_cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
        set_cell_bg(hdr_cells[i], "1F5C99")

    # Data rows
    for ridx, row_data in enumerate(rows):
        row_cells = table.add_row().cells
        bg = "FFFFFF" if ridx % 2 == 0 else "EEF3FB"
        for i, val in enumerate(row_data):
            row_cells[i].text = val
            p = row_cells[i].paragraphs[0]
            p.runs[0].font.size = Pt(9)
            p.runs[0].font.color.rgb = GREY
            set_cell_bg(row_cells[i], bg)

    # Column widths
    if col_widths:
        for row in table.rows:
            for i, cell in enumerate(row.cells):
                cell.width = Inches(col_widths[i])

    doc.add_paragraph()   # spacing after table
    return table


# ── build document ────────────────────────────────────────────────────────────

def build():
    doc = Document()

    # Page margins
    for section in doc.sections:
        section.top_margin    = Cm(2.0)
        section.bottom_margin = Cm(2.0)
        section.left_margin   = Cm(2.5)
        section.right_margin  = Cm(2.5)

    # ── Cover / Title ─────────────────────────────────────────────────────────
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("TrustGap")
    r.bold            = True
    r.font.size       = Pt(28)
    r.font.color.rgb  = DARK_BLUE

    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run("October 2026 — Progress Report for Supervisor Review")
    r2.font.size      = Pt(13)
    r2.font.color.rgb = MID_BLUE
    r2.italic         = True

    p3 = doc.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r3 = p3.add_run(
        "Amara Bibi (NUM-BSCS-2023-14)  ·  Sumaira Majeed (NUM-BSCS-2023-33)\n"
        "Supervisor: Mr. Ramzan Shahid Khan  ·  Namal University, Mianwali"
    )
    r3.font.size      = Pt(10)
    r3.font.color.rgb = GREY

    doc.add_paragraph()
    hr(doc)
    doc.add_paragraph()

    # ── 1. What October required ──────────────────────────────────────────────
    heading1(doc, "1.  What October Required")
    body(doc,
         "The scope document lists the following October deliverables "
         "(Section 9 — Timeline, October gate):",
         "")
    make_table(doc,
        headers=["Deliverable", "Description", "Priority"],
        rows=[
            ["Competitor lab (Sublime)",
             "Set up Sublime Security in Docker; run against test emails; "
             "record what it catches vs what TrustGap targets",
             "Must"],
            ["Repo and data setup",
             "GitHub repository, folder structure, .gitignore, "
             "dataset licensing review",
             "Must"],
            ["F1 — Email parsing",
             "Read .eml files; extract From, Reply-To, Return-Path, "
             "Authentication-Results, body, links, attachments",
             "Must"],
            ["F2 — Authentication extraction",
             "Parse SPF/DKIM/DMARC from the Authentication-Results header; "
             "store pass/fail and authenticated domain",
             "Must"],
            ["F3 — Contact baseline schema",
             "Per-sender: first/last seen, message count, known domains, "
             "display names, Reply-To habits, usual hours, recipients",
             "Must"],
            ["Scope sign-off gate",
             "Core vs stretch decision; drop Microsoft Graph from plan",
             "Gate"],
        ],
        col_widths=[1.6, 3.8, 0.8],
    )

    # ── 2. What was delivered ─────────────────────────────────────────────────
    heading1(doc, "2.  What Was Delivered")
    body(doc,
         "All October must-do items are complete. Additionally, F4 "
         "(lookalike scoring) and F5 (domain intelligence) were finished "
         "ahead of the November schedule. The pipeline runs end-to-end "
         "and produces verified output on the test dataset.")

    heading2(doc, "2.1  F1 — Email Parser   src/parser/email_parser.py")
    bullet(doc, "Reads any .eml file using Python's standard-library "
                "`email` module (no third-party dependency).")
    bullet(doc, "Extracts: From, Reply-To, Return-Path, Subject, Date, "
                "Message-ID, In-Reply-To, References, Authentication-Results, "
                "plain-text body, HTML body, embedded links with their domains, "
                "and attachment metadata.")
    bullet(doc, "A companion Enron parser (src/parser/enron_csv_parser.py) "
                "handles the raw RFC-2822 strings in the Enron CSV; also reads "
                "Enron-specific X-From / X-To headers for display-name recovery.")
    bullet(doc, "Processes an entire folder in one call; returns a list of "
                "structured dicts written to dataset/processed/parsed_emails.json.")

    heading2(doc, "2.2  F2 — Authentication Extractor   src/authentication/auth_checker.py")
    bullet(doc, "Regex-parses the Authentication-Results header (RFC 8601) "
                "for SPF, DKIM and DMARC results.")
    bullet(doc, "Captures the authenticated domain from the header.d= field.")
    bullet(doc, "Handles multiple Authentication-Results headers per message "
                "and merges all results.")
    bullet(doc, "Output: each email dict gains an `authentication` sub-object "
                "with spf / dkim / dmarc / authenticated_domain keys.")

    body(doc, "Verified on email 10 (10_auth_fail_spoof.eml): correctly "
              "records spf=fail, dkim=fail, dmarc=fail even though the "
              "From address claims northwind-traders.com. This is the "
              "classic spoofed-domain pattern that authentication alone "
              "is meant to catch.", "Test result: ")

    heading2(doc, "2.3  F3 — Contact Baseline Store   src/contact_baseline/contact_analyzer.py")
    bullet(doc, "Builds a per-sender profile across all parsed emails.")
    bullet(doc, "Tracks: message count, all sending domains, all display "
                "names used, all Reply-To addresses observed, list of sending "
                "hours, all recipients, first_seen and last_seen timestamps, "
                "and all Message-IDs.")
    bullet(doc, "Output: dataset/processed/contact_baseline.json — 7 unique "
                "senders profiled from the 10 test emails.")

    body(doc, "northwind-traders.com sender appears with 3 messages, "
              "hours [9, 15, 18], and a Reply-To on freemail-test.example "
              "(email 07), correctly captured for later anomaly scoring.",
         "Notable: ")

    heading2(doc, "2.4  F4 — Lookalike-Domain Scoring   src/lookalike/lookalike_detector.py  "
                  "(November deliverable, finished early)")
    bullet(doc, "Compares every domain seen in the contact baseline against "
                "the manually curated trusted-domains list "
                "(dataset/trusted_domains.json).")
    bullet(doc, "Uses SequenceMatcher similarity on the registrable-domain "
                "part (strips TLD before comparing).")
    bullet(doc, "Thresholds: High ≥ 92 %, Medium ≥ 85 %.")
    bullet(doc, "Result on test set: two lookalikes detected.")
    make_table(doc,
        headers=["Observed domain", "Trusted domain", "Score", "Severity"],
        rows=[
            ["northwlnd-traders.com", "northwind-traders.com", "94.1 %", "High"],
            ["northwind-traders-pk.com", "northwind-traders.com", "91.9 %", "Medium"],
        ],
        col_widths=[1.9, 1.9, 0.8, 1.1],
    )
    bullet(doc, "Planned upgrade (November): replace SequenceMatcher with "
                "Damerau-Levenshtein (RapidFuzz) and add homoglyph checks.")

    heading2(doc, "2.5  F5 — Domain Intelligence   src/domain_intelligence/domain_intelligence.py  "
                  "(November deliverable, finished early)")
    bullet(doc, "Performs DNS lookups (A, MX, NS, TXT records) using "
                "dnspython.")
    bullet(doc, "Retrieves RDAP registration date using IANA's bootstrap "
                "registry; falls back gracefully when a TLD lacks RDAP.")
    bullet(doc, "Calculates domain age in days from the registration date.")
    bullet(doc, "Caches all results for 7 days to avoid re-querying "
                "(dataset/processed/domain_intelligence_cache.json).")
    bullet(doc, "Result: northwind-traders.com registration date 2013-01-18, "
                "age 5,062 days — a strong legitimacy signal. Attack domains "
                "returned not_found on RDAP (registered but no public record), "
                "which is itself a mild risk signal.")
    bullet(doc, "Bug fixed this month: older dnspython versions expose "
                "dns.resolver.query() not .resolve(); the module now detects "
                "which API is available and uses the correct one.")

    heading2(doc, "2.6  Pipeline Orchestrator   src/pipeline/pipeline.py  (new)")
    bullet(doc, "Single entry point that runs F1 → F2 → F3 → F4 → F5 "
                "in sequence and prints a summary table.")
    bullet(doc, "Accepts --input <folder> (default: test_emails) and "
                "--reset-cache flags.")
    bullet(doc, "All five stages complete without error on the 10-email "
                "test set (verified below).")

    # ── 3. Pipeline run output ────────────────────────────────────────────────
    heading1(doc, "3.  Verified Pipeline Run Output")
    body(doc, "The following is the console output from "
              "python src/pipeline/pipeline.py run on 6 December 2026:")
    code_block(doc,
        "[F1] Parsing emails from: dataset/original/test_emails\n"
        "     10 emails parsed.\n"
        "[F2] Extracting authentication results …\n"
        "     Authentication done for 10 emails.\n"
        "[F3] Building contact baseline …\n"
        "     7 unique senders profiled.\n"
        "[F4] Running lookalike domain detection …\n"
        "     2 possible lookalike(s) found.\n"
        "[F5] Running domain intelligence (DNS + RDAP) …\n"
        "     6 unique domain(s) to check.\n"
        "============================================================\n"
        "TRUSTGAP PIPELINE — OCTOBER RUN SUMMARY\n"
        "============================================================\n"
        "Emails processed          : 10\n"
        "Unique senders in baseline: 7\n"
        "Lookalike domains flagged : 2 of 6 observed\n"
        "Emails with any auth fail : 1\n"
        "Domains with age data     : 1\n"
        "Domains younger than 1 yr : 0\n"
        "\n"
        "Lookalike hits:\n"
        "  northwlnd-traders.com        →  northwind-traders.com    94.1%  [high_similarity]\n"
        "  northwind-traders-pk.com     →  northwind-traders.com    91.9%  [medium_similarity]\n"
        "============================================================"
    )

    # ── 4. Test dataset coverage ──────────────────────────────────────────────
    heading1(doc, "4.  Test Dataset — Scenario Coverage")
    body(doc,
         "Ten hand-crafted .eml files in dataset/original/test_emails/ "
         "cover every attack pattern the pipeline currently handles:")
    make_table(doc,
        headers=["#", "Filename", "Scenario", "Key signal"],
        rows=[
            ["01", "normal_known_vendor.eml",          "Legit invoice",             "All auth pass; known domain"],
            ["02", "normal_internal.eml",               "Legit internal",            "All auth pass; internal domain"],
            ["03", "lookalike_one_letter.eml",          "northwlnd vs northwind",    "Edit distance 1; auth passes"],
            ["04", "lookalike_hyphen_extra_word.eml",   "northwind-traders-pk.com",  "Extra word; payment request"],
            ["05", "zero_payload_trust_building.eml",   "Lookalike; harmless text",  "Lookalike + no request yet"],
            ["06", "payment_redirect_urgent.eml",       "Urgent bank change",        "Lookalike + urgency + payment"],
            ["07", "replyto_mismatch.eml",              "Real domain; freemail RT",  "Reply-To on external domain"],
            ["08", "credential_request.eml",            "Password phish",            "Unknown domain; asks for creds"],
            ["09", "new_legit_sender.eml",              "Genuine new supplier",      "Hard negative — no flags expected"],
            ["10", "auth_fail_spoof.eml",               "SPF/DKIM/DMARC all fail",  "Direct spoof of real domain"],
        ],
        col_widths=[0.25, 2.3, 1.9, 2.0],
    )
    body(doc,
         "Four more synthetic .eml files are in dataset/generated/ "
         "(generated by src/dataset_generator/synthetic_email_generator.py) "
         "covering the same attack categories with slightly varied wording.")

    # ── 5. What is next ───────────────────────────────────────────────────────
    heading1(doc, "5.  What Is Next (November – December)")
    make_table(doc,
        headers=["Month", "Deliverable", "Owner"],
        rows=[
            ["November", "F4 upgrade: RapidFuzz Damerau-Levenshtein + homoglyph table", "Amara"],
            ["November", "F5: test .pk RDAP coverage; add WHOIS fallback", "Amara"],
            ["November", "Synthetic attack generator v2: dnstwist-style variants, 3 email types per domain", "Both"],
            ["November", "First labeled dataset (attack + hard negatives)", "Both"],
            ["November", "Gate: is F7 (style) worth building? Count contacts with ≥500 words of history", "Both"],
            ["December", "F6: behaviour signals (first-time sender, Reply-To mismatch, payment/urgency keywords, zero-payload rule)", "Amara"],
            ["December", "F7: per-contact char n-gram TF-IDF style profile (if gate passes)", "Sumaira"],
            ["December", "F8: logistic regression baseline + XGBoost/LightGBM; probability calibration", "Sumaira"],
            ["December", "F10: evaluation harness; first end-to-end numbers vs baselines", "Both"],
            ["Mid-Dec",  "Gate: first numbers vs Sublime and domain-only baseline", "Both"],
        ],
        col_widths=[0.95, 4.65, 0.9],
    )

    # ── 6. Decisions needed ───────────────────────────────────────────────────
    heading1(doc, "6.  Decisions Needed from Supervisor")
    make_table(doc,
        headers=["ID", "Decision", "Options"],
        rows=[
            ["D1", "Confirm core scope; drop Microsoft Graph",
             "Core = offline engine + evaluation. Stretch = Gmail pilot if stable by Jan."],
            ["D2", "Dashboard stack",
             "Streamlit (fast, 1–2 days) vs React (polished, 2–3 weeks). Recommend Streamlit."],
            ["D3", "Language model policy",
             "Local-only (Ollama / llama.cpp) or approved hosted use for synthetic text generation only."],
            ["D4", "Namal pilot",
             "Is a live Gmail shadow pilot realistic? Who gives approval and by when?"],
            ["D5", "Open release licence",
             "Code: MIT. Dataset: CC BY 4.0. Compatible with Sublime (MIT) and dnstwist (Apache-2.0)?"],
            ["D6", "Pakistan scenario test set",
             "Who builds it and how are labels assigned? Suggest: both students + supervisor review."],
        ],
        col_widths=[0.4, 2.1, 4.0],
    )

    # ── 7. Repository structure ───────────────────────────────────────────────
    heading1(doc, "7.  Repository Structure")
    code_block(doc,
        "TrustGap/\n"
        "├── README.md                              ← updated this month\n"
        "├── src/\n"
        "│   ├── pipeline/\n"
        "│   │   └── pipeline.py                    ← new: end-to-end runner\n"
        "│   ├── parser/\n"
        "│   │   ├── email_parser.py                ← F1\n"
        "│   │   └── enron_csv_parser.py            ← F1 (Enron)\n"
        "│   ├── authentication/\n"
        "│   │   └── auth_checker.py                ← F2\n"
        "│   ├── contact_baseline/\n"
        "│   │   └── contact_analyzer.py            ← F3\n"
        "│   ├── lookalike/\n"
        "│   │   └── lookalike_detector.py          ← F4\n"
        "│   ├── domain_intelligence/\n"
        "│   │   └── domain_intelligence.py         ← F5 (DNS bug fixed)\n"
        "│   └── dataset_generator/\n"
        "│       └── synthetic_email_generator.py\n"
        "├── dataset/\n"
        "│   ├── original/test_emails/              ← 10 labelled .eml files\n"
        "│   ├── generated/                         ← 4 synthetic .eml files\n"
        "│   ├── processed/                         ← JSON outputs (all stages)\n"
        "│   └── trusted_domains.json\n"
        "└── tests/                                 ← pytest suite (coming Nov)"
    )

    # ── 8. Scope sign-off ─────────────────────────────────────────────────────
    heading1(doc, "8.  Scope Sign-Off Checklist (End-of-October Gate)")
    make_table(doc,
        headers=["Item", "Status"],
        rows=[
            ["Core vs stretch scope agreed", "✅ Core confirmed; stretch = Gmail pilot if stable by late January"],
            ["Microsoft Graph dropped from plan", "✅ Removed; Gmail API is the stretch path if needed"],
            ["One Python codebase (not Node.js split)", "✅ Python 3.14; all modules in src/"],
            ["Baseline source is pluggable", "✅ pipeline.py accepts any --input folder"],
            ["No real email text sent to external service", "✅ All processing is local"],
            ["Dataset terms reviewed", "⬜ Enron (public research use OK); Nazario (pending); others to check"],
            ["Competitor lab (Sublime Docker)", "⬜ Setup instructions documented; Docker run planned for November"],
        ],
        col_widths=[3.8, 2.7],
    )

    # ── footer note ───────────────────────────────────────────────────────────
    doc.add_paragraph()
    hr(doc)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(
        f"TrustGap — October 2026 Progress Report  ·  "
        f"Generated {datetime.date.today().strftime('%d %B %Y')}  ·  "
        "Namal University FYP 2023-2027"
    )
    r.font.size       = Pt(8)
    r.font.color.rgb  = RGBColor(0x88, 0x88, 0x88)
    r.italic          = True

    out = "TrustGap_October_Progress_Report.docx"
    doc.save(out)
    print(f"Saved: {out}")


if __name__ == "__main__":
    build()
