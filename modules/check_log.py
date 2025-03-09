import re

import pendulum

from modules.config import LOG_FILE_NAME, LOG_MESSAGES
from modules.google_utils import send_email
import logging

def extract_last_run_time(search_strings):
    """
    Extracts the datetime and status of the last occurrence of specific log entries from the log file.

    :param search_strings: A list of strings to search for in the log file (e.g., ["Backup check succeeded", "Backup check failed"]).
    :return: A tuple of (last_run_time, status), or (None, None) if not found.
    """
    with open(LOG_FILE_NAME, "r") as f:
        lines = f.readlines()

    for line in reversed(lines):  # Read the file in reverse to find the latest entry
        for status, search_string in search_strings.items():
            if search_string in line:
                # Extract the timestamp from the log line
                log_time_str = line.split(" - ")[0]  # Assuming the timestamp is the first part
                log_time = pendulum.parse(log_time_str)  # Parse it into a pendulum datetime
                return log_time, status

    return pendulum.datetime(1900, 1, 1), None  # Return 1900-01-01 if no matching log entry was found


def generate_log_pattern(log_template):
    """
    Convert a log message template into a regular expression pattern
    by replacing the placeholders with '.*'.
    """
    return re.sub(r"{.*?}", ".*", log_template)

def extract_logs_since_last_email(last_email_time):
    """
    Extract all log entries that are not DEBUG (i.e., INFO, WARNING, ERROR) from the log file
    starting from the last successful email sent. Stores each relevant log as a tuple of
    (timestamp, level, message). Returns a list of relevant log entries and the worst log level encountered.
    """
    worst_log_level = None
    relevant_logs = []

    # Find the last time an email was sent

    if last_email_time is None:
        logging.info("No previous email sent found, scanning entire log.")
    else:
        logging.info(f"Scanning log from the last email sent at {last_email_time}.")

    log_levels = {
        "DEBUG": 1,
        "INFO": 2,
        "WARNING": 3,
        "ERROR": 4,
    }

    with open(LOG_FILE_NAME, "r") as f:
        lines = f.readlines()

    for line in lines:
        # Skip empty lines
        if not line.strip():
            continue

        # Attempt to split the line into (log_time_str, log_level, log_message)
        try:
            log_time_str, log_level, log_message = line.split(" - ", 2)
            log_message = log_message.strip()
        except ValueError:
            logging.warning(f"Skipping malformed log line: {line.strip()}")
            continue

        # Parse the log time
        try:
            log_time = pendulum.parse(log_time_str)
        except (ValueError, pendulum.parsing.exceptions.ParserError):
            logging.warning(f"Skipping log line with invalid timestamp: {line.strip()}")
            continue

        # Skip log entries before the last email was sent
        if last_email_time and log_time < last_email_time:
            continue

        # Update the worst log level if necessary
        if log_level in log_levels:
            if worst_log_level is None or log_levels[log_level] > log_levels[worst_log_level]:
                worst_log_level = log_level

            # Append relevant log as a tuple (log_time, log_level, log_message)
            relevant_logs.append((log_time_str, log_level, log_message))
        else:
            logging.warning(f"Skipping log line with unknown log level: {log_level}")

    return relevant_logs, worst_log_level

def get_last_successful_phone_cleanup_time():
    """
    Extract the timestamp of the last successful phone cleanup from the log file.
    Assumes that the success message is logged with INFO level.
    """
    with open(LOG_FILE_NAME, "r") as f:
        lines = f.readlines()

    for line in reversed(lines):
        if "Phone number cleanup completed successfully" in line:
            try:
                log_time_str = line.split(" - ", 1)[0]
                last_success_time = pendulum.parse(log_time_str)
                logging.info(f"Last successful phone cleanup found at {last_success_time}")
                return last_success_time
            except (ValueError, pendulum.parsing.exceptions.ParserError):
                logging.warning(f"Skipping malformed log line: {line.strip()}")
                continue

    logging.info("No previous successful phone cleanup found.")
    return None


def generate_log_email_content(relevant_logs):
    """
    Generates an HTML email content for the log entries.
    :param relevant_logs: List of tuples containing (log_time_str, log_level, log_message)
    :return: HTML content as a string
    """
    # Start HTML content
    html_content = """
    <html>
    <body>
    <h2>Recent Log Entries</h2>
    <table border="1" cellpadding="5" cellspacing="0">
        <thead>
            <tr>
                <th>Timestamp</th>
                <th>Level</th>
                <th>Message</th>
            </tr>
        </thead>
        <tbody>
    """

    # Populate the table with relevant log entries
    for log_time_str, log_level, log_message in relevant_logs:
        # Apply colors based on log level
        if log_level == "ERROR":
            row_color = "red"
        elif log_level == "WARNING":
            row_color = "orange"
        else:
            row_color = "black"

        html_content += f"""
        <tr style="color: {row_color};">
            <td>{log_time_str}</td>
            <td>{log_level}</td>
            <td>{log_message}</td>
        </tr>
        """

    # End the table and the HTML content
    html_content += """
        </tbody>
    </table>
    </body>
    </html>
    """

    return html_content


def process_log_check_and_send_email(debug=False):
    """
    Scans the log file for errors or warnings and sends an email with the relevant logs.
    The subject is determined by the worst log level found.
    
    Returns:
        bool: True if the operation was successful, False otherwise.
    """
    try:
        last_success_email_time = get_last_run('EMAIL', 'SUCCESS')

        relevant_logs, worst_log_level = extract_logs_since_last_email(last_success_email_time)

        # If no relevant logs are found, skip sending the email
        if not relevant_logs:
            logging.info("No relevant log entries to send.")
            return True

        # Determine the subject based on the worst log level
        if worst_log_level == "ERROR":
            subject = "ERROR in Logs"
        elif worst_log_level == "WARNING":
            subject = "WARNING in Logs"
        else:
            subject = "Log Report - NO ERRORS"

        # Combine the relevant logs into the email content
        content = generate_log_email_content(relevant_logs)

        # Send the email with the worst log level in the subject and log entries in the content
        send_email(
            email_subject=subject,
            email_content=content,
            debug_mode=debug
        )
        logging.info(LOG_MESSAGES["EMAIL"]["SUCCESS"])
        return True

    except Exception as e:
        logging.error(LOG_MESSAGES["EMAIL"]["FAILURE"].format(error=str(e)))
        return False


def get_last_run(log_category, log_status):
    """
    Extract the timestamp of the last successful or failed run from the log file
    based on the provided category and status.

    :param log_category: The category of the process (e.g., "PHONE_CLEAN").
    :param log_status: The status to look for (e.g., "SUCCESS", "FAILURE").
    :return: The timestamp of the last successful or failed run, or None if not found.
    """
    log_pattern = LOG_MESSAGES[log_category][log_status]
    log_regex = re.compile(generate_log_pattern(log_pattern))

    with open(LOG_FILE_NAME, "r") as f:
        lines = f.readlines()

    for line in reversed(lines):
        # Check if the line matches the desired log pattern
        if log_regex.search(line):
            try:
                log_time_str = line.split(" - ", 1)[0]
                last_run_time = pendulum.parse(log_time_str)
                logging.debug(f"Last {log_status.lower()} run for {log_category} found at {last_run_time}")
                return last_run_time
            except (ValueError, pendulum.parsing.exceptions.ParserError):
                logging.warning(f"Skipping malformed log line: {line.strip()}")
                continue

    logging.debug(f"No previous {log_status.lower()} run found for {log_category}.")
    return None

def report_last_run_times():
    """
    Report the last run time and status for each task.
    """
    for task_name in sorted(LOG_MESSAGES.keys()):
        last_success = get_last_run(task_name, 'SUCCESS')
        last_failure = get_last_run(task_name, 'FAILURE')

        if last_success and last_failure:
            last_run = max(last_success, last_failure)
            status = "Success" if last_success > last_failure else "Failure"
        elif last_success:
            last_run = last_success
            status = "Success"
        elif last_failure:
            last_run = last_failure
            status = "Failure"
        else:
            last_run = None
            status = "Never run"

        if last_run:
            print(f"{task_name} Last run: {last_run.to_datetime_string()} Status: {status}")
        else:
            print(f"{task_name} {status}")
