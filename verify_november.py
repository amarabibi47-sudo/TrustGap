import json, os

with open('dataset/processed/enron_parsed_sample.json') as f:
    enron = json.load(f)
print(f"Enron emails parsed    : {len(enron):,}")

with open('dataset/synthetic/labels.json') as f:
    labels = json.load(f)
print(f"Synthetic total        : {labels['total']}")
print(f"  Attack               : {labels['attack_count']}")
print(f"  Hard negatives       : {labels['legitimate_count']}")

with open('dataset/processed/f7_gate_result.json') as f:
    f7 = json.load(f)
print(f"F7 gate coverage       : {f7['coverage_percent']}%  ({f7['senders_with_enough']:,} of {f7['total_unique_senders']:,} senders)")
print(f"F7 recommendation      : {f7['recommendation']}")

docs = os.listdir('docs')
print(f"docs/ files            : {docs}")
