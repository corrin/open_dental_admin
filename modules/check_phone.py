import logging
import socket
import time

from modules.google_utils import send_email

def generate_phone_unresponsive_email(ip, last_check_time):
    """
    Generates an HTML email content notifying that the phone is not responsive.
    :param ip: The phone's address
    :param last_check_time: The last time the port was checked
    :return: HTML content as a string
    """
    # Start HTML content
    html_content = f"""
    <html>
    <body>
        <h2>Phone Unresponsive Alert</h2>
        <p>The practice phone (IP: <strong>{ip}</strong>) is not responding.</p>
        <p><strong>Last check time:</strong> {last_check_time}</p>
        <p>Please urgently check the phone and reboot as necessary.</p>
        <br>
        <p>-- Automated Notification System</p>
    </body>
    </html>
    """
    return html_content

def poll_port(ip="192.168.192.199", port=10001, timeout=10, poll_interval=5, debug=False):
    at_command = "AT+CGMM\r"  # Safe command to query the phone's model

    try:
        # Create a socket object
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)

        # Try connecting to the server
        result = sock.connect_ex((ip, port))

        if result == 0:
            logging.info(f"Port {port} on {ip} is open and responsive.")

            # Send the AT command and read the response
            sock.sendall(at_command.encode())
            try:
                data = sock.recv(1024)  # Read up to 1024 bytes
                if data:
                    logging.debug(f"Sent: {at_command.strip()} | Received: {data.decode('utf-8')}")
                else:
                    logging.warning(f"Sent: {at_command.strip()} | No response received.")
            except socket.timeout:
                logging.error(f"Sent: {at_command.strip()} | No response within timeout period.")

        else:
            logging.error(f"Port {port} on {ip} is not responding.")

            # If port is unavailable, send an email
            subject = "Samsung Phone Unresponsive"
            content = generate_phone_unresponsive_email(ip, time.ctime())
            send_email(
                to="reception@massey-smiles.co.nz",
                email_subject=subject,
                email_content=content,
                debug_mode=debug  # Pass debug flag here
            )

    except Exception as e:
        logging.error(f"Error occurred: {e}")

    finally:
        sock.close()
