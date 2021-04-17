# import pickle
# import os.path
import base64

from whatsmyip.ip import get_ip
from whatsmyip.providers import GoogleDnsProvider  # Or any other provider
from google.oauth2.service_account import Credentials

from googleapiclient.discovery import build

import re

import sys
import pendulum
from datetime import timedelta

import logging

# From gmail sample
from google.auth.transport.requests import Request

from email.mime.text import MIMEText
from apiclient import errors
from apiclient import discovery

# env = "HOME"
env = "PROD"
if env == "PROD":
    massey_smiles_ip = "222.154.227.154"
else:
    massey_smiles_ip = "101.98.38.163"

SCOPES = [
    "https://www.googleapis.com/auth/drive.metadata.readonly",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.compose",
]
credentials = None


def get_credentials():
    global credentials
    if not credentials or not credentials.valid:
        if credentials and credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
        else:
            credentials = Credentials.from_service_account_file(
                "masseyadmin-sa.json", scopes=SCOPES
            )
            request = Request()
            credentials.refresh(request)
    assert credentials
    assert credentials.valid


def send_email(email_subject, email_content):
    """Sends an email to admin@massey-smiles.co.nz"""
    global credentials
    global env
    get_credentials()
    # http = credentials.authorize(httplib2.Http())
    message = MIMEText(email_content)
    message["to"] = "admin@massey-smiles.co.nz"
    message["from"] = "admin@massey-smiles.co.nz"
    if env == "PROD":
        message["subject"] = email_subject
    else:
        message["subject"] = f"Testing: {email_subject}"
    raw = base64.urlsafe_b64encode(message.as_bytes())
    raw = raw.decode()
    body = {"raw": raw}

    try:
        delegated_credentials = credentials.with_subject(message["from"])

        service = discovery.build("gmail", "v1", credentials=delegated_credentials, cache_discovery=False)

        message = (
            service.users().messages().send(userId=message["from"], body=body).execute()
        )
        print(f"Message Id: {message['id']}")
    except errors.HttpError as error:
        print(f"An unexpected error occurred: {error}")

    return


def main():
    """Checks how recently Google Drive got an opendental.zip file.
    Error if > 26 hours
    """

    ip = get_ip(GoogleDnsProvider)
    print(ip)
    if ip != massey_smiles_ip:
        logging.info("Not running in production")
        sys.exit("Not running in production")

    global credentials
    get_credentials()

    service = build("drive", "v3", credentials=credentials)

    # Call the Drive v3 API
    results = (
        service.files()
        .list(
            pageSize=10,
            orderBy="createdTime desc",
            q="mimeType='application/zip'",
            fields="nextPageToken, files(id, name)",
        )
        .execute()
    )
    items = results.get("files", [])

    if not items:
        email_subject = "FAILURE - No files on Google Drive!?"
        email_content = "We could not find any database backups on Google Drive"
        send_email(email_subject=email_subject, email_content=email_content)
    else:
        for item in items:
            logging.info(item["name"])
            # print(u'{0} ({1})'.format(item['name'], item['id']))
            res = re.match(r"opendental_(\d+).zip", item["name"])
            if res is not None:
                string_time = res.group(1)
                true_time = pendulum.from_format(string_time, "YYYYMMDDhhmmss")
                now = pendulum.now("UTC")
                diff_time = now - true_time
                delta_time = diff_time.as_timedelta()
                if delta_time < timedelta(hours=26):
                    email_subject = "Success - Sync to Google Drive"
                    email_content = (
                        "The most recent sync to google drive appears to have succeeded"
                    )
                    send_email(email_subject=email_subject, email_content=email_content)
                    return
        email_subject = "FAILURE - Sync to Google Drive"
        email_content = "The most recent sync to google drive appears to have failed"
        send_email(email_subject=email_subject, email_content=email_content)
        logging.warning("Google Drive is out of date")
    sys.exit("Google Drive is out of date")


if __name__ == "__main__":
    main()
