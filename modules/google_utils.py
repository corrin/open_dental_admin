from google.oauth2 import service_account
from googleapiclient import errors, discovery  # type: ignore
from googleapiclient.discovery import build  # type: ignore
from google.auth.transport.requests import Request
from email.mime.text import MIMEText
import base64
import logging
import warnings

from modules.config import GOOGLE_SCOPES

warnings.filterwarnings("ignore", message="file_cache is only supported")
logging.getLogger("googleapiclient.discovery_cache").setLevel(logging.ERROR)

# Global variables to store the service instances and credentials
_drive_service = None
_email_service = None
_calendar_service = None
_credentials = None


def initialize_google_credentials(credentials_file="google_credentials.json"):
    """Initialize Google credentials, store them globally, and ensure they are valid."""
    global _credentials
    if _credentials is None:
        try:
            _credentials = service_account.Credentials.from_service_account_file(credentials_file,
                                                                                 scopes=GOOGLE_SCOPES,
                                                                                 subject='admin@massey-smiles.co.nz')
            logging.debug("Google credentials loaded.")
        except Exception as e:
            logging.error(f"Failed to load credentials: {e}")
            raise

    # Ensure credentials are valid and refreshed
    if not _credentials.valid:
        try:
            _credentials.refresh(Request())  # Perform refresh API call to ensure validity
            if _credentials.valid:  # Check again if the refresh was successful
                logging.debug("Google credentials refreshed and validated.")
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
            logging.debug("Google Drive service initialized and validated.")
        except Exception as e:
            logging.error(f"Failed to initialize Google Drive service: {e}")
            raise

    if _calendar_service is None:
        try:
            _calendar_service = build("calendar", "v3", credentials=_credentials)
            logging.debug("Google Calendar service initialized.")
        except Exception as e:
            logging.error(f"Failed to initialize Google Calendar service: {e}")
            raise

    if _email_service is None:
        try:
            _email_service = build("gmail", "v1", credentials=_credentials)
            logging.debug("Gmail service initialized.")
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


def send_email(email_subject, email_content, debug_mode=False, to=None):
    """Sends an email to the appropriate recipient based on debug mode."""
    email_service = get_google_service("gmail")  # Use the initialized Gmail service

    # Create the email message as HTML
    message = MIMEText(email_content, "html", _charset="utf-8")

    if debug_mode:
        message["To"] = "lakeland@gmail.com"
        message["Subject"] = f"Testing: {email_subject}"
    else:
        message["Subject"] = email_subject

        if to:
            message["To"] = to
        else:
            message["To"] = "admin@massey-smiles.co.nz"

    message["From"] = "admin@massey-smiles.co.nz"

    # Base64-encode the email
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    body = {"raw": raw}

    # Send the email via the Gmail API
    try:
        sent_message = email_service.users().messages().send(userId="me", body=body).execute()
        logging.info(f"Email sent: {sent_message['id']}")
    except errors.HttpError as error:
        logging.error(f"An error occurred while sending email: {error}")
        raise
