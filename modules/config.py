# config.py

from whatsmyip.ip import get_ip # type: ignore
from whatsmyip.providers import GoogleDnsProvider # type: ignore

# Environment configuration
ENV = "PROD"

# Production and testing IP addresses
MASSEY_SMILES_IP = {
    "PROD": "222.154.227.154",
    "TEST": "101.98.38.163"
}

def we_are_in_production():
    """Check if the script is running in the production environment."""
    current_ip = get_ip(GoogleDnsProvider())
    return current_ip == MASSEY_SMILES_IP["PROD"]

CALENDAR_IDS = [
    ("op1", "1", "c_3t0vspg3kidn0amacrmauhfp84@group.calendar.google.com"),
    ("op2", "2", "massey-smiles.co.nz_nk3lhedm7e777okbu847n68hkg@group.calendar.google.com"),
    ("op3", "3", "c_e2e2c60bef1073e8caae3645673807907f49b36d813521877d7ac8a697637ef8@group.calendar.google.com")
]
