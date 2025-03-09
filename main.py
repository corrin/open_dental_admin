import argparse
import json
import logging
import os
import sys
import tempfile
import pendulum

from modules.check_db_backup import process_backup_check
from modules.calendar_sync import sync_calendar
from modules.check_log import process_log_check_and_send_email, get_last_run, report_last_run_times
#from modules.check_phone import poll_phone
from modules.clean_patient_data import clean_patient_phone, clean_patient_address
from modules.config import we_are_in_production, initialise_logger, LOG_MESSAGES
from modules.geocode import geocode_patient_address
from modules.google_utils import initialize_google_services
from modules.db_utils import get_database_connection, close_database_connection
from modules import check_phone

initialise_logger()

# First entry is the function to call
# Second entry is the cooldown period.  E.g. max once every 10 minutes
#    Note we are currently called every 15 minutes so anything faster than that means 'every time
# Third entry is what times of day this can run

commands = {
    'BACKUP': (process_backup_check, pendulum.duration(hours=4),
               lambda t: t >= pendulum.time(20, 1)),   # Backup can only be checked after 8pm
    'CALENDAR': (sync_calendar, pendulum.duration(minutes=10), lambda _: True),
    'EMAIL': (process_log_check_and_send_email, pendulum.duration(hours=4),
              lambda t: t >= pendulum.time(20, 1)),  # Backup can only be checked after 8pm
    #'POLL_PHONE': (poll_phone, pendulum.duration(minutes=30), lambda _: False), # Currently we are not polling the phone
    'CLEAN_ADDRESS': (clean_patient_address, pendulum.duration(hours=12),
              lambda t: t >= pendulum.time(19, 0)),  # Can run before 7am and after 8pm
    'CLEAN_PHONE': (clean_patient_phone, pendulum.duration(hours=12),
                    lambda t: t >= pendulum.time(19, 0)),  # Can run after 7pm
    'GEOCODE_ADDRESS': (geocode_patient_address, pendulum.duration(hours=1),
                    lambda _: True),  # Can run after 7pm
}

def validate_commands_and_log_messages(commands):
    """
    Validate that all commands have corresponding LOG_MESSAGES entries and vice versa.
    Abort if there's a mismatch.
    """
    command_keys = set(commands.keys())
    log_message_keys = set(LOG_MESSAGES.keys())

    if command_keys != log_message_keys:
        missing_in_commands = log_message_keys - command_keys
        missing_in_log_messages = command_keys - log_message_keys

        error_message = "Mismatch between commands and LOG_MESSAGES:\n"
        if missing_in_commands:
            error_message += f"Commands missing: {', '.join(missing_in_commands)}\n"
        if missing_in_log_messages:
            error_message += f"LOG_MESSAGES missing: {', '.join(missing_in_log_messages)}\n"

        logging.error(error_message)
        print(error_message, file=sys.stderr)
        sys.exit(1)

    # Check if each LOG_MESSAGE has both SUCCESS and FAILURE keys
    for key in LOG_MESSAGES:
        if 'SUCCESS' not in LOG_MESSAGES[key] or 'FAILURE' not in LOG_MESSAGES[key]:
            error_message = f"LOG_MESSAGES['{key}'] is missing either SUCCESS or FAILURE key"
            logging.error(error_message)
            print(error_message, file=sys.stderr)
            sys.exit(1)


def should_run_task(task_name):
    """
    Determines whether a task should be run based on its last run time, cooldown period, and time window function.

    Args:
        task_name (str): The name of the task to check.

    Returns:
        tuple: (bool, str) Where bool is True if the task should be run, False otherwise.
               The str provides the reason if the task should not be run.

    Raises:
        KeyError: If the task_name is not found in the commands dictionary.
    """
    if task_name not in commands:
        raise KeyError(f"Task '{task_name}' not found in commands dictionary")

    _, cooldown, time_window_func = commands[task_name]
    now = pendulum.now("Pacific/Auckland")  # Use NZ timezone

    last_run_time = get_last_run(task_name, 'SUCCESS')

    if not last_run_time:
        if not time_window_func(now.time()):
            return False, f"{task_name} has never run, but is outside its allowed time window."
        return True, "Task has never run successfully."

    time_since_last_run = now - last_run_time
    if time_since_last_run < cooldown:
        return False, (f"{task_name} is still in cooldown. Last run: {last_run_time.to_datetime_string()}. "
                       f"Next run after: {(last_run_time + cooldown).to_datetime_string()}")

    if not time_window_func(now.time()):
        return False, f"{task_name} is outside its allowed time window."

    return True, f"{task_name} is eligible to run. Last run: {last_run_time.to_datetime_string()}"


def set_debug_mode():
    global debug_mode
    if we_are_in_production():
        logging.info("We are in production - setting debug mode to False.")
        debug_mode = False
    else:
        logging.info("We are not in production - setting debug mode to True.")
        debug_mode = True
    return

def main():
    validate_commands_and_log_messages(commands)
    report_last_run_times()

    tasks_successful = True
    parser = argparse.ArgumentParser(description="Massey Smiles Admin Utility")
    parser.add_argument('--action', choices=list(commands.keys()) + ["ALL"], help='Choose the action to perform')
    args = parser.parse_args()
    # Set flags based on the argument or default behavior
    flags = {}

    initialize_google_services()
    get_database_connection()

    if args.action == "ALL":
        actions_to_run = commands.keys()
    else:
        actions_to_run = [args.action] if args.action else commands.keys()

    for action in actions_to_run:
        if args.action:
            should_run, reason = True, "Action specified via command line"
        else:
            should_run, reason = should_run_task(action)

        if should_run:
            logging.info(f"Running {action} action. Reason: {reason}")
            task_successful = commands[action][0]()
            if not task_successful:
                tasks_successful = False
        else:
            logging.info(f"Skipping {action} action. Reason: {reason}")
    close_database_connection()

    if tasks_successful:
        logging.info("All tasks completed successfully.")
        sys.exit(0)
    else:
        logging.error("Some tasks failed. Please check the logs for details.")
        sys.exit(1)

if __name__ == "__main__":
    main()
