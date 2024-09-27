import argparse
import os
import tempfile
import pendulum

from modules.check_db_backup import process_backup_check
from modules.calendar_sync import sync_calendar
from modules.config import we_are_in_production
from modules.google_utils import initialize_google_services  # Initialize all services
from modules.db_utils import connect_to_database

LAST_DB_CHECK_FILE = os.path.join(tempfile.gettempdir(), "massey_smiles_admin_last_db_check.txt")


def should_check_db_backup():
    """Check if the database backup should be checked. Only check after 8 PM and once per day."""
    now = pendulum.now("UTC")

    # Ensure the check is only performed after 8 PM
    if now.hour < 20:
        return False

    # Check if the last backup check file exists
    if os.path.exists(LAST_DB_CHECK_FILE):
        # Get the last modification time of the file
        last_modification_time = pendulum.from_timestamp(os.path.getmtime(LAST_DB_CHECK_FILE))

        # If the last modification was today, don't check again
        if last_modification_time.is_same_day(now):
            return False

    # Update the file's modification time to now (touch the file)
    with open(LAST_DB_CHECK_FILE, "w") as f:
        pass  # Just updating the modification time, no need to write anything

    return True


def main():
    RUN_CALENDAR_SYNC = False
    RUN_DB_BACKUP_CHECK = False
    debug_mode = not we_are_in_production()

    parser = argparse.ArgumentParser(description="Massey Smiles Utility")
    parser.add_argument('--action', choices=['sync', 'backup'], help='Choose the action to perform')
    args = parser.parse_args()

    # Set the flags based on the argument or default behavior
    if args.action == 'sync':
        RUN_CALENDAR_SYNC = True
    elif args.action == 'backup':
        RUN_DB_BACKUP_CHECK = True
    else:
        # If no argument is passed, run calendar sync by default
        RUN_CALENDAR_SYNC = True
        RUN_DB_BACKUP_CHECK = should_check_db_backup()

    initialize_google_services()  # Initialize Google credentials and services
    connect_to_database()  # Initialize the database connection

    if RUN_CALENDAR_SYNC:
        sync_calendar(debug_mode)

    if RUN_DB_BACKUP_CHECK:
        process_backup_check(debug_mode)


if __name__ == "__main__":
    main()
