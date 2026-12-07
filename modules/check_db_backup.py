from modules.config import LOG_MESSAGES
from modules.google_utils import get_google_service
import pendulum
import re
import logging

# Written by backup/romexis_backup.ps1 and uploaded by Google Drive sync.
# The timestamp is the server's local (NZ) time.
BACKUP_NAME_PREFIX = "romexis_db_FullDBBackup_"
BACKUP_NAME_PATTERN = re.compile(r"^romexis_db_FullDBBackup_(\d{12})\.BAK$")
MAX_BACKUP_AGE = pendulum.duration(hours=26)


def newest_backup_time(names):
    """Return the newest backup time among Drive file names, or None if none match."""
    times = [
        pendulum.from_format(match.group(1), "YYYYMMDDHHmm", tz="Pacific/Auckland")
        for match in (BACKUP_NAME_PATTERN.match(name) for name in names)
        if match
    ]
    return max(times, default=None)


def check_backup_is_recent():
    """Check Google Drive for a Romexis backup and return True if recent, False otherwise."""
    try:
        google_drive_service = get_google_service("drive")

        # Unfiltered list() returns only the first page, which need not contain the backups.
        items = (
            google_drive_service.files()
            .list(
                q=f"name contains '{BACKUP_NAME_PREFIX}' and trashed = false",
                orderBy="modifiedTime desc",
                pageSize=50,
                fields="files(name)",
            )
            .execute()
            .get("files", [])
        )

        newest = newest_backup_time(item["name"] for item in items)
        if newest is None:
            logging.warning("No Romexis backups found on Google Drive.")
            return False

        if pendulum.now("UTC") - newest < MAX_BACKUP_AGE:
            logging.info(f"Newest Romexis backup on Google Drive: {newest.to_datetime_string()}")
            return True

        logging.warning(f"Romexis backups on Google Drive are out of date. Newest: {newest.to_datetime_string()}")
        return False

    except Exception as e:
        logging.error(f"Romexis backup check error: {e}")
        return False


def process_backup_check(debug=False):
    """Wrapper function that checks the backup status and sends an email."""
    success = check_backup_is_recent()
    if success:
        logging.info(LOG_MESSAGES["BACKUP"]["SUCCESS"])
    else:
        logging.error(LOG_MESSAGES["BACKUP"]["FAILURE"])
    return success
