
import os
import json
import re
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr, getaddresses
from urllib.parse import urlparse


def extract_email_data(file_path):
    """Read one .eml file from disk (same behaviour as before)."""
    with open(file_path, "rb") as file:
        raw_bytes = file.read()
    return extract_email_data_from_bytes(
        raw_bytes, source_name=os.path.basename(file_path)
    )


def extract_email_data_from_bytes(raw_bytes, source_name=""):
    """Parse one raw email given as bytes (files now, Gmail/Outlook later)."""
    message = BytesParser(policy=policy.default).parsebytes(raw_bytes)

    sender_name, sender_email = parseaddr(message.get("From", ""))

    receivers = getaddresses(message.get_all("To", []))
    cc_recipients = getaddresses(message.get_all("Cc", []))

    body_parts = []
    html_parts = []
    links = []
    attachments = []

    for part in message.walk():

        content_type = part.get_content_type()
        filename = part.get_filename()
        disposition = part.get_content_disposition()

        if filename or disposition == "attachment":
            attachments.append({
                "filename": filename or "unnamed",
                "content_type": content_type
            })

        elif content_type == "text/plain":
            try:
                content = part.get_content()
                if isinstance(content, str):
                    body_parts.append(content)
            except Exception:
                pass

        elif content_type == "text/html":
            try:
                content = part.get_content()
                if isinstance(content, str):
                    html_parts.append(content)
            except Exception:
                pass

    body_text = "\n".join(body_parts)
    html_text = "\n".join(html_parts)

    combined_text = body_text + "\n" + html_text

    urls = re.findall(
        r'https?://[^\s<>"\']+',
        combined_text
    )

    for url in urls:
        domain = urlparse(url).netloc
        links.append({
            "url": url,
            "domain": domain
        })

    return {
                "filename": source_name,
        "sender_name": sender_name,
        "sender_email": sender_email,
        "receiver_name": receivers[0][0] if receivers else "",
        "receiver_email": receivers[0][1] if receivers else "",
        "cc_recipients": [
            {"name": name, "email": email}
            for name, email in cc_recipients
        ],
        "reply_to": message.get("Reply-To", ""),
        "return_path": message.get("Return-Path", ""),
        "subject": message.get("Subject", ""),
        "date": message.get("Date", ""),
        "message_id": message.get("Message-ID", ""),
        "in_reply_to": message.get("In-Reply-To", ""),
        "references": message.get_all("References", []),
        "authentication_results": message.get_all(
            "Authentication-Results", []
        ),
        "body": body_text,
        "html_body": html_text,
        "links": links,
        "attachments": attachments
    }


def process_email_folder(folder_path):

    results = []

    for filename in os.listdir(folder_path):

        if filename.lower().endswith(".eml"):

            file_path = os.path.join(folder_path, filename)

            try:
                email_data = extract_email_data(file_path)
                results.append(email_data)
                print("Processed:", filename)

            except Exception as error:
                print("Error processing", filename, ":", error)

    return results


if __name__ == "__main__":

    input_folder = "dataset/original/test_emails"
    output_folder = "dataset/processed"

    os.makedirs(output_folder, exist_ok=True)

    results = process_email_folder(input_folder)

    output_file = os.path.join(
        output_folder,
        "parsed_emails.json"
    )

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4, ensure_ascii=False)

    print("\nTotal emails processed:", len(results))
    print("Output saved to:", output_file)
