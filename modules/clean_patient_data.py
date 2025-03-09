import re

import pendulum

from modules.check_log import get_last_run
from modules.config import LOG_MESSAGES
from modules.db_utils import get_database_connection

import logging

def clean_phone(s, patnum=None):
    """"This is where we actually check and clean the phone numbers"""
    # Setup patient string for logging
    pat_string = f"Patient: {patnum} - " if patnum else ""

    # Patterns
    orig = s
    min_length = 6
    max_length = 13

    logging.debug(f"{pat_string}Original phone number: {s}")

    # Check if the phone number contains letters
    if re.search("[a-zA-Z]", s):
        logging.warning(f"{pat_string}Not fixing {s} because it contains letters")
        return orig

    # Remove unwanted characters like () and spaces
    cleaned_s = s.translate({ord(i): None for i in "()- "})

    # Log if phone number changed or not
    if cleaned_s != s:
        logging.debug(f"{pat_string}Phone number changed after removing unwanted characters: {cleaned_s}")
    else:
        logging.debug(f"{pat_string}Phone number unchanged after removing unwanted characters: {cleaned_s}")

    s = cleaned_s

    # Handle specific cases like voicemail
    if s == "083210":  # Voicemail
        logging.info(f"{pat_string}Voicemail number detected: {s}")
        return s

    # Cases for numbers already in the correct format or slightly off
    if s.startswith("+64"):
        logging.debug(f"{pat_string}Phone number {s} is already in the correct format")
        return s

    if s.startswith("64"):
        s = "+" + s
        logging.debug(f"{pat_string}Added '+' to make the phone number: {s}")

    if s.startswith("44") and len(s) > 10:
        s = "+" + s
        logging.debug(f"{pat_string}Phone number {s} was from the UK, fixed format")

    if s.startswith("21"):
        s = "+6421" + s
        logging.debug(f"{pat_string}Mobile phone number fixed: {s}")

    # Check if the length is valid
    if min_length < len(s) < max_length:
        if not s.startswith("+64"):
            if len(s) == 7:
                s = "+649" + s
                logging.debug(f"{pat_string}Short phone number fixed: {s}")
            if s.startswith("0"):
                s = "+64" + s[1:]
                logging.debug(f"{pat_string}Removed leading zero and fixed number: {s}")
    else:
        logging.warning(f"{pat_string}Not fixing {s} because it is the wrong length")
        return orig

    logging.debug(f"{pat_string}Final cleaned phone number: {s} (original: {orig})")
    return s


def clean_phone_internal():
    """Clean up invalid phone numbers for patients, only processing changes since the last run."""

    last_run = get_last_run('CLEAN_PHONE', 'SUCCESS')
    logging.info(f"Retrieved last run time: {last_run}")

    db_conn, db_cursor = get_database_connection()
    logging.info("Retrieved global database connection and cursor")

    if last_run is None:
        last_run = pendulum.datetime(1970, 1, 1)
        logging.info("No previous run found, using default date")

    max_timestamp = last_run  # Track the maximum timestamp encountered

    logging.info(f"Starting phone number cleanup. Last run was at {last_run}.")

    query = """
        SELECT PatNum, HmPhone, WkPhone, WirelessPhone, DateTStamp
        FROM patient
        WHERE DateTStamp > %s
        ORDER BY DateTStamp DESC
    """
    logging.info(f"Executing query with last_run: {last_run}")

    db_cursor.execute(query, (last_run,))
    patients = db_cursor.fetchall()
    logging.info(f"Query executed successfully. Retrieved {len(patients)} patients.")

    for i, patient in enumerate(patients):
        logging.debug(f"Processing patient {i+1}/{len(patients)}")
        patnum = patient['PatNum']  # Assuming PatNum is the first column
        phones_to_clean = {
            "HmPhone": patient['HmPhone'],
            "WkPhone": patient['WkPhone'],
            "WirelessPhone": patient['WirelessPhone']
        }

        logging.debug(f"Patient {patnum} phone numbers to clean: {phones_to_clean}")

        date_stamp = patient['DateTStamp']
        date_stamp = pendulum.instance(date_stamp).in_timezone('UTC')

        if date_stamp > max_timestamp:
            max_timestamp = date_stamp
            logging.debug(f"Updated max_timestamp to {max_timestamp}")

        for phone_type, original_phone in phones_to_clean.items():
            logging.debug(f"Cleaning {phone_type} for patient {patnum}")
            if original_phone:
                cleaned_phone = clean_phone(original_phone, patnum=patnum)

                if cleaned_phone != original_phone:
                    update_query = f"""
                        UPDATE patient
                        SET {phone_type} = %s, DateTStamp = CURRENT_TIMESTAMP()
                        WHERE PatNum = %s AND {phone_type} = %s
                    """
                    logging.info(
                        f"Updated {phone_type} for patient {patnum}: {original_phone} -> {cleaned_phone}")
                    # db_cursor.execute(update_query, (cleaned_phone, patnum, original_phone))

    logging.info(f"Phone number cleanup completed successfully. Max timestamp: {max_timestamp}.")
    return True




def build_full_address(address_parts):
    """Combine address parts into a full address, intelligently handling commas."""
    parts = [
        address_parts["Address"],
        address_parts["Address2"],
        address_parts["City"],
        address_parts["State"],
        address_parts["Zip"]
    ]
    # Filter out any empty parts and join them with commas
    full_address = ', '.join(part for part in parts if part and part.strip())
    # Replace multiple spaces with a single space
    full_address = re.sub(r'\s+', ' ', full_address)
    return full_address

def clean_address_internal():
    """Clean up invalid addresses for patients, only processing changes since the last run."""

    last_run = get_last_run('CLEAN_ADDRESS', 'SUCCESS')
    logging.info(f"Retrieved last run time: {last_run}")

    db_conn, db_cursor = get_database_connection()
    logging.info("Retrieved global database connection and cursor")

    if last_run is None:
        last_run = pendulum.datetime(1970, 1, 1)
        logging.info("No previous run found, using default date")

    max_timestamp = last_run  # Track the maximum timestamp encountered

    logging.info(f"Starting address cleanup. Last run was at {last_run}.")

    query = """
        SELECT PatNum, Address, Address2, City, State, Zip, DateTStamp
        FROM patient
        WHERE DateTStamp > %s
        ORDER BY DateTStamp DESC
    """
    logging.info(f"Executing query with last_run: {last_run}")

    db_cursor.execute(query, (last_run,))
    patients = db_cursor.fetchall()
    logging.info(f"Query executed successfully. Retrieved {len(patients)} patients.")

    addresses_to_insert = []

    for i, patient in enumerate(patients):
        logging.debug(f"Processing patient {i+1}/{len(patients)}")
        patnum = patient['PatNum']  # Assuming PatNum is the first column
        address_parts = {
            "Address": patient['Address'],
            "Address2": patient['Address2'],
            "City": patient['City'],
            "State": patient['State'],
            "Zip": patient['Zip']
        }

        # Combine address parts into full address, intelligently handling commas
        full_address = build_full_address(address_parts)
        logging.debug(f"Patient {patnum} full address to insert: {full_address}")

        date_stamp = patient['DateTStamp']
        date_stamp = pendulum.instance(date_stamp).in_timezone('UTC')

        if date_stamp > max_timestamp:
            max_timestamp = date_stamp
            logging.debug(f"Updated max_timestamp to {max_timestamp}")

        if full_address and len(full_address) >= 15:
            addresses_to_insert.append(full_address)

    # Insert all addresses in a single batch insert
    if addresses_to_insert:
        insert_values = [(full_address, full_address) for full_address in addresses_to_insert]
        insert_query = """
            INSERT INTO address (full_address, geocode_results, DateTStamp)
            SELECT %s, NULL, now()
            WHERE NOT EXISTS (
                SELECT 1 FROM address WHERE full_address = %s
            )
        """
        logging.info(f"Batch inserting {len(addresses_to_insert)} addresses.")
        db_cursor.executemany(insert_query, insert_values)

    logging.info(f"Address cleanup completed successfully. Max timestamp: {max_timestamp}.")
    return True


def clean_patient_phone():
    """Clean up invalid phone numbers for patients."""
    try:
        success = clean_phone_internal()
        if success:
            logging.info(LOG_MESSAGES['CLEAN_PHONE']['SUCCESS'])
        else:
            logging.error(LOG_MESSAGES['CLEAN_PHONE']['FAILURE'])
        return success
    except Exception as e:
        logging.error(f"{LOG_MESSAGES['CLEAN_PHONE']['FAILURE']} Error: {str(e)}")
        return False

def clean_patient_address():
    try:
        logging.info("Starting address data cleanup...")
        success = clean_address_internal()
        if success:
            logging.info(LOG_MESSAGES['CLEAN_ADDRESS']['SUCCESS'])
        else:
            logging.error(LOG_MESSAGES['CLEAN_ADDRESS']['FAILURE'])
        return success
    except Exception as e:
        success = False
        logging.error(f"{LOG_MESSAGES['CLEAN_ADDRESS']['FAILURE']} Error: {str(e)}")
        return False

