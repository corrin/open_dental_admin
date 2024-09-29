import pendulum

from modules.config import LOG_FILE_NAME, extract_last_success_time
from modules.google_utils import send_email
import logging

def extract_relevant_logs(last_email_time):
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
    """
    last_success_email_time = extract_last_success_time("Email sent:")

    relevant_logs, worst_log_level = extract_relevant_logs(last_success_email_time)

    # If no relevant logs are found, skip sending the email
    if not relevant_logs:
        logging.info("No relevant log entries to send.")
        return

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

    logging.info(f"Sent log email with subject: {subject}")



