# config.py
import pendulum
from whatsmyip.ip import get_ip # type: ignore
from whatsmyip.providers import GoogleDnsProvider # type: ignore
import logging
from logging.handlers import RotatingFileHandler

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
    ("Miriam's Appointments", "3", "c_e2e2c60bef1073e8caae3645673807907f49b36d813521877d7ac8a697637ef8@group.calendar.google.com")
]

def we_are_in_production():
    """Check if the script is running in the production environment.
    Based on IP so if you're on the VPN then you are in production"""
    current_ip = get_ip(GoogleDnsProvider())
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



def extract_last_backup_success_time():
    """Extracts the datetime of the last successful backup from the log file."""
    with open(LOG_FILE_NAME, "r") as f:
        lines = f.readlines()

    for line in reversed(lines):  # Read the file in reverse to find the latest success
        if "Backup check succeeded" in line:
            # Extract the timestamp from the log line
            log_time_str = line.split(" - ")[0]  # Assuming the timestamp is the first part
            log_time = pendulum.parse(log_time_str)  # Parse it into a pendulum datetime
            return log_time

    return None  # Return None if no success log was found
