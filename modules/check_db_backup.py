from modules.config import LOG_MESSAGES
from modules.google_utils import get_google_service, send_email
import pendulum
import re
import logging


def check_backup_is_recent():
    """Check Google Drive for backup and return True if recent, False otherwise."""
    try:
        google_drive_service = get_google_service("drive")  # Use the initialized Drive service

        # Query Google Drive for database backups
        items = google_drive_service.files().list().execute().get('files', [])
        if not items:
            logging.warning("No files found on Google Drive.")  # Direct log, no need to search this
            return False
        candidate_items = [item for item in items if item["name"].startswith("opendental")]

        # Look for OpenDental backup files and check if they're recent
        for item in candidate_items:
            logging.debug(f"Checking item: {item['name']} to see if it is an OD database backup")  # Direct log for debug purposes
            res = re.match(r"opendental_(\d+).zip", item["name"])
            if res is not None:
                string_time = res.group(1)
                true_time = pendulum.from_format(string_time, "YYYYMMDDhhmmss")
                now = pendulum.now("UTC")
                delta_time = now - true_time

                # Return True if the backup is recent (within 26 hours)
                if delta_time < pendulum.duration(hours=26):
                    return True

        logging.warning("Google Drive backups are out of date.")  # Direct log for outdated backups
        return False

    except Exception as e:
        logging.error(LOG_MESSAGES["BACKUP"]["ERROR"].format(error=str(e)))  # Use LOG_MESSAGES for overall failure
        return False


def process_backup_check(debug=False):
    """Wrapper function that checks the backup status and sends an email."""
    success = check_backup_is_recent()
    if success:
        logging.info(LOG_MESSAGES["BACKUP"]["SUCCESS"])  # Log success using LOG_MESSAGES
    else:
        logging.error(LOG_MESSAGES["BACKUP"]["FAILURE"])  # Log failure using LOG_MESSAGES
    return success
