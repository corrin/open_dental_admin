# Open Dental Admin

Admin tasks for the practice server, run every 15 minutes by the `\Daily Admin` scheduled task (`main.py`).

- `BACKUP` checks Google Drive for a Romexis database backup less than 26 hours old.
- `EMAIL` sends a summary of the log to admin@massey-smiles.co.nz.

`backup/romexis_backup.ps1` takes the nightly Romexis backup that `BACKUP` checks for.
