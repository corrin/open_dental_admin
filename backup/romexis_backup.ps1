<#
Full backup of the Romexis database (romexis_db on .\ROMEXIS).

Run nightly by a scheduled task on the server. Connects with Windows
authentication, so the task's account needs a SQL login with db_backupoperator
on romexis_db. The .BAK file itself is written by the SQL Server service
account, which needs write access to the backup folder.

The file name pattern matches the earlier expressmaint backups: Google Drive
sync uploads these files, and Daily Admin's BACKUP task looks for them there.

Retention keeps the newest $KeepCopies backups and deletes only after a
successful backup. It never deletes by age, so a gap in backups cannot wipe
the existing history.
#>
param(
    [string]$Instance = '.\ROMEXIS',
    [string]$Database = 'romexis_db',
    [string]$BackupFolder = 'E:\DB Backups\romexis_db',
    [int]$KeepCopies = 14
)

$ErrorActionPreference = 'Stop'

$stamp = Get-Date -Format 'yyyyMMddHHmm'
$file = Join-Path $BackupFolder "$($Database)_FullDBBackup_$stamp.BAK"

# -b makes sqlcmd exit non-zero on a SQL error; without it a failed BACKUP exits 0.
& sqlcmd -S $Instance -E -b -Q "BACKUP DATABASE [$Database] TO DISK = N'$file' WITH CHECKSUM, INIT"
if ($LASTEXITCODE -ne 0) {
    throw "Backup of $Database failed (sqlcmd exit code $LASTEXITCODE)"
}
if (-not (Test-Path $file)) {
    throw "sqlcmd reported success but $file does not exist"
}

# Names embed a fixed-width timestamp, so sorting by name is sorting by age.
Get-ChildItem $BackupFolder -Filter "$($Database)_FullDBBackup_*.BAK" |
    Sort-Object Name -Descending |
    Select-Object -Skip $KeepCopies |
    Remove-Item
