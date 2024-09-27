from google.oauth2 import service_account
from googleapiclient.discovery import build
from google.auth.transport.requests import Request
from email.mime.text import MIMEText
import base64
from googleapiclient import errors, discovery
import logging

# Global variables to store the service instances and credentials
_drive_service = None
_email_service = None
_calendar_service = None
_credentials = None

SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/drive",  # Full Drive read/write access
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.compose"
]


def initialize_google_credentials(credentials_file="google_credentials.json"):
    """Initialize Google credentials, store them globally, and ensure they are valid."""
    global _credentials
    if _credentials is None:
        try:
            _credentials = service_account.Credentials.from_service_account_file(credentials_file, scopes=SCOPES)
            logging.info("Google credentials loaded.")
        except Exception as e:
            logging.error(f"Failed to load credentials: {e}")
            raise

    # Ensure credentials are valid and refreshed
    if not _credentials.valid:
        try:
            _credentials.refresh(Request())  # Perform refresh API call to ensure validity
            if _credentials.valid:  # Check again if the refresh was successful
                logging.info("Google credentials refreshed and validated.")
            else:
                logging.error("Google credentials are still not valid after refresh.")
                raise Exception("Credentials refresh failed.")
        except Exception as e:
            logging.error(f"Failed to refresh credentials: {e}")
            raise

def initialize_google_services():
    """Initialize Google services by first initializing credentials and then setting global services."""
    initialize_google_credentials()  # Ensure credentials are initialized and validated

    global _drive_service, _email_service, _calendar_service
    if _drive_service is None:
        try:
            _drive_service = build("drive", "v3", credentials=_credentials)
            # Perform a dummy API call to check if the service is functioning
            _drive_service.files().list().execute()
            logging.info("Google Drive service initialized and validated.")
        except Exception as e:
            logging.error(f"Failed to initialize Google Drive service: {e}")
            raise

    if _calendar_service is None:
        try:
            _calendar_service = build("calendar", "v3", credentials=_credentials)
            logging.info("Google Calendar service initialized.")
        except Exception as e:
            logging.error(f"Failed to initialize Google Calendar service: {e}")
            raise

    if _email_service is None:
        try:
            _email_service = build("gmail", "v1", credentials=_credentials)
            logging.info("Gmail service initialized.")
        except Exception as e:
            logging.error(f"Failed to initialize Gmail service: {e}")
            raise

def get_google_service(service_name):
    """Return the globally initialized service based on the name."""
    if service_name == "drive":
        if _drive_service is None:
            raise ValueError("Drive service has not been initialized.")
        return _drive_service
    elif service_name == "gmail":
        if _email_service is None:
            raise ValueError("Gmail service has not been initialized.")
        return _email_service
    elif service_name == "calendar":
        if _calendar_service is None:
            raise ValueError("Calendar service has not been initialized.")
        return _calendar_service
    else:
        raise ValueError(f"Unknown service: {service_name}")

def send_email(email_subject, email_content, debug_mode=False):
    """Sends an email to the appropriate recipient based on debug mode."""
    email_service = get_google_service("gmail")  # Use the initialized Gmail service
    message = MIMEText(email_content)

    if debug_mode:
        message["to"] = "lakeland@gmail.com"
        message["subject"] = f"Testing: {email_subject}"
    else:
        message["to"] = "admin@massey-smiles.co.nz"
        message["subject"] = email_subject

    message["from"] = "admin@massey-smiles.co.nz"

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    body = {"raw": raw}

    try:
        message = email_service.users().messages().send(userId="me", body=body).execute()
        logging.info(f"Email sent: {message['id']}")
    except errors.HttpError as error:
        logging.error(f"An error occurred while sending email: {error}")
