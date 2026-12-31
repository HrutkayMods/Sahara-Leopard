Sahara Leopard 4.1.0 | ConsoleShell
===================================

Start on the G4 running its internal Leopard system. Use the same
backed-up 9L31b FireWire test SSD that showed S400P STATUS BASELINE.
Keep the old HDD disconnected and keep Sahara-Recovery-390 intact.
If the drive asks for initialization or repair, cancel and stop.

Extract the entire folder onto the G4 internal Desktop. As your
normal account, paste this line into Terminal.

cd "$HOME/Desktop/Sahara-Leopard-4.1.0-ConsoleShell" && bash stage410.sh

Enter the admin password if prompted. Confirm /Volumes/SorbetG3-Test,
the partition, capacity and FireWire connection in Disk Utility before
answering y. A partition number can change after reconnecting.
Return or n cancels a new installation.

The S390 and S400P lines check the restored setup. Only /s410 is
added to the SSD. It contains c.sh, login.sh and input. An existing
folder must match exactly. The script leaves the startup files alone.
There is no arm or restore step in this package.

Require S410 G4 READY before continuing to 01-G3.txt. On STOP leave
the SSD on the G4 and send the latest Sahara-4.1.0-report.txt or its
numbered copy on the G4 Desktop. If missing, send the Terminal output.
The optional command bash stage410.sh check verifies without installing.
