import os, sys
sys.path.insert(0, ".")
from src.parser.email_parser import extract_email_data, extract_email_data_from_bytes

for folder in ("dataset/original/test_emails", "dataset/synthetic"):
    same = diff = 0
    for name in sorted(os.listdir(folder)):
        if name.lower().endswith(".eml"):
            path = os.path.join(folder, name)
            a = extract_email_data(path)
            with open(path, "rb") as f:
                b = extract_email_data_from_bytes(f.read(), source_name=name)
            if a == b:
                same += 1
            else:
                diff += 1
                print("DIFFERENT:", name)
    print(folder, "-> same:", same, "different:", diff)