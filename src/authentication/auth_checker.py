
import re
import json


def extract_authentication_results(email_data):

    headers = email_data.get("authentication_results", [])

    auth_data = {
        "spf": "none",
        "dkim": "none",
        "dmarc": "none",
        "authenticated_domain": ""
    }

    for header in headers:

        spf_match = re.search(
            r'\bspf=(pass|fail|softfail|neutral|none|temperror|permerror)\b',
            header,
            re.IGNORECASE
        )

        dkim_match = re.search(
            r'\bdkim=(pass|fail|softfail|neutral|none|temperror|permerror)\b',
            header,
            re.IGNORECASE
        )

        dmarc_match = re.search(
            r'\bdmarc=(pass|fail|softfail|neutral|none|temperror|permerror)\b',
            header,
            re.IGNORECASE
        )

        domain_match = re.search(
            r'\bheader\.d=([^\s;]+)',
            header,
            re.IGNORECASE
        )

        if spf_match:
            auth_data["spf"] = spf_match.group(1).lower()

        if dkim_match:
            auth_data["dkim"] = dkim_match.group(1).lower()

        if dmarc_match:
            auth_data["dmarc"] = dmarc_match.group(1).lower()

        if domain_match:
            auth_data["authenticated_domain"] = domain_match.group(1).lower()

    return auth_data


def process_authentication(input_file, output_file):

    with open(input_file, "r", encoding="utf-8") as file:
        emails = json.load(file)

    for email in emails:

        email["authentication"] = extract_authentication_results(email)

        print(
            email["filename"],
            "->",
            email["authentication"]
        )

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(emails, file, indent=4, ensure_ascii=False)

    print("\nAuthentication processing completed.")
    print("Total emails processed:", len(emails))
    print("Output saved to:", output_file)


if __name__ == "__main__":

    input_file = "dataset/processed/parsed_emails.json"

    output_file = "dataset/processed/authenticated_emails.json"

    process_authentication(input_file, output_file)
