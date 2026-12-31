Sahara Leopard 4.2.0 | ShellReturn
===================================

Use the backed-up FireWire SSD that passed 4.1.0 on the iBook.
Keep /s410 on the test volume and Sahara-Recovery-390 on the G4.
Keep the older HDD disconnected. Start the G4 from its own internal
Leopard system. If asked to initialize or repair the SSD, cancel
and stop.

Extract this entire folder onto the G4 internal Desktop. Open Terminal
as your normal user and paste the following line.

cd "$HOME/Desktop/Sahara-Leopard-4.2.0-ShellReturn" && bash stage420.sh

Enter the administrator password if prompted. Check the displayed
partition, FireWire connection, volume name /Volumes/SorbetG3-Test
and capacity in Disk Utility before answering y. The disk number
may change after reconnecting. Return or n cancels a new installation.

The script checks the restored supervisor, the 3.9.0 recovery files,
the five trial paths and the installed 4.1.0 files. It adds only
/s420 with c.sh, input and login.sh. If /s420 exists, the script
requires an exact match and leaves it in place. Boot files stay
unchanged. This package has no arming or restore step.

Wait for S420 G4 READY before moving to 01-G3.txt. At STOP leave the
SSD on the G4 and send the newest Sahara-4.2.0-report.txt or numbered
copy from the G4 Desktop. Send the Terminal output if no report exists.

Optional verification without installing uses bash stage420.sh check
from the extracted folder. CHECK OK alone means installation is pending.
