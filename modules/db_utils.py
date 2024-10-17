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
        row = super(PendulumMySQLConverter, self).row_to_python(row, fields)
        for i, field in enumerate(fields):
            if field[1] == mysql.connector.FieldType.DATETIME:
                if row[i] is not None:
                    row[i] = pendulum.parse(str(row[i]))
        return row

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
            db_config = load_db_credentials(credentials_file)
            db_config['converter_class'] = PendulumMySQLConverter
            _db_connection = mysql.connector.connect(**db_config)
            _db_cursor = _db_connection.cursor(dictionary=True)
            logging.info("Connected to the database.")
        except mysql.connector.Error as e:
            logging.error(f"Failed to connect to the database: {e}")
            raise
    return _db_connection, _db_cursor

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
