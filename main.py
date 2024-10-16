import argparse
import logging
import os
import tempfile
import pendulum

from modules.check_db_backup import process_backup_check
from modules.calendar_sync import sync_calendar
from modules.check_log import process_log_check_and_send_email
from modules.check_phone import poll_port
from modules.clean_patient_data import clean_patient_data
from modules.config import we_are_in_production, initialise_logger, extract_last_success_time
from modules.google_utils import initialize_google_services
from modules.db_utils import get_database_connection
from modules import check_phone

initialise_logger()


def should_run_task(log_search_string, task_name="Task"):
    """
    Determines whether a task (like a database backup or sending log emails) should be run.
    The task will only run after 8 PM and will not run if it has already been performed
    within the last 12 hours. This function is generic and can be used for multiple tasks.

    :param extract_last_success_time_callable: A callable (function) that extracts the last success time for the task.
    :return: True if the task should be run, False otherwise.
    """
    now = pendulum.now("Pacific/Auckland")

    # Ensure the task is only performed after 8 PM
    if now.hour < 20:
        logging.info(f"Not running {task_name} as it is before 8 PM.")
        return False

    # Get the last success time from the provided function
    last_success_time = extract_last_success_time(log_search_string)

    # If the last success was within the last 12 hours, don't run the task again
    hours_since_last_run = now.diff(last_success_time).in_hours()
    if hours_since_last_run < 12:
        logging.info(f"Not running {task_name} as the last run was {hours_since_last_run} hours ago.")
        return False


    # Explanation of the logic:
    # - The task is only allowed to run after 8 PM (local time).
    # - After 8 PM, we want to run the task if the last successful run was roughly 24 hours ago.
    # - Once the task has been successfully run, it shouldn't be repeated for the next 12 hours.
    # - This prevents the task from running multiple times after midnight until 8 PM the next day.
    # - The 12-hour window is a safety margin; technically, 4 hours would be sufficient,
    #   but 12 hours ensures that the task doesn't run unnecessarily.

    logging.info(f"Running {task_name}.")
    return True


def main():
    RUN_CALENDAR_SYNC = False
    RUN_DB_BACKUP_CHECK = False
    RUN_POLL_PHONE = True
    debug_mode = not we_are_in_production()

    parser = argparse.ArgumentParser(description="Massey Smiles Admin Utility")

    parser.add_argument('--action', choices=['sync', 'backup'], help='Choose the action to perform')
    args = parser.parse_args()

    # Set the flags based on the argument or default behavior
    if args.action == 'sync':
        RUN_CALENDAR_SYNC = True
    elif args.action == 'backup':
        RUN_DB_BACKUP_CHECK = True
    elif args.action == 'email':
        RUN_LOG_CHECK_AND_EMAIL = True
    elif args.action == 'poll':
        RUN_POLL_PHONE = True
    elif args.action == 'clean':  # New argument for cleaning patient data
        RUN_CLEAN_PATIENT_DATA = True
    elif args.action is None:  # If no action is provided, default behavior
        # Default behavior: run calendar sync and check if we should run backup or email logs
        RUN_CALENDAR_SYNC = True
        RUN_POLL_PHONE = False
        logging.info("Checking log to decide what to run")
        RUN_DB_BACKUP_CHECK = should_run_task("Backup check succeeded", task_name="Database Backup Check")
        RUN_LOG_CHECK_AND_EMAIL = should_run_task("Sent log email", task_name="Log Email Check")
        RUN_CLEAN_PATIENT_DATA = should_run_task("Finished cleaning patient data", task_name="Cleaning patient data")
    else:
        logging.error("Unknown action provided.")

    initialize_google_services()  # Initialize Google credentials and services
    get_database_connection()  # Initialize the database connection

    if RUN_POLL_PHONE:
        logging.info("Decided to poll the phone")
        poll_port()
    else:
        logging.info("Skipping phone polling.")

    if RUN_CALENDAR_SYNC:
        logging.info("Decided to run the calendar sync.")
        sync_calendar(debug_mode)
    else:
        logging.info("Skipping calendar sync.")

    if RUN_DB_BACKUP_CHECK:
        logging.info("Decided to run the database backup check.")
        process_backup_check(debug_mode)
    else:
        logging.info("Skipping database backup check.")

    if RUN_CLEAN_PATIENT_DATA:  # New patient data cleanup task
        logging.info("Running patient data cleanup...")
        clean_patient_data(debug_mode)
        logging.info("Patient data cleanup task completed.")
    else:
        logging.info("Skipping patient data cleanup.")

    if RUN_LOG_CHECK_AND_EMAIL:
        logging.info("Running log check and sending error email.")
        process_log_check_and_send_email(debug_mode)
    else:
        logging.info("Skipping log check and email.")


if __name__ == "__main__":
    main()
