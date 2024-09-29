import pandas as pd
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from googleapiclient.http import MediaFileUpload
import io
from googleapiclient.errors import HttpError

# This script is a handy little plaything. It's not part of the process
# But if you want to do some testing then just edit it to do whatever
#
# Currently it's checking Google Drive access

scope = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/calendar",  # Full calendar access
    "https://www.googleapis.com/auth/calendar.events"  # Manage calendar events
]

def main():

    # scope = ['https://www.googleapis.com/auth/drive', "https://www.googleapis.com/auth/gmail.readonly",]

    #scope = ['https://www.googleapis.com/auth/drive', ]
    service_account_json_key = 'google_credentials.json'
    credentials = service_account.Credentials.from_service_account_file(
                                  filename=service_account_json_key,
                                  scopes=scope)
    service = build('drive', 'v3', credentials=credentials)

    # Call the Drive v3 API
    results = service.files().list(pageSize=1000, fields="nextPageToken, files(id, name, mimeType, size, modifiedTime)").execute()
    # get the results
    items = results.get('files', [])

    data = []
    for row in items:
        if row["mimeType"] != "application/vnd.google-apps.folder":
            row_data = []
            try:
                row_data.append(round(int(row["size"])/1000000, 2))
            except KeyError:
                row_data.append(0.00)
            row_data.append(row["id"])
            row_data.append(row["name"])
            row_data.append(row["modifiedTime"])
            row_data.append(row["mimeType"])
            data.append(row_data)
    cleared_df = pd.DataFrame(data, columns = ['size_in_MB', 'id', 'name', 'last_modification', 'type_of_file'])

if __name__ == '__main__':
    main()