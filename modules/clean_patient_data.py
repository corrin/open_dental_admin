import logging
import re
from datetime import datetime

from modules.db_utils import get_database_connection


def clean_phone(s):
    """"This is where we actually check and clean the phone numbers"""
    # Patterns
    # 7 digits, no leading 0 - add +649
    # 9 or so digits, leaning 0, replace the leading zero with +64
    orig = s
    min_length = 6
    max_length = 13
    if re.search("[a-zA-Z]", s):
        print(f"Not fixing {s} because it contains letters")
        return orig

    s = s.translate({ord(i): None for i in "()- "})

    if s == "083210":  # Voicemail
        return s

    if s.startswith("+64"):  # Already good
        return s

    if s.startswith("64"):  # Just forgot the plus
        s = "+" + s
    if s.startswith("44") and len(s) > 10:
        s = "+" + s

    if s.startswith("21"):
        s = "+6421" + s

    if min_length < len(s) < max_length:
        if not s.startswith("+64"):
            if len(s) == 7:
                fixed = "+649" + s
            if s.startswith("0"):
                fixed = "+64" + s[1:]
    else:
        print(f"Not fixing {s} because it is the wrong length")
        return orig

    return s


def clean_phone_data(connection, data_config):
    """Clean up invalid phone numbers for patients, only processing changes since the last run."""

    # Get the last run timestamp from data_config
    last_run = datetime.strptime(data_config["last_run_phone"], "%Y-%m-%d %H:%M:%S")
    max_timestamp = last_run  # Track the maximum timestamp encountered

    logging.info(f"Starting phone number cleanup. Last run was at {last_run}.")

    # Query to retrieve patient phone numbers updated since the last run
    query = """
        SELECT PatNum, HmPhone, WkPhone, WirelessPhone, DateTStamp
        FROM patient
        WHERE DateTStamp > %s
        ORDER BY DateTStamp DESC
    """

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, (last_run,))
        patients = cursor.fetchall()

        logging.info(f"Found {len(patients)} patients with updated phone numbers since last run.")

        # Iterate through each patient and clean their phone numbers
        for patient in patients:
            patnum = patient['PatNum']
            phones_to_clean = {
                "HmPhone": patient["HmPhone"],
                "WkPhone": patient["WkPhone"],
                "WirelessPhone": patient["WirelessPhone"]
            }

            # Update max timestamp
            if patient["DateTStamp"] > max_timestamp:
                max_timestamp = patient["DateTStamp"]

            # Iterate over all phone fields and clean them
            for phone_type, original_phone in phones_to_clean.items():
                if original_phone:  # If the phone field is not empty
                    cleaned_phone = clean_phone(original_phone)

                    # If the phone number changed after cleaning, update it in the database
                    if cleaned_phone != original_phone:
                        update_query = f"""
                            UPDATE patient
                            SET {phone_type} = %s, DateTStamp = CURRENT_TIMESTAMP()
                            WHERE PatNum = %s AND {phone_type} = %s
                        """
                        try:
                            cursor.execute(update_query, (cleaned_phone, patnum, original_phone))
                            logging.info(
                                f"Updated {phone_type} for patient {patnum}: {original_phone} -> {cleaned_phone}")
                        except Exception as e:
                            logging.error(f"Failed to update {phone_type} for patient {patnum}: {e}")

        # Commit the changes after all updates
        connection.commit()

        # Update the max timestamp in data_config
        data_config["last_run_phone"] = max_timestamp.strftime("%Y-%m-%d %H:%M:%S")
        logging.info(f"Phone number cleanup completed successfully. Max timestamp: {max_timestamp}.")

    except Exception as e:
        logging.error(f"Error during phone number cleanup: {e}")

    finally:
        if cursor:
            cursor.close()


def clean_patient_data(debug_mode=False):
    """Clean up invalid phone numbers and addresses."""
    success = True  # Assume success, and flag if any operation fails

    try:
        logging.info("Starting phone data cleanup...")
        clean_phone_data()
        logging.info("Phone data cleanup completed successfully.")
    except Exception as e:
        success = False
        logging.error(f"Error during phone data cleanup: {e}")

    try:
        logging.info("Starting address data cleanup...")
        clean_address_data()
        logging.info("Address data cleanup completed successfully.")
    except Exception as e:
        success = False
        logging.error(f"Error during address data cleanup: {e}")

    # Final status log based on success
    if success:
        logging.info("Finished cleaning patient data successfully.")
    else:
        logging.error("Error occurred while cleaning patient data.")
