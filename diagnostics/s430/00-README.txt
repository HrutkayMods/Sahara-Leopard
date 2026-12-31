Sahara Leopard 4.3.0 | NativeRelay
===================================

Start on the G4's internal Leopard system. Use the backed-up FireWire
SSD that passed 4.2.0 on the iBook. Keep /s410 and /s420 on the SSD
and Sahara-Recovery-390 on the G4. Leave the old HDD disconnected.
Cancel and stop if asked to initialize or repair the SSD.

Extract the entire folder onto the G4's internal Desktop. Open
Terminal as your normal user and paste this line.

cd "$HOME/Desktop/Sahara-Leopard-4.3.0-NativeRelay" && bash stage430.sh

Enter the administrator password if prompted. Check the partition,
capacity, FireWire connection and volume /Volumes/SorbetG3-Test
against Disk Utility. Disk numbers can change after reconnecting.
Only answer y if the displayed target is the intended test SSD.
Return or n cancels a new installation.

The script checks the restored supervisor, recovery files, trial
paths and prior installations. It adds only /s430 on the SSD with
c.sh, login.sh, input and a standalone PowerPC helper named relay.
An existing /s430 must match exactly. Keep the SSD idle until the
script finishes. Boot files stay unchanged. No arming or restore
step is needed for this test.

Wait for S430 G4 READY before following 01-G3.txt. At STOP, leave
the SSD on the G4 and send the latest Sahara-4.3.0-report.txt or
numbered copy on the G4 Desktop. Send Terminal output if there is
no report. Leave any partial installation in place for review.

Optional verification without installation from the extracted folder

bash stage430.sh check

CHECK OK alone means installation is still pending.
