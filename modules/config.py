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
debug_mode = False # Global
_maps_api_key = None # Set in a config file as it is tied to the credit card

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

LOG_MESSAGES = {
    "CLEAN_PHONE": {
        "SUCCESS": "Patient Cleanup of mobile phone succeeded",
        "FAILURE": "Patient Cleanup of mobile phone failed",
    },
    "CLEAN_ADDRESS": {
        "SUCCESS": "Patient Cleanup of addresses succeeded",
        "FAILURE": "Patient Cleanup of addresses failed",
    },
    "EMAIL": {
        "SUCCESS": "Log Status Email sent successfully",
        "FAILURE": "Log Status Email failed to send",
    },
    "CALENDAR": {
        "SUCCESS": "Calendar sync completed successfully.",
        "FAILURE": "Calendar sync failed. Error: {error}"
    },
    "GEOCODE_ADDRESS": {
        "SUCCESS": "Geocoding of addresses succeeded.",
        "FAILURE": "Geocoding of addresses failed.",
    },
    # "POLL_PHONE": {
    #     "SUCCESS": "Polling the phone port was successful.",
    #     "FAILURE": "Polling the phone port failed",
    # },
    "BACKUP": {
        "SUCCESS": "Backup check succeeded.",
        "FAILURE": "Backup check failed.",
    }
}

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
        format='%(asctime)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
    handlers=[
            rotating_handler,
            logging.StreamHandler()  # This handles logging to console
        ]
    )
    logging.info("Logger initialized and ready to log.")


