import pickle
import os.path
from whatsmyip.ip import get_ip
from whatsmyip.providers import GoogleDnsProvider  # Or any other provider
from google.oauth2 import service_account

from googleapiclient.discovery import build
#from google_auth_oauthlib.flow import InstalledAppFlow
#from google.auth.transport.requests import Request
import re
import os
import sys
import pendulum
from datetime import timedelta
#import sendgrid
#from sendgrid.helpers.mail import *
import logging

# From gmail sample
from googleapiclient.discovery import build
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials


# If modifying these scopes, delete the file token.pickle.
massey_smiles_ip = "222.154.227.154"  # Real
# massey_smiles_ip = "101.98.38.163" # Home

SCOPES = ['https://www.googleapis.com/auth/drive.metadata.readonly', 'https://www.googleapis.com/auth/gmail.readonly']
# sg = sendgrid.SendGridAPIClient(api_key=os.environ.get('SENDGRID_API_KEY'))
#from_email = Email("admin@massey-smiles.co.nz")
#to_email = To("admin@massey-smiles.co.nz")


def send_email(email_subject, email_content):
    """Sends an email to admin@massey-smiles.co.nz"""
    return # Not implemented since change from Sendgrid to Gmail
    # the_mail = Mail(from_email, to_email, email_subject, email_content)
    # response = sg.client.mail.send.post(request_body=the_mail.get())
    # if response.status_code != 202:
    #     logging.error("Failure sending email")
    #     sys.exit("Failure sending email")


def main():
    """Checks how recently Google Drive got an opendental.zip file.  Error if > 26 hours"""
    ip = get_ip(GoogleDnsProvider)
    print(ip)
    if ip != massey_smiles_ip:
        logging.info("Not running in production")
        sys.exit("Not running in production")
    creds = None
    # The file token.pickle stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first
    # time.
    # if os.path.exists('token.pickle'):
    #    with open('token.pickle', 'rb') as token:
    #        creds = pickle.load(token)
    # If there are no (valid) credentials available, let the user log in.
    creds = service_account.Credentials.from_service_account_file('masseyadmin-sa.json', scopes=SCOPES)

    #    if not creds or not creds.valid:
#         if creds and creds.expired and creds.refresh_token:
#             creds.refresh(Request())
#         else:
#             flow = InstalledAppFlow.from_client_secrets_file(
#                 'credentials.json', SCOPES)
#             creds = flow.run_local_server(port=0)
#         # Save the credentials for the next run
#         with open('token.pickle', 'wb') as token:
#             pickle.dump(creds, token)

    service = build('drive', 'v3', credentials=creds)

    # Call the Drive v3 API
    results = service.files().list(
        pageSize=10,
        orderBy='createdTime desc',
        q="mimeType='application/zip'",
        fields="nextPageToken, files(id, name)").execute()
    items = results.get('files', [])

    if not items:
        email_subject = "FAILURE - No files on Google Drive!?"
        email_content = Content("text/plain", "We could not find any database backups on Google Drive")
        send_email(email_subject=email_subject, email_content=email_content)
    else:
        for item in items:
            logging.info(item['name'])
            # print(u'{0} ({1})'.format(item['name'], item['id']))
            res = re.match(r'opendental_(\d+).zip', item['name'])
            if res is not None:
                string_time = res.group(1)
                true_time = pendulum.from_format(string_time, "YYYYMMDDhhmmss")
                now = pendulum.now("UTC")
                diff_time = now-true_time
                delta_time = diff_time.as_timedelta()
                if delta_time < timedelta(hours=26):
                    email_subject = "Success - Sync to Google Drive"
                    email_content = Content("text/plain",
                                            "The most recent sync to google drive appears to have succeeded")
                    send_email(email_subject=email_subject, email_content=email_content)
                    return
        email_subject = "FAILURE - Sync to Google Drive"
        email_content = Content("text/plain", "The most recent sync to google drive appears to have failed")
        send_email(email_subject=email_subject, email_content=email_content)
        logging.warning("Google Drive is out of date")
    sys.exit("Google Drive is out of date")


if __name__ == '__main__':
    main()
