import os, sys
sys.path.insert(0, ".")
from src.engine.engine import analyze_email_store
from src.parser.email_parser import extract_email_data_from_bytes
from src.store.db import Store

folder = "dataset/original/test_emails"
files = sorted(f for f in os.listdir(folder) if f.lower().endswith(".eml"))
raw = {f: open(os.path.join(folder, f), "rb").read() for f in files}

# 1) baseline built ONLY from the two normal emails (01 and 02)
store = Store(":memory:")
for name in files[:2]:
    store.add_message(extract_email_data_from_bytes(raw[name], source_name=name))
print("Baseline contacts:", store.count_contacts(), " messages:", store.count_messages())

# 2) adding the same message twice must be ignored
dup = extract_email_data_from_bytes(raw[files[0]], source_name=files[0])
print("Duplicate message added again?", store.add_message(dup))

# 3) analyse all 10 emails against that baseline
trusted = store.trusted_domains(min_messages=1)
print("Trusted domains:", sorted(trusted), "\n")
print(f"{'file':40} {'auth':6} {'known':6} {'lookalike of':24}")
for name in files:
    r = analyze_email_store(raw[name], store, trusted_domains=trusted,
                            check_domain=False, source_name=name, save=True)
    look = r["lookalike"]
    print(f"{name:40} {'pass' if r['auth_all_pass'] else 'FAIL':6} "
          f"{str(r['known_sender']):6} {(look['trusted_domain'] if look else '-'):24}")

# 4) results table + analyst feedback
print("\nResults saved:", len(store.list_results()))
first = store.list_results()[-1]
store.set_verdict(first["id"], "true_positive")
print("Verdict of first result:", store.list_results()[-1]["analyst_verdict"])