# Cult of the Lamb Save Sync & Backup Utility

A utility with a graphical user interface (GUI) for patching Cult of the Lamb save files between Nintendo Switch and PC (Steam).

> **Compatibility note:** this utility has been tested and verified only with Cult of the Lamb **1.5.25** (PC build **1.5.25.1049**, Switch **1.5.24**). Other game versions may work, but they are not verified — a save-format change can break patching.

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
   - from the SD card (`/JKSV/Cult of the Lamb/<profile> - <date>.zip`), or
   - via FTP manually.
3. Run `SaveSync.exe` (or `python SaveSyncGUI.py`) on PC.
4. In the **Switch Save Import (Local File)** section, click **File** and select the JKSV `.zip`. You can also:
   - click **Folder** and select an already extracted JKSV backup folder, or
   - type the path to a raw `slot_NMP` / `meta_NMP` file.
5. Click **Patch Local Save -> PC**.
6. The utility will automatically:
   - Read the selected local save (no FTP pull).
   - Decompress LZ4 blocks and decode MessagePack structures.
   - Patch Twitch settings to be PC-compatible and expand the save array to the PC size of 1396 elements.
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
4. Enter the Switch IP address, FTP port, JKSV profile name, and JKSV SD path in the **Switch FTP Sync Settings** section.
5. Click **Switch -> PC (FTP)**.
6. The utility will automatically:
   - Download the latest backup via FTP.
   - Decompress LZ4 blocks and decode MessagePack structures.
   - Patch Twitch settings to be PC-compatible and expand the save array to the PC size of 1396 elements.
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
   - Adapt structures for Switch (reset TwitchSettings to null and decrease the array size to 1395 elements).
   - Compress the slots and metadata back into LZ4 blocks with the Switch "MP" header.
   - Write them into a copy of the original JKSV archive named `sync_PC - [date].zip`.
   - Upload this ZIP archive back to the Switch under the JKSV backups folder (if FTP is reachable).
5. On Switch, open JKSV, select Cult of the Lamb, find the backup named `sync_PC - [date]` in the list, and press Restore.
6. Launch the game on Switch to load the imported progress.
7. enjoy!

---

## Building for Windows 11

### Option A: Prebuilt release (GitHub Actions)

Every push to `main` (and every manual run) builds a Windows package as a workflow artifact. Pushing a `v*` tag also publishes a GitHub Release.

1. Open the **Actions** tab of the repository.
2. Select **Build and Release** -> **Run workflow** (or wait for the build on push).
3. Download the `windows-release` artifact and extract `SaveSync_Windows_Release.zip`.

### Option B: Build locally on Windows 11

Requirements: Python 3.10+ from python.org (with "Add python.exe to PATH") and Node.js 18+.

1. Clone/download the repository and open PowerShell in its folder.
2. Run the build script:
   ```powershell
   .\build_windows.ps1
   ```
3. The ready-to-use folder is `SaveSync_Windows_Release\` with `SaveSync.exe`, `patch_switch_binary.js`, and `node_modules`. Launch `SaveSync.exe`.

Manual equivalent:

```powershell
python -m pip install --upgrade pip
python -m pip install pycryptodome pyinstaller
npm install --omit=dev
python -m PyInstaller --onefile --windowed --name=SaveSync SaveSyncGUI.py
```

Keep `SaveSync.exe`, `patch_switch_binary.js`, `package.json`, and `node_modules` in the same folder.

---

Made by Sanchos from https://sanchos.su
