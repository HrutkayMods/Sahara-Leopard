Sahara Leopard 4.0.0  |  BootHandoff
G4 CHECK FIRST  |  iBook G3  |  9L31b

This is a single-user startup experiment. A successful run reaches
a diagnostic process in place of the login shell and waits there.
There is no s400 c command. Do not run the generated programs by hand.

1. Start the G4 from its internal Leopard disk. Keep the failing HDD
   disconnected. Attach the same 3.9.0 test SSD over FireWire. Check
   its physical identity and /Volumes/SorbetG3-Test in Disk Utility.
   Cancel and stop on any request to initialize or repair a drive.

2. Keep Sahara-Recovery-390 on your internal G4 Desktop. Extract this
   entire folder beside it. In Terminal, as your normal user, paste

cd "$HOME/Desktop/Sahara-Leopard-4.0.0-BootHandoff" && bash stage400.sh check

3. Look for S400P CHECK COMPLETE at the end. The earlier S390 lines
   are the reference checks. The G4 reads the test volume, builds the
   proposed images in memory and saves a report on its own Desktop.
   It makes no trial changes to the SSD.

4. Send Sahara-4.0.0-PID1-check.txt or its newest numbered copy, even
   if the check stops. If a report is missing, send the Terminal output.
   Leave the SSD on the G4. Review this result before arming.

Read 01-TRIAL-AND-RESTORE.txt before any switch. Keep it on the G4.
Use only an expendable test SSD with a separate verified backup.
The 3.9.0 supervisor copy covers one file. It cannot recover a disk.
Arming replaces the active startup program until a manual G4 restore.
The boot could hang, panic, restart or cause writes and filesystem
damage. A successful 3.9.0 recovery check did not test this boot.

AUDIT.txt describes the trial and host tests. Only stage400.sh and
startup400.py run on the G4. The test_*.py files are for development.
Keep generated system files, the recovery folder and reports private.
