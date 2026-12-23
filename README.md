# Cult of the Lamb Save Sync & Backup Utility

A utility with a GUI for patching Cult of the Lamb save files between Nintendo Switch and PC (Steam).

> **Compatibility :** this utility has been tested and verified with Cult of the Lamb **PC 1.5.26.1060** and **Switch 1.5.27, 1.5.28 and 1.5.29**. Other game versions may work, but they are not verified - a save-format change can break patching.

The Switch -> PC direction supports two modes: download the latest JKSV backup from the console over FTP (original mode), or patch a local save file that is already on your PC (offline mode). Both use the same patcher and deploy to the PC saves folder.

---

## Transfer Requirements

1. On PC:
   - Python 3 installed (to run source code, if not using the compiled executable).
   - Node.js (version 16 or higher) installed to process MessagePack and LZ4 data.
   - For Linux users: Tkinter must be installed. On Arch Linux, install it via `sudo pacman -S tk`.
   - Steam Cloud disabled in the properties of Cult of the Lamb in Steam (to prevent Steam from overwriting synchronized files with older cloud copies).

2. On Nintendo Switch (modded console):
   - JKSV save manager installed (used to create/restore backups).
   - FTP server is needed for the **Switch -> PC (FTP)** mode and for automatically uploading the PC -> Switch backup. The local-file patch mode works without it.

---

## Instructions: Patching a local Switch save (Switch -> PC, offline)

This mode takes a Switch save that already exists on your PC, fixes version incompatibilities, resolves the follower AI freeze bug (TwitchSettings null-pointer freeze), and deploys it to the PC saves folder.

1. Launch the game on Switch, open JKSV, select Cult of the Lamb, and create a backup (Create Backup).
2. Copy the backup to your PC, either:
   - from the SD card (`/JKSV/Cult of the Lamb/<any name>.zip` — archive names do not matter), or
   - via FTP manually.
3. Run `SaveSync.exe` (or `python SaveSyncGUI.py`) on PC.
4. In the **Switch Save Import (Local File)** section, click **File** and select the JKSV `.zip`. You can also:
   - click **Folder** and select an already extracted JKSV backup folder, or
   - type the path to a raw `slot_NMP` / `meta_NMP` file.
5. Click **Patch Local Save -> PC**.
6. The utility will automatically:
   - Read the selected local save (no FTP pull).
   - Decompress LZ4 blocks and decode MessagePack structures.
   - Patch Twitch settings to be PC-compatible, expand the save array to the PC size of 1397 elements, and convert persistence to PC `persistence.json`.
   - Encrypt the files to PC standard (AES-128-CBC) and deploy them to your Steam saves folder.
   - Keep a copy of the original Switch ZIP so PC -> Switch can reuse it as a template.
7. Launch the game on PC and load the corresponding save slot.
8. enjoy!

---

## Instructions: Syncing from Switch to PC over FTP (Switch -> PC Sync)

This is the original mode: the utility downloads the latest JKSV backup from the console itself.

1. Launch the game on Switch, open JKSV, select Cult of the Lamb, and create a backup (Create Backup).
2. Start the FTP server on Switch and note the IP address and port.
3. Run `SaveSync.exe` (or `python SaveSyncGUI.py`) on PC.
4. Enter the Switch IP address, FTP port, and JKSV SD path in the **Switch FTP Sync Settings** section. The utility picks the newest `.zip` containing save files, regardless of its name. The Profile / Username field is used as the prefix for newly generated PC -> Switch backup archives.
5. Click **Switch -> PC (FTP)**.
6. The utility will automatically:
   - Download the latest backup via FTP.
   - Decompress LZ4 blocks and decode MessagePack structures.
   - Patch Twitch settings to be PC-compatible, expand the save array to the PC size of 1397 elements, and convert persistence to PC `persistence.json`.
   - Encrypt the files to PC standard (AES-128-CBC) and deploy them to your Steam saves folder.
7. Launch the game on PC and load the corresponding save slot.
8. enjoy!

---

## Instructions: Syncing from PC to Switch (PC -> Switch Sync)

This mode takes your current PC saves, adapts them for Switch, and builds a JKSV-compatible backup archive.

1. Ensure that you have at least one previously created backup in JKSV on your Switch. Its ZIP must be available to the utility: importing a local Switch save (above) keeps a copy automatically, or you can place the ZIP next to the utility manually.
2. Optional: start the FTP server on Switch and fill in the FTP fields. If you leave the console off/disconnected, the utility still generates the ZIP; copy it to the SD card manually.
3. In the utility on PC, click the **PC -> Switch Sync** button.
4. The utility will automatically:
   - Read your active PC saves.
   - Decrypt and decompress them.
   - Adapt structures for Switch (reset TwitchSettings to null, match the slot length expected by the selected Switch backup: 1395 for 1.5.27 and older slots, 1397 for 1.5.28/1.5.29, and convert `persistence.json` back to Switch `persistence`).
   - Compress the slots and metadata back into the Switch "MP" format, matching the metadata compression and version of the base backup (e.g. 1.5.29).
   - Write them into a copy of the original JKSV archive named `<Profile / Username> - [date].zip` (for example `sanchos - 2026-12-23_16-35-14.zip`).
   - Upload this ZIP archive back to the Switch under the JKSV backups folder (if FTP is reachable).
5. On Switch, open JKSV, select Cult of the Lamb, find the backup named `<Profile / Username> - [date]` in the list, and press Restore.
6. Launch the game on Switch to load the imported progress.
7. enjoy!

---

## Configuration (`config.json`)

The utility stores its settings in `config.json` next to `SaveSyncGUI.py` / `SaveSync.exe` (created automatically after the first save). You can edit it manually while the app is closed:

```json
{
    "switch_ip": "192.168.1.XXX",
    "ftp_port": 5000,
    "profile_name": "user",
    "jksv_folder": "/JKSV/Cult of the Lamb",
    "pc_save_dir": "",
    "local_save_path": ""
}
```

- `profile_name` — Switch profile / username. Used as the prefix of PC -> Switch archives and shown in the GUI as **Profile / Username**.
- `jksv_folder` — JKSV saves folder on the Switch FTP server. If it is not found, the utility also searches common paths under `/JKSV` case-insensitively.
- `pc_save_dir` — custom PC saves folder. Leave empty (`""`) to auto-detect the Steam/Proton saves folder.
- `local_save_path` — last selected local Switch save (`.zip`, extracted folder, or raw file); can also be edited in the GUI.
- `switch_ip` / `ftp_port` — Switch FTP server address and port.

All paths can use `/` or Windows `\` separators. Relative paths are resolved from the folder containing the utility.

---

## License

MIT — see [LICENSE](LICENSE).

---

Made by Sanchos from https://sanchos.su
