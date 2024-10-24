import mysql.connector
import json
import os
import logging

import pendulum
from mysql.connector.conversion import MySQLConverter

# Global variable to store the database connection and cursor
_db_connection = None
_db_cursor = None

class PendulumMySQLConverter(MySQLConverter):
    def row_to_python(self, row, fields):
        logging.info("PendulumMySQLConverter.row_to_python called")
        row = super(PendulumMySQLConverter, self).row_to_python(row, fields)
        row = list(row)
        for i, field in enumerate(fields):
            if field[1] == mysql.connector.FieldType.DATETIME:
                if row[i] is not None:
                    row[i] = pendulum.parse(str(row[i]))
        return tuple(row)

def load_db_credentials(credentials_file="db_credentials.json"):
    """Load database credentials from a JSON file."""
    try:
        with open(credentials_file, "r") as file:
            db_config = json.load(file)
        logging.info("Database credentials loaded.")
        return db_config
    except Exception as e:
        logging.error(f"Failed to load database credentials: {e}")
        raise

def get_database_connection(credentials_file="db_credentials.json"):
    """Connect to the MySQL database and initialize connection and cursor."""
    global _db_connection, _db_cursor
    if _db_connection is None:
        try:
            logging.info("Attempting to load database credentials.")
            db_config = load_db_credentials(credentials_file)
            db_config['converter_class'] = PendulumMySQLConverter
            db_config['use_pure'] = True
            logging.info(f"Converter class in config: {db_config.get('converter_class')}")
            logging.info("Attempting to connect to the database server.")
            _db_connection = mysql.connector.connect(**db_config)
            _db_cursor = _db_connection.cursor(dictionary=True)

            test_database_connection()

            logging.info("Database connection validated and ready for use.")
        except mysql.connector.Error as e:
            logging.error(f"Failed to connect to or validate the database: {e}")
            _db_connection = None
            _db_cursor = None
            raise
        except ValueError as ve:
            logging.error(f"Validation failed: {ve}")
            _db_connection = None
            _db_cursor = None
            raise
    return _db_connection, _db_cursor

def test_database_connection():
    """Test if the database connection is correctly established by querying the userod table."""
    global _db_cursor
    try:
        logging.info("Validating the database connection by selecting from opendental.userod.")
        _db_cursor.execute("SELECT * FROM opendental.userod")
        result = _db_cursor.fetchall()

        # Verify that we got some rows back
        if len(result) == 0:
            logging.error("Validation failed: No rows returned from opendental.userod.")
            raise ValueError("No rows returned from opendental.userod during validation.")

        logging.info(f"Database validation successful: Retrieved {len(result)} rows from userod.")
    except mysql.connector.Error as e:
        logging.error(f"Error during database validation query: {e}")
        raise

def execute_query(query, params=None):
    """Execute a database query and return the result."""
    global _db_cursor
    if _db_cursor is None:
        get_database_connection()

    try:
        _db_cursor.execute(query, params)
        result = _db_cursor.fetchall()
        logging.info(f"Query executed successfully: {query}")
        return result
    except mysql.connector.Error as e:
        logging.error(f"Error executing query: {e}")
        raise

def close_database_connection():
    """Close the database connection and cursor."""
    global _db_connection, _db_cursor
    if _db_cursor is not None:
        _db_cursor.close()
    if _db_connection is not None:
        _db_connection.close()
        logging.info("Database connection closed.")
    _db_connection = None
    _db_cursor = None
