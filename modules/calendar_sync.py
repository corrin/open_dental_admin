from datetime import timedelta
import logging
import pendulum

from modules.google_utils import get_google_service
from modules.db_utils import connect_to_database
from modules.config import CALENDAR_IDS


class Appointment:
    def __init__(self, summary, description, location, start_time, end_time, event_id=None):
        self.summary = summary
        self.description = description
        self.location = location
        self.start_time = start_time
        self.end_time = end_time
        self.event_id = event_id


def get_od_appointments(operatory):
    """Fetch all appointments from the OpenDental database."""
    db_conn, db_cursor = connect_to_database()
    query = """
        SELECT p.Fname, p.Lname, a.AptNum, a.AptDateTime, a.Pattern, a.Op, p.HmPhone, p.WkPhone, 
               p.WirelessPhone, p.Email, a.ProcDescript, a.IsNewPatient
        FROM appointment a 
        JOIN patient p ON a.PatNum = p.PatNum 
        WHERE AptDateTime > CURRENT_TIMESTAMP() AND Op = %s
    """
    try:
        db_cursor.execute(query, (operatory,))
        appointments = db_cursor.fetchall()
        od_appointments = {}
        for row in appointments:
            fname, lname, apt_num, apt_start, pattern, operatory, home_phone, work_phone, mob_phone, email, procedures, new_patient = row
            apt_end = apt_start + timedelta(minutes=len(pattern) * 5)  # Calculate appointment end time
            description = f"Patient: {fname} {lname}\nPhones: {home_phone}, {work_phone}, {mob_phone}\n"
            description += f"Email: {email}\nProcedure: {procedures}\nNew Patient: {'Yes' if new_patient else 'No'}"
            subject = f"#OD: {apt_num} - {fname} {lname}"
            appt = Appointment(subject, description, f"Surgery {operatory}", apt_start, apt_end)
            od_appointments[subject] = appt
        return od_appointments
    except Exception as e:
        logging.error(f"Error fetching OpenDental appointments: {e}")
        raise

def get_google_appointments(gc_calendar_id):
    """Retrieve Google Calendar events for the specified operatory."""
    google_calendar_service = get_google_service("calendar")

    gc_appointments = {}

    try:
        # Create a request to list events from Google Calendar
        now = pendulum.now("UTC").isoformat()
        events_result = google_calendar_service.events().list(
            calendarId=gc_calendar_id,
            timeMin=now,
            maxResults=50000,
            singleEvents=True,
            orderBy='startTime',
            showDeleted=False
        ).execute()

        events = events_result.get('items', [])

        logging.info(f"Upcoming events: {len(events)}")

        if events:
            for event in events:
                if event['summary'].startswith("#OD: "):  # Only process OpenDental-created events
                    appt = Appointment(
                        summary=event['summary'],
                        description=event.get('description', ''),
                        start_time=pendulum.parse(event['start']['dateTime']),
                        end_time=pendulum.parse(event['end']['dateTime']),
                        location=event.get('location', ''),
                        event_id=event['id']
                    )
                    # Add to dictionary, ensuring unique descriptions
                    if appt.description not in gc_appointments:
                        gc_appointments[appt.description] = appt
        else:
            logging.error("No upcoming events found.")
            return None

    except Exception as e:
        logging.error(f"Error retrieving Google Calendar events: {e}")
        return None

    return gc_appointments


def handle_sync(operatory, gc_appointments, od_appointments, google_calendar_service = None, dry_run=False):
    """Sync OpenDental appointments (OD) with Google Calendar (GC)."""
    if google_calendar_service is None:
        google_calendar_service = get_google_service("calendar")
    if len(od_appointments) < 20:
        logging.error("Too little data received from Open Dental, expected at least 20")
        return

    if len(od_appointments) > 5000:
        logging.error("Too much data received from Open Dental, expected at most 5,000")
        return

    # Remove matching appointments (present in both OD and GC)
    for appt_desc in list(od_appointments.keys()):
        if appt_desc in gc_appointments:
            # Remove from both dictionaries since they match
            del gc_appointments[appt_desc]
            del od_appointments[appt_desc]

    logging.info(f"Creating {len(od_appointments)} events")
    logging.info(f"Deleting {len(gc_appointments)} events")

    # Delete events from Google Calendar that are no longer in OpenDental
    for appt_desc, appt in gc_appointments.items():
        try:
            if not dry_run:
                google_calendar_service.events().delete(calendarId=operatory, eventId=appt.event_id).execute()
                logging.info(f"Deleted the event: {appt.event_id}")
            else:
                logging.info(f"[Dry Run] Would have deleted event: {appt.event_id}")
        except Exception as e:
            logging.error(f"Error deleting event {appt.event_id}: {e}")

    # Create new events in Google Calendar for appointments in OpenDental but not in Google Calendar
    for appt_desc, appt in od_appointments.items():
        event = {
            'summary': appt.summary,
            'description': appt.description,
            'location': appt.location,
            'start': {'dateTime': appt.start_time.isoformat()},
            'end': {'dateTime': appt.end_time.isoformat()},
        }

        try:
            if not dry_run:
                created_event = google_calendar_service.events().insert(calendarId=operatory, body=event).execute()
                logging.info(f"Created event: {created_event['htmlLink']}")
            else:
                logging.info(f"[Dry Run] Would have created event: {event}")
        except Exception as e:
            logging.error(f"Error creating event for {appt_desc}: {e}")



def sync_calendar(debug_mode=False):
    """Sync appointments with Google Calendar."""
    for operatory_key, od_identifier, gc_calendar_id in CALENDAR_IDS:
        od_appts = get_od_appointments(od_identifier) # We dneed 1 not op1
        gc_appts = get_google_appointments(gc_calendar_id)
        handle_sync(operatory_key, gc_appts, od_appts, dry_run=debug_mode)
