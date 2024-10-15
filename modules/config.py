# config.py
import pendulum
import requests
from whatsmyip.ip import get_ip # type: ignore
from whatsmyip.providers import GoogleDnsProvider # type: ignore
import logging
from logging.handlers import RotatingFileHandler
import dns.resolver

# Environment configuration
ENV = "PROD"
LOG_FILE_NAME = "massey_smiles_admin_utility.log"

# Production and testing IP addresses
MASSEY_SMILES_IP = {
    "PROD": "222.154.227.154",
    "TEST": "101.98.38.163"
}

GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.compose"
]

CALENDAR_IDS = [
    ("Andrea's Appointments", "1", "c_3t0vspg3kidn0amacrmauhfp84@group.calendar.google.com"),
    ("Rebecca's Appointments", "2", "massey-smiles.co.nz_nk3lhedm7e777okbu847n68hkg@group.calendar.google.com"),
    ("Mariam's Appointments", "3", "c_e2e2c60bef1073e8caae3645673807907f49b36d813521877d7ac8a697637ef8@group.calendar.google.com")
]

def get_current_ip():
    # Fetch the current public IP
    try:
        response = requests.get('https://api.ipify.org')
        response.raise_for_status()  # Ensure the request was successful
        return response.text  # This returns the IP address as a string
    except requests.RequestException as e:
        print(f"Error fetching current IP: {e}")
        return None


def we_are_in_production():
    """Check if the script is running in the production environment.
    Based on IP so if you're on the VPN then you are in production"""
    resolver = dns.resolver.Resolver()
    resolver.lifetime = 10  # Increase the timeout to 10 seconds

    # current_ip = get_ip(GoogleDnsProvider())
    current_ip = get_current_ip()
    if current_ip is None:
        return False  # Handle the case where the IP could not be fetched
    return current_ip == MASSEY_SMILES_IP["PROD"]


def initialise_logger():
    rotating_handler = RotatingFileHandler(
        LOG_FILE_NAME, maxBytes=5 * 1024 * 1024, backupCount=5  # 5 MB per file, keep 5 backups
    )

    # Configure logging to use both console and rotating file
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[
            rotating_handler,
            logging.StreamHandler()  # This handles logging to console
        ]
    )
    logging.info("Logger initialized and ready to log.")


def extract_last_success_time(search_string):
    """
    Extracts the datetime of the last occurrence of a specific log entry from the log file.

    :param search_string: The string to search for in the log file (e.g., "Backup check succeeded" or "Email sent:").
    :return: The datetime of the last occurrence, or None if not found.
    """
    with open(LOG_FILE_NAME, "r") as f:
        lines = f.readlines()

    for line in reversed(lines):  # Read the file in reverse to find the latest success
        if search_string in line:
            # Extract the timestamp from the log line
            log_time_str = line.split(" - ")[0]  # Assuming the timestamp is the first part
            log_time = pendulum.parse(log_time_str)  # Parse it into a pendulum datetime
            return log_time

    return pendulum.datetime(1900, 1, 1)  # Return 1900-01-01 if no matching log entry was found

