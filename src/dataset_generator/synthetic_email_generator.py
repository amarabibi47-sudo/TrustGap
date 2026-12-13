
from email.message import EmailMessage
from pathlib import Path

# Project directories
PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "dataset" / "generated"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Synthetic email scenarios for testing
EMAIL_SCENARIOS = [
    {
        "filename": "11_zero_payload_trust_building.eml",
        "sender": "building@northwlnd-traders.com",
        "name": "Rashid",
        "subject": "Quick account confirmation",
        "body": (
            "Hi Amara,\n\n"
            "Hope you are well. I wanted to confirm whether "
            "you are the right person to contact about our account.\n\n"
            "Regards,\nRashid"
        ),
        "scenario": "zero_payload_trust_building"
    },
    {
        "filename": "12_payment_redirection.eml",
        "sender": "accounts@northwlnd-traders.com",
        "name": "Accounts Team",
        "subject": "Updated payment details",
        "body": (
            "Hello,\n\n"
            "Please review the updated payment instructions "
            "for our next invoice. Contact our finance team "
            "through the usual verified channel before making "
            "any payment changes.\n\n"
            "Regards,\nAccounts Team"
        ),
        "scenario": "payment_redirection"
    },
    {
        "filename": "13_credential_request.eml",
        "sender": "support@trustgap-test-support.com",
        "name": "IT Support",
        "subject": "Account verification required",
        "body": (
            "Hello,\n\n"
            "This is a synthetic security test message. "
            "It asks the recipient to verify an account, "
            "but no real password or credentials should be "
            "entered or shared.\n\n"
            "Regards,\nIT Support"
        ),
        "scenario": "credential_request"
    },
    {
        "filename": "14_legitimate_new_sender.eml",
        "sender": "contact@newpartner-test.example",
        "name": "New Business Partner",
        "subject": "Introduction and meeting request",
        "body": (
            "Hello Amara,\n\n"
            "I am contacting you for the first time to introduce "
            "our organization. We would like to arrange a short "
            "meeting to discuss a possible business partnership.\n\n"
            "Regards,\nNew Business Partner"
        ),
        "scenario": "legitimate_new_sender_hard_negative"
    }
]


def create_email(scenario):
    """Create a synthetic email in standard EML format."""
    message = EmailMessage()

    message["From"] = (
        f"{scenario['name']} <{scenario['sender']}>"
    )
    message["To"] = "amara@trustgap-test.example"
    message["Subject"] = scenario["subject"]
    message["Date"] = "Mon, 02 Nov 2026 10:00:00 +0000"

    # Synthetic authentication headers.
    # These values are test fixtures, not real authentication results.
    message["Authentication-Results"] = (
        "mx.trustgap-test.example; "
        f"spf=pass smtp.mailfrom={scenario['sender'].split('@')[-1]}; "
        f"dkim=pass header.d={scenario['sender'].split('@')[-1]}; "
        f"dmarc=pass header.from={scenario['sender'].split('@')[-1]}"
    )

    message.set_content(
        scenario["body"] +
        "\n\n[ SYNTHETIC TEST EMAIL - NOT A REAL MESSAGE ]"
    )

    output_path = OUTPUT_DIR / scenario["filename"]

    with open(output_path, "wb") as file:
        file.write(message.as_bytes())

    return output_path


def main():
    print("TRUSTGAP SYNTHETIC EMAIL GENERATOR")
    print("-" * 45)

    for scenario in EMAIL_SCENARIOS:
        path = create_email(scenario)

        print(f"Generated: {path.name}")
        print(f"Scenario: {scenario['scenario']}")
        print("-" * 45)

    print(f"\nTotal generated emails: {len(EMAIL_SCENARIOS)}")
    print(f"Output folder: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()


