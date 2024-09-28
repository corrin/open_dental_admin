import argparse
import logging
import os
import tempfile
import pendulum

from modules.check_db_backup import process_backup_check
from modules.calendar_sync import sync_calendar
from modules.config import we_are_in_production, initialise_logger, extract_last_backup_success_time
from modules.google_utils import initialize_google_services  # Initialize all services
from modules.db_utils import connect_to_database

LAST_DB_CHECK_FILE = os.path.join(tempfile.gettempdir(), "massey_smiles_admin_last_db_check.txt")
initialise_logger()


def should_check_db_backup():
    """Check if the database backup should be checked. Only check after 8 PM and once per day."""
    now = pendulum.now("Pacific/Auckland")

    # Ensure the check is only performed after 8 PM
    if now.hour < 20:
        return False

    # Get the last successful backup time from the log
    last_success_time = extract_last_backup_success_time()

    # If the last success was within the last 23 hours, don't check again
    if last_success_time and now.diff(last_success_time).in_hours() < 23:
        return False

    return True


def main():
    RUN_CALENDAR_SYNC = False
    RUN_DB_BACKUP_CHECK = False
    debug_mode = not we_are_in_production()

    parser = argparse.ArgumentParser(description="Massey Smiles Admin Utility")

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
        logging.info("Decided to run the calendar sync.")
        sync_calendar(debug_mode)
    else:
        logging.info("Skipping calendar sync.")


    RUN_DB_BACKUP_CHECK = True # Hacky override to force the backup check

    if RUN_DB_BACKUP_CHECK:
        logging.info("Decided to run the database backup check.")
        process_backup_check(debug_mode)
    else:
        logging.info("Skipping database backup check.")


if __name__ == "__main__":
    main()
