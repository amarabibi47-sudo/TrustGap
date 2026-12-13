import os, sys
sys.path.insert(0, ".")
from src.engine.engine import analyze_email, load_baseline
from src.lookalike.lookalike_detector import load_trusted_domains

baseline = load_baseline()
trusted = load_trusted_domains()
folder = "dataset/original/test_emails"

print(f"{'file':40} {'auth':6} {'known':6} {'lookalike of':28} sev")
for name in sorted(os.listdir(folder)):
    if not name.lower().endswith(".eml"):
        continue
    with open(os.path.join(folder, name), "rb") as f:
        r = analyze_email(f.read(), baseline, trusted,
                          domain_cache={}, check_domain=False, source_name=name)
    look = r["lookalike"]
    print(f"{name:40} {'pass' if r['auth_all_pass'] else 'FAIL':6} "
          f"{str(r['known_sender']):6} "
          f"{(look['trusted_domain'] if look else '-'):28} "
          f"{look['severity'] if look else '-'}")