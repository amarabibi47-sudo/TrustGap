
import json
import os
from collections import defaultdict
from datetime import datetime
from email.utils import parseaddr


def get_email_domain(email_address):

    if "@" in email_address:
        return email_address.split("@")[-1].lower()

    return ""


def get_sender_history(emails):

    sender_history = defaultdict(lambda: {
        "sender_name": "",
        "sender_email": "",
        "message_count": 0,
        "domains": set(),
        "display_names": set(),
        "reply_to_addresses": set(),
        "sending_hours": [],
        "recipients": set(),
        "first_seen": None,
        "last_seen": None,
        "message_ids": []
    })

    for email in emails:

        sender_email = email.get("sender_email", "").lower()

        if not sender_email:
            continue

        sender_name = email.get("sender_name", "")
        sender_domain = get_email_domain(sender_email)

        history = sender_history[sender_email]

        history["sender_name"] = sender_name
        history["sender_email"] = sender_email
        history["message_count"] += 1

        if sender_domain:
            history["domains"].add(sender_domain)

        if sender_name:
            history["display_names"].add(sender_name)

        reply_to = email.get("reply_to", "")

        if reply_to:
            history["reply_to_addresses"].add(reply_to)

        receiver_email = email.get("receiver_email", "")

        if receiver_email:
            history["recipients"].add(receiver_email.lower())

        message_id = email.get("message_id", "")

        if message_id:
            history["message_ids"].append(message_id)

        date_value = email.get("date", "")

        if date_value:

            try:
                parsed_date = datetime.strptime(
                    date_value,
                    "%a, %d %b %Y %H:%M:%S %z"
                )

                sending_hour = parsed_date.hour

                history["sending_hours"].append(sending_hour)

                if history["first_seen"] is None:
                    history["first_seen"] = parsed_date.isoformat()

                if (
                    history["last_seen"] is None
                    or parsed_date > datetime.fromisoformat(
                        history["last_seen"]
                    )
                ):
                    history["last_seen"] = parsed_date.isoformat()

            except ValueError:
                print("Could not parse date:", date_value)

    final_history = {}

    for sender_email, history in sender_history.items():

        final_history[sender_email] = {
            "sender_name": history["sender_name"],
            "sender_email": history["sender_email"],
            "message_count": history["message_count"],
            "domains": sorted(history["domains"]),
            "display_names": sorted(history["display_names"]),
            "reply_to_addresses": sorted(history["reply_to_addresses"]),
            "sending_hours": history["sending_hours"],
            "recipients": sorted(history["recipients"]),
            "first_seen": history["first_seen"],
            "last_seen": history["last_seen"],
            "message_ids": history["message_ids"]
        }

    return final_history


def main():

    input_file = "dataset/processed/authenticated_emails.json"

    output_folder = "dataset/processed"

    output_file = os.path.join(
        output_folder,
        "contact_baseline.json"
    )

    with open(input_file, "r", encoding="utf-8") as file:
        emails = json.load(file)

    contact_history = get_sender_history(emails)

    os.makedirs(output_folder, exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(
            contact_history,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nContact baseline created successfully!")

    print("Total emails:", len(emails))

    print("Unique senders:", len(contact_history))

    print("\nSender History:")

    for sender, details in contact_history.items():

        print("\nSender:", sender)

        print("Message Count:", details["message_count"])

        print("Domains:", details["domains"])

        print("Display Names:", details["display_names"])

        print("First Seen:", details["first_seen"])

        print("Last Seen:", details["last_seen"])

    print("\nOutput saved to:", output_file)


if __name__ == "__main__":
    main()
