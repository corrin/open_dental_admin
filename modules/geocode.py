import json
import logging

import googlemaps
import pendulum
from googlemaps.exceptions import ApiError

from modules.check_log import get_last_run
from modules.config import LOG_MESSAGES, _maps_api_key
from modules.db_utils import get_database_connection


def load_other_settings(settings_file="other_settings.json"):
    """Currently just Maps API."""
    global _maps_api_key
    if _maps_api_key is None:
        with open(settings_file, "r") as f:
            other_settings = json.load(f)
            _maps_api_key = other_settings["maps_api_key"]

def get_client():
    global _maps_api_key
    API_KEY = _maps_api_key

    if not API_KEY:
        raise EnvironmentError("Google Maps API key is not set.")
    gmaps_client = googlemaps.Client(key=API_KEY)
    return gmaps_client


def geocode_one_address(address, gmaps_client):
    geocode_quota_limit_reached = False
    try:
        result = gmaps_client.geocode(address, components={'country': 'NZ'})
        res = None
        if result and len(result) > 0:
            res = result[0]
    except googlemaps.exceptions.ApiError as e:
        if 'OVER_QUERY_LIMIT' in str(e):
            logging.warning("Reached Google Maps API quota limit.")
            geocode_quota_limit_reached = True
    return (res, geocode_quota_limit_reached)

def extract_addresses_to_geocode(db_cursor, last_run_timestamp, max_to_geocode):
    """
    Extract addresses that need geocoding from the database.

    Args:
        db_cursor: The database cursor to execute the query.
        last_run_timestamp: Timestamp of the last successful geocoding run.
        max_to_geocode: Maximum number of addresses to geocode.

    Returns:
        A list of rows containing addresses to be geocoded.
    """
    logging.info(f"Executing query to extract addresses with last_run: {last_run_timestamp}")
    query = """
        SELECT full_address, DateTStamp
        FROM address
        WHERE geocode_results IS NULL 
        AND DateTStamp > %s
        ORDER BY DateTStamp DESC
        LIMIT %s
    """
    db_cursor.execute(query, (last_run_timestamp, max_to_geocode))
    rows = db_cursor.fetchall()
    return rows


def validate_addresses_to_update(addresses_to_update):
    """
    Validate the first row of addresses_to_update to ensure it has the correct keys and order.

    Args:
        addresses_to_update: List of dictionaries containing address data to be updated.

    Returns:
        Boolean indicating whether the first row is valid or not.
    """
    expected_keys = [
        'raw_result',
        'formatted_address',
        'latitude',
        'longitude',
        'location_type',
        'place_id',
        'postal_code',
        'locality',
        'country',
        'full_address'
    ]

    if not addresses_to_update:
        print("Validation irrelevant: addresses_to_update is empty.")
        return True

    first_row = addresses_to_update[0]
    if not isinstance(first_row, dict):
        print("Validation failed: First row is not a dictionary.")
        return False

    for key in expected_keys:
        if key not in first_row:
            print(f"Validation failed: Missing key '{key}' in the first row.")
            return False

    print("Validation successful: All expected keys are present and in correct order.")
    return True


def extract_geocode_details(geocode_result):
    """
    Extract details from a geocode result.

    Args:
        geocode_result: The result returned from the geocoding API.

    Returns:
        A dictionary containing the raw geocode result, formatted address, latitude, longitude, location type, place ID, postal code, locality, and country.
    """
    details = {
        'raw_result': json.dumps(geocode_result),
        'formatted_address': geocode_result.get('formatted_address'),
        'latitude': geocode_result['geometry']['location']['lat'],
        'longitude': geocode_result['geometry']['location']['lng'],
        'location_type': geocode_result['geometry'].get('location_type'),
        'place_id': geocode_result.get('place_id'),
        'postal_code': None,
        'locality': None,
        'country': None,
        'full_address': None
    }

    for component in geocode_result['address_components']:
        if 'postal_code' in component['types']:
            details['postal_code'] = component['long_name']
        if 'locality' in component['types']:
            details['locality'] = component['long_name']
        if 'country' in component['types']:
            details['country'] = component['long_name']

    return details


def geocode_address_internal(max_to_geocode):
    """Geocode addresses from the address table, only processing addresses without geocode results."""
    success = True
    last_run = get_last_run('GEOCODE_ADDRESS', 'SUCCESS')
    logging.info(f"Retrieved last run time: {last_run}")
    quota_limit_reached = False

    db_conn, db_cursor = get_database_connection()
    gmaps_client = get_client()
    logging.info("Retrieved global database connection and cursor")

    if last_run is None:
        last_run = pendulum.datetime(1970, 1, 1)
        logging.info("No previous run found, using default date")

    max_timestamp = last_run  # Track the maximum timestamp encountered

    logging.info(f"Starting address geocoding. Last run was at {last_run}.")

    addresses= extract_addresses_to_geocode(db_cursor, last_run, max_to_geocode)
    logging.info(f"Query executed successfully. Retrieved {len(addresses)} addresses.")
    addresses_to_update = []

    for i, address_entry in enumerate(addresses):
        logging.debug(f"Processing address {i+1}/{len(addresses)}")
        full_address = address_entry['full_address']

        if quota_limit_reached:
            logging.warning("Stopping geocoding due to quota limit reached.")
            success = False
            break

        date_stamp = address_entry['DateTStamp']
        date_stamp = pendulum.instance(date_stamp).in_timezone('UTC')

        if date_stamp > max_timestamp:
            max_timestamp = date_stamp
            logging.debug(f"Updated max_timestamp to {max_timestamp}")

        # Call Google API to geocode the address
        (geocode_result, quota_limit_reached) = geocode_one_address(full_address, gmaps_client)
        if not geocode_result:
            # Assumption here is we have hit quota or similar
            success = False
        else:
            structured_address = extract_geocode_details(geocode_result)
            addresses_to_update.append(
                (
                    structured_address['raw_result'],
                    structured_address['formatted_address'],
                    structured_address['latitude'],
                    structured_address['longitude'],
                    structured_address['location_type'],
                    structured_address['place_id'],
                    structured_address['postal_code'],
                    structured_address['locality'],
                    structured_address['country'],
                    full_address
                )
            )

    if addresses_to_update:
        update_query = """
            UPDATE address
            SET geocode_results = %s,
                formatted_address = %s,
                latitude = %s,
                longitude = %s,
                location_type = %s,
                place_id = %s,
                postal_code = %s,
                locality = %s,
                country = %s,
                DateTStamp = CURRENT_TIMESTAMP()
            WHERE full_address = %s
        """
        logging.info(f"Batch updating {len(addresses_to_update)} addresses with geocode results.")
        db_cursor.executemany(update_query, addresses_to_update)
    logging.info(f"Geocoding completed successfully. Max timestamp: {max_timestamp}.")

    if len(addresses) == max_to_geocode:
        success = False
        logging.info("We have attempted to geocode the maximum number of addresses. The assumption is that we have hit the quota limit and need to run again")

    return success


def geocode_patient_address():
    load_other_settings()
    max_to_geocode = 60
    try:
        logging.info("Starting address data geocoding...")
        success = geocode_address_internal(max_to_geocode)
        if success:
            logging.info(LOG_MESSAGES['GEOCODE_ADDRESS']['SUCCESS'])
        else:
            logging.error(LOG_MESSAGES['GEOCODE_ADDRESS']['FAILURE'])
        return success
    except Exception as e:
        logging.error(f"{LOG_MESSAGES['GEOCODE_ADDRESS']['FAILURE']} Error: {str(e)}")
        return False

