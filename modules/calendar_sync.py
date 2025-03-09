from typing import Dict, Optional

from modules.db_utils import get_database_connection
from modules.google_utils import get_google_service  # Assuming you have this defined in google_utils
from modules.config import CALENDAR_IDS, LOG_MESSAGES  # Assuming this is properly defined in config
import logging
from datetime import timedelta
import pendulum
from dataclasses import dataclass

@dataclass
class Appointment:
    fname: str
    lname: str
    apt_num: str
    location: str
    start_time: pendulum.DateTime
    end_time: pendulum.DateTime
    event_id: Optional[str] = None
    home_phone: Optional[str] = None
    work_phone: Optional[str] = None
    mob_phone: Optional[str] = None
    email: Optional[str] = None
    procedures: Optional[str] = None
    new_patient: Optional[bool] = None

    def __post_init__(self):
        # Ensure all fields are converted to the expected types
        self.fname = str(self.fname)
        self.lname = str(self.lname)
        self.apt_num = str(self.apt_num)
        self.location = str(self.location)

        # Ensure start_time and end_time are pendulum.DateTime objects
        if not isinstance(self.start_time, pendulum.DateTime):
            self.start_time = pendulum.parse(str(self.start_time))
        if not isinstance(self.end_time, pendulum.DateTime):
            self.end_time = pendulum.parse(str(self.end_time))

        # Optional fields: event_id, home_phone, work_phone, mob_phone, email, procedures
        self.event_id = str(self.event_id) if self.event_id is not None else None
        self.home_phone = str(self.home_phone) if self.home_phone is not None else None
        self.work_phone = str(self.work_phone) if self.work_phone is not None else None
        self.mob_phone = str(self.mob_phone) if self.mob_phone is not None else None
        self.email = str(self.email) if self.email is not None else None
        self.procedures = str(self.procedures) if self.procedures is not None else None

        # Ensure new_patient is a boolean
        if self.new_patient is not None:
            self.new_patient = bool(self.new_patient)

    @property
    def subject(self):
        return f"#OD: {self.fname} {self.lname} #{self.apt_num}"

    @property
    def full_name(self):
        return f"{self.fname} {self.lname}"

    @property
    def description(self):
        desc = f"Patient: {self.fname} {self.lname}\nPhones: {self.home_phone}, {self.work_phone}, {self.mob_phone}\n"
        desc += f"Email: {self.email}\nProcedure: {self.procedures}\nNew Patient: {'Yes' if self.new_patient else 'No'}"
        return desc

    def __hash__(self):
        # Use a tuple of unique attributes to define the hash
        return hash((self.full_name, self.apt_num, self.start_time))

    def __eq__(self, other):
        if isinstance(other, Appointment):
            return (self.fname, self.lname, self.apt_num, self.start_time) == \
                   (other.fname, other.lname, other.apt_num, other.start_time)
        return False


def get_od_appointments(operatory_key: str, od_identifier: str, gc_calendar_id: str) -> Dict[str, Appointment]:
    """Retrieve OpenDental appointments for the specified operatory."""
    db_conn, db_cursor = get_database_connection()  # Using the correct connection method you provided

    query = """
        SELECT p.Fname, p.Lname, a.AptNum, a.AptDateTime, a.Pattern, a.Op, p.HmPhone, p.WkPhone, 
               p.WirelessPhone, p.Email, a.ProcDescript, a.IsNewPatient
        FROM appointment a 
        JOIN patient p ON a.PatNum = p.PatNum 
        WHERE AptDateTime > CURRENT_TIMESTAMP() AND Op = %s
    """

    try:
        db_cursor.execute(query, (od_identifier,))
        appointments = db_cursor.fetchall()
    except Exception as e:
        logging.error(f"Error executing query: {e}")
        appointments = []

    od_appointments: Dict[str, Appointment] = {}
    for row in appointments:
        fname = row['Fname']
        lname = row['Lname']
        apt_num = row['AptNum']
        apt_start = row['AptDateTime']
        pattern = row['Pattern']
        operatory = row['Op']
        home_phone = row['HmPhone']
        work_phone = row['WkPhone']
        mob_phone = row['WirelessPhone']
        email = row['Email']
        procedures = row['ProcDescript']
        new_patient = row['IsNewPatient']
        apt_end = apt_start + timedelta(minutes=len(pattern) * 5)  # Calculate appointment end time

        # Workaround a bug.  OD says 08:00+0000 when it's actually 08:00+1200
        # We need to overwrite the TZ rather than change it.
        od_appt_start_time_local = apt_start.replace(tzinfo=pendulum.timezone("Pacific/Auckland"))
        od_appt_end_time_local = apt_end.replace(tzinfo=pendulum.timezone("Pacific/Auckland"))

        # Create the Appointment object
        appt = Appointment(
            fname=fname.strip() if fname else '',
            lname=lname.strip() if lname else '',
            apt_num=str(apt_num),
            location=f"Surgery {operatory}",
            start_time=od_appt_start_time_local,
            end_time=od_appt_end_time_local,
            home_phone=home_phone.strip() if home_phone else None,
            work_phone=work_phone.strip() if work_phone else None,
            mob_phone=mob_phone.strip() if mob_phone else None,
            email=email.strip() if email else None,
            procedures=procedures.strip() if procedures else None,
        )
        od_appointments[apt_num] = appt

    return od_appointments


def get_google_appointments(operatory_key, od_identifier, gc_calendar_id):
    """Retrieve Google Calendar appointments for the specified calendar."""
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

        logging.info(f"Staff: {operatory_key} Upcoming events: {len(events)}")

        for event in events:
            if event['summary'].startswith("#OD:"):
                try:
                    # Parse summary to extract fname, lname, and apt_num
                    summary_parts = event['summary'].split("#OD: ")[1].split("#")
                    patient_name = summary_parts[0].strip()
                    is_new_patient = patient_name.startswith("NP ")
                    if is_new_patient:
                        fname, lname = patient_name[3:].strip().split(maxsplit=1)  # Remove 'NP ' and split
                    else:
                        fname, lname = patient_name.split(maxsplit=1)  # Regular splitting for other names

                    apt_num = summary_parts[1].strip()

                    appt = Appointment(
                        fname=fname,
                        lname=lname,
                        apt_num=apt_num,
                        location=event.get('location', ''),
                        start_time=pendulum.parse(event['start']['dateTime']),
                        end_time=pendulum.parse(event['end']['dateTime']),
                        event_id=event['id'],
                        new_patient=is_new_patient,
                    )

                    gc_appointments[appt.subject] = appt
                except (IndexError, ValueError) as e:
                    logging.error(f"Error parsing event summary: {event['summary']} - {e}")
    except Exception as e:
        logging.error(f"Error retrieving Google Calendar events: {e}")
        return None

    return gc_appointments
## Bug to come back to: ERROR:root:Error parsing event summary: #OD:  Jose Esen Palencia #39898 - too many values to unpack (expected 2)



def handle_sync(operatory, gc_appointments, od_appointments, gc_calendar_id, google_calendar_service=None, dry_run=False):
    """Sync OpenDental appointments with Google Calendar."""
    if google_calendar_service is None:
        google_calendar_service = get_google_service("calendar")

    # Check data consistency
    if len(od_appointments) < 20 or len(od_appointments) > 5000:
        logging.error(f"{operatory}, Suspicious number of appointments from Open Dental: {len(od_appointments)}")
        return

    # Prepare sets for creation and deletion
    gc_appt_hashes = {hash(gc_appt) for gc_appt in gc_appointments.values()}
    od_appt_hashes = {hash(od_appt) for od_appt in od_appointments.values()}

    # Determine appointments to delete from GC
    appts_to_delete = gc_appt_hashes - od_appt_hashes  # Exists in GC but not in OD

    # Determine appointments to create in GC
    appts_to_create = od_appt_hashes - gc_appt_hashes  # Exists in OD but not in GC

    logging.info(f"Creating {len(appts_to_create)} events for {operatory}")
    logging.info(f"Deleting {len(appts_to_delete)} events for {operatory}")


    appointments_to_delete = [gc_appt for gc_appt in gc_appointments.values() if hash(gc_appt) in appts_to_delete]
    appointments_to_create = [od_appt for od_appt in od_appointments.values() if hash(od_appt) in appts_to_create]


    delete_appointments(appointments_to_delete, gc_calendar_id, google_calendar_service, dry_run)
    create_appointments(appointments_to_create, gc_calendar_id, google_calendar_service, dry_run)


def delete_appointments(appts_to_delete, gc_calendar_id, google_calendar_service, dry_run):
    """Delete events from Google Calendar that are no longer in OpenDental."""
    for appt in appts_to_delete:
        try:
            if not dry_run:
                google_calendar_service.events().delete(calendarId=gc_calendar_id, eventId=appt.event_id).execute()
                logging.info(f"Deleted the event: {appt.event_id}")
            else:
                logging.info(f"[Dry Run] Would have deleted event: {appt.event_id}")
        except Exception as e:
            logging.error(f"Error deleting event {appt.event_id}: {e}")


def create_appointments(appts_to_create, gc_calendar_id, google_calendar_service, dry_run):
    """Create new events in Google Calendar for appointments in OpenDental but not in Google Calendar."""
    for appt in appts_to_create:
        event = {
            'summary': appt.subject,
            'description': appt.description,
            'location': appt.location,
            'start': {'dateTime': appt.start_time.isoformat()},
            'end': {'dateTime': appt.end_time.isoformat()},
        }

        try:
            if not dry_run:
                created_event = google_calendar_service.events().insert(calendarId=gc_calendar_id, body=event).execute()
                logging.info(f"Created event: {created_event['htmlLink']}")
            else:
                logging.info(f"[Dry Run] Would have created event: {event}")
        except Exception as e:
            logging.error(f"Error creating event for {appt.subject}: {e}")


def sync_calendar(debug_mode=False):
    """Sync appointments with Google Calendar."""
    try:
        for operatory_key, od_identifier, gc_calendar_id in CALENDAR_IDS:
            # operatory_key = "Andrea's Appointments"
            # od_identifier = 1
            # gc_calendar_id = "c_3t0vspg3kidn0amacrmauhfp84..."

            # Special case for Rebecca's Appointments
            if operatory_key == "Rebecca's Appointments":
                logging.info("Skipping Rebecca's appointments as she's not currently working.")
                continue  # Skip syncing Rebecca's calendar

            # Get OpenDental and Google Calendar appointments
            od_appts = get_od_appointments(operatory_key, od_identifier, gc_calendar_id)
            gc_appts = get_google_appointments(operatory_key, od_identifier, gc_calendar_id)

            # Sync the appointments between OpenDental and Google Calendar
            handle_sync(operatory_key, gc_appts, od_appts, gc_calendar_id, dry_run=debug_mode)
        # If we reach here, the entire sync process succeeded
        logging.info(LOG_MESSAGES["CALENDAR"]["SUCCESS"])
        return True

    except Exception as e:
        # If something goes wrong during the process, log the overall failure
        logging.error(LOG_MESSAGES["CALENDAR"]["FAILURE"].format(error=str(e)))
        return False
