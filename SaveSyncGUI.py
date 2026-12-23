import os
import re
import sys
import shutil
import ftplib
import io
import gzip
import json
import zipfile
import subprocess
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

import platform
try:
    from Crypto.Cipher import AES
    from Crypto.Random import get_random_bytes
except ImportError:
    print("Installing pycryptodome...")
    pip_cmd = [sys.executable, "-m", "pip", "install", "pycryptodome"]
    if platform.system() != "Windows":
        pip_cmd.append("--break-system-packages")
    subprocess.check_call(pip_cmd)
    from Crypto.Cipher import AES
    from Crypto.Random import get_random_bytes

if getattr(sys, 'frozen', False):
    CULT_SYNC_DIR = os.path.dirname(sys.executable)
else:
    CULT_SYNC_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_PATH = os.path.join(CULT_SYNC_DIR, "config.json")
if platform.system() == "Windows":
    PC_SAVE_DIR = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\Massive Monster\Cult Of The Lamb\saves")
else:
    _home = os.path.expanduser("~")
    _proton_path = os.path.join(_home, ".local/share/Steam/steamapps/compatdata/1313140/pfx/drive_c/users/steamuser/AppData/LocalLow/Massive Monster/Cult Of The Lamb/saves")
    _native_path = os.path.join(_home, ".config/unity3d/Massive Monster/Cult Of The Lamb/saves")
    if os.path.exists(_proton_path):
        PC_SAVE_DIR = _proton_path
    elif os.path.exists(_native_path):
        PC_SAVE_DIR = _native_path
    else:
        PC_SAVE_DIR = _proton_path
if os.environ.get("CULT_PC_SAVE_DIR"):
    PC_SAVE_DIR = os.environ["CULT_PC_SAVE_DIR"]
BACKUPS_DIR = os.path.join(CULT_SYNC_DIR, "backups")

class SaveSyncApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Cult of the Lamb Save Sync & Backup Utility")
        self.root.geometry("850x650")
        self.root.configure(bg="#181825")
        

        self.style = ttk.Style()
        self.style.theme_use('clam')
        

        self.bg_color = "#181825"
        self.card_color = "#1e1e2e"
        self.text_color = "#cdd6f4"
        self.green = "#a6e3a1"
        self.blue = "#89b4fa"
        self.red = "#f38ba8"
        self.accent = "#b4befe"
        

        self.style.configure('.', background=self.card_color, foreground=self.text_color)
        self.style.configure('TLabel', background=self.card_color, foreground=self.text_color, font=("Segoe UI", 10))
        self.style.configure('Header.TLabel', font=("Segoe UI", 12, "bold"), foreground=self.accent)
        self.style.configure('TEntry', fieldbackground="#313244", foreground=self.text_color, insertcolor=self.text_color)
        

        self.config = self.load_config()
        
        self.setup_ui()
        self.refresh_backups_list()
        self.log("Utility started successfully. Ready to patch local saves.")
        self.log(f"PC saves folder: {PC_SAVE_DIR}")
        self.log("Compatibility: tested/verified with Cult of the Lamb PC 1.5.26.1060 / Switch 1.5.27-1.5.29.")

    def load_config(self):
        import json
        default_config = {
            "switch_ip": "192.168.1.X",
            "ftp_port": 5000,
            "profile_name": "user",
            "jksv_folder": "/JKSV/Cult of the Lamb",
            "pc_save_dir": "",
            "local_save_path": ""
        }
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    default_config.update(json.load(f))
            except Exception as e:
                self.log(f"Error loading config.json: {e}")
        pc_dir = (default_config.get("pc_save_dir") or "").strip()
        if pc_dir:
            pc_dir = os.path.expandvars(os.path.expanduser(pc_dir))
            if not os.path.isabs(pc_dir):
                pc_dir = os.path.abspath(os.path.join(CULT_SYNC_DIR, pc_dir))
            global PC_SAVE_DIR
            PC_SAVE_DIR = pc_dir
        return default_config

    def save_config(self):
        import json
        self.config["local_save_path"] = self.local_entry.get().strip()
        self.config["switch_ip"] = self.ip_entry.get().strip()
        try:
            self.config["ftp_port"] = int(self.port_entry.get().strip())
        except ValueError:
            pass
        self.config["profile_name"] = self.profile_entry.get().strip() or "sanchos"
        self.config["jksv_folder"] = self.jksv_entry.get().strip()
        
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
            self.log("Settings saved to config.json.")
        except Exception as e:
            self.log(f"Failed to save settings: {e}")

    def setup_ui(self):

        main_frame = tk.Frame(self.root, bg=self.bg_color)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=15)
        
        left_panel = tk.Frame(main_frame, bg=self.card_color, bd=1, relief=tk.SOLID, highlightbackground="#313244")
        left_panel.place(relx=0.0, rely=0.0, relwidth=0.48, relheight=0.6)
        
        lbl = ttk.Label(left_panel, text="Switch Save Import (Local File)", style="Header.TLabel")
        lbl.pack(anchor=tk.W, padx=15, pady=(10, 5))
        
        local_frame = tk.Frame(left_panel, bg=self.card_color)
        local_frame.pack(fill=tk.X, padx=15)
        local_frame.columnconfigure(0, weight=1)
        
        self.local_entry = ttk.Entry(local_frame)
        self.local_entry.insert(0, self.config.get("local_save_path", ""))
        self.local_entry.grid(row=0, column=0, sticky=tk.EW)
        
        browse_file_btn = tk.Button(local_frame, text="📄 File", font=("Segoe UI", 8, "bold"),
                                    bg="#313244", fg=self.text_color, activebackground="#45475a",
                                    activeforeground=self.text_color, bd=0, cursor="hand2",
                                    command=self.browse_save_file)
        browse_file_btn.grid(row=0, column=1, padx=(4, 0))
        
        browse_dir_btn = tk.Button(local_frame, text="📁 Folder", font=("Segoe UI", 8, "bold"),
                                   bg="#313244", fg=self.text_color, activebackground="#45475a",
                                   activeforeground=self.text_color, bd=0, cursor="hand2",
                                   command=self.browse_save_folder)
        browse_dir_btn.grid(row=0, column=2, padx=(4, 0))
        
        hint = ttk.Label(left_panel, text="JKSV .zip, extracted JKSV folder, or raw slot_NMP / meta_NMP file",
                         font=("Segoe UI", 8, "italic"), foreground="#a6adc8")
        hint.pack(anchor=tk.W, padx=15, pady=(2, 6))
        
        local_btn_frame = tk.Frame(left_panel, bg=self.card_color)
        local_btn_frame.pack(fill=tk.X, padx=15, pady=(0, 6))
        
        self.local_btn = tk.Button(local_btn_frame, text="📥 Patch Local Save ➔ PC", font=("Segoe UI", 10, "bold"),
                                   bg=self.green, fg="#11111b", activebackground="#a6e3a1", bd=0, cursor="hand2",
                                   command=self.run_local_sync)
        self.local_btn.pack(fill=tk.X)
        
        ftp_lbl = ttk.Label(left_panel, text="Switch FTP Sync Settings", style="Header.TLabel")
        ftp_lbl.pack(anchor=tk.W, padx=15, pady=(0, 2))
        
        fields_frame = tk.Frame(left_panel, bg=self.card_color)
        fields_frame.pack(fill=tk.BOTH, expand=True, padx=15)
        
        ttk.Label(fields_frame, text="Switch IP-Address:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.ip_entry = ttk.Entry(fields_frame)
        self.ip_entry.insert(0, self.config["switch_ip"])
        self.ip_entry.grid(row=0, column=1, sticky=tk.EW, pady=2, padx=5)
        
        ttk.Label(fields_frame, text="FTP Port:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.port_entry = ttk.Entry(fields_frame)
        self.port_entry.insert(0, str(self.config["ftp_port"]))
        self.port_entry.grid(row=1, column=1, sticky=tk.EW, pady=2, padx=5)
        
        ttk.Label(fields_frame, text="Profile / Username:").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.profile_entry = ttk.Entry(fields_frame)
        self.profile_entry.insert(0, self.config["profile_name"])
        self.profile_entry.grid(row=2, column=1, sticky=tk.EW, pady=2, padx=5)
        
        ttk.Label(fields_frame, text="JKSV SD Path:").grid(row=3, column=0, sticky=tk.W, pady=2)
        self.jksv_entry = ttk.Entry(fields_frame)
        self.jksv_entry.insert(0, self.config["jksv_folder"])
        self.jksv_entry.grid(row=3, column=1, sticky=tk.EW, pady=2, padx=5)
        
        fields_frame.columnconfigure(1, weight=1)
        
        ftp_btn_frame = tk.Frame(left_panel, bg=self.card_color)
        ftp_btn_frame.pack(fill=tk.X, padx=15, pady=(6, 10))
        
        self.sync_btn = tk.Button(ftp_btn_frame, text="📥 Switch ➔ PC (FTP)", font=("Segoe UI", 9, "bold"),
                                  bg=self.green, fg="#11111b", activebackground="#a6e3a1", bd=0, cursor="hand2",
                                  command=self.run_switch_sync)
        self.sync_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        
        self.export_btn = tk.Button(ftp_btn_frame, text="📤 PC ➔ Switch", font=("Segoe UI", 9, "bold"),
                                    bg=self.accent, fg="#11111b", activebackground="#b4befe", bd=0, cursor="hand2",
                                    command=self.run_pc_to_switch_sync)
        self.export_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        right_panel = tk.Frame(main_frame, bg=self.card_color, bd=1, relief=tk.SOLID, highlightbackground="#313244")
        right_panel.place(relx=0.52, rely=0.0, relwidth=0.48, relheight=0.6)
        
        lbl2 = ttk.Label(right_panel, text="PC Save Backups Manager", style="Header.TLabel")
        lbl2.pack(anchor=tk.W, padx=15, pady=10)
        
        list_frame = tk.Frame(right_panel, bg=self.card_color)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=15)
        
        self.backups_listbox = tk.Listbox(list_frame, bg="#313244", fg=self.text_color, bd=0,
                                          selectbackground=self.accent, selectforeground="#11111b",
                                          font=("Segoe UI", 10))
        self.backups_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.backups_listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.backups_listbox.config(yscrollcommand=scrollbar.set)
        
        btn_frame = tk.Frame(right_panel, bg=self.card_color)
        btn_frame.pack(fill=tk.X, padx=15, pady=15)
        
        self.backup_btn = tk.Button(btn_frame, text="💾 Backup PC Saves", font=("Segoe UI", 10, "bold"),
                                    bg=self.blue, fg="#11111b", activebackground="#89b4fa", bd=0, cursor="hand2",
                                    command=self.create_pc_backup)
        self.backup_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        
        self.restore_btn = tk.Button(btn_frame, text="🔄 Restore Selected", font=("Segoe UI", 10, "bold"),
                                     bg=self.accent, fg="#11111b", activebackground="#b4befe", bd=0, cursor="hand2",
                                     command=self.restore_pc_backup)
        self.restore_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)
        
        console_frame = tk.Frame(main_frame, bg=self.card_color, bd=1, relief=tk.SOLID, highlightbackground="#313244")
        console_frame.place(relx=0.0, rely=0.65, relwidth=1.0, relheight=0.35)
        
        console_header_frame = tk.Frame(console_frame, bg=self.card_color)
        console_header_frame.pack(fill=tk.X, padx=15, pady=5)
        
        lbl3 = ttk.Label(console_header_frame, text="Console Log Output", style="Header.TLabel")
        lbl3.pack(side=tk.LEFT)
        
        lbl_author = ttk.Label(console_header_frame, text="Made by Sanchos from sanchos.su", font=("Segoe UI", 9, "italic"), foreground="#a6adc8")
        lbl_author.pack(side=tk.RIGHT)
        
        self.log_area = scrolledtext.ScrolledText(console_frame, bg="#11111b", fg=self.text_color, bd=0,
                                                  insertbackground=self.text_color, font=("Consolas", 10))
        self.log_area.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 15))

    def log(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_area.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_area.see(tk.END)
        self.root.update_idletasks()


    def browse_save_file(self):
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title="Select Switch save / JKSV backup",
            filetypes=[
                ("JKSV backup", "*.zip"),
                ("Switch save files", "slot_*MP meta_*MP persistence"),
                ("All files", "*.*"),
            ],
        )
        if path:
            self.local_entry.delete(0, tk.END)
            self.local_entry.insert(0, path)

    def browse_save_folder(self):
        from tkinter import filedialog
        path = filedialog.askdirectory(title="Select extracted JKSV backup folder")
        if path:
            self.local_entry.delete(0, tk.END)
            self.local_entry.insert(0, path)

    @staticmethod
    def _looks_like_save_dir(folder):
        try:
            names = os.listdir(folder)
        except OSError:
            return False
        return any(name == "persistence" or re.match(r"^(slot|meta)_\d+MP$", name) for name in names)

    @classmethod
    def _flatten_extracted(cls, folder):
        if cls._looks_like_save_dir(folder):
            return
        found = None
        for root, dirs, files in os.walk(folder):
            if root == folder:
                continue
            if cls._looks_like_save_dir(root):
                found = root
                break
        if not found:
            return
        for name in os.listdir(found):
            src = os.path.join(found, name)
            dst = os.path.join(folder, name)
            if os.path.exists(dst):
                continue
            shutil.move(src, dst)
        for root, dirs, files in os.walk(folder, topdown=False):
            if root != folder and not os.listdir(root):
                os.rmdir(root)

    def prepare_switch_source(self, src, temp_dir):
        if os.path.isdir(src):
            for name in os.listdir(src):
                s = os.path.join(src, name)
                d = os.path.join(temp_dir, name)
                if os.path.isdir(s):
                    shutil.copytree(s, d)
                else:
                    shutil.copy2(s, d)
        elif src.lower().endswith(".zip"):
            with zipfile.ZipFile(src, "r") as zf:
                zf.extractall(temp_dir)
            self._flatten_extracted(temp_dir)
        else:
            name = os.path.basename(src)
            if not (name == "persistence" or re.match(r"^(slot|meta)_\d+MP$", name)):
                raise Exception(
                    "Unsupported file. Select a JKSV .zip, an extracted folder, "
                    "or a raw slot_NMP / meta_NMP / persistence file."
                )
            shutil.copy2(src, os.path.join(temp_dir, name))

        names = os.listdir(temp_dir)
        if not any(re.match(r"^slot_\d+MP$", n) for n in names):
            raise Exception(
                "No slot_NMP files found in the selected save. "
                "Is this really a Cult of the Lamb JKSV backup?"
            )
        if not any(re.match(r"^meta_\d+MP$", n) for n in names):
            self.log("[Warning] No meta_NMP files found; the game may not see this save.")

    @staticmethod
    def _find_node():
        node = shutil.which("node")
        if not node:
            raise Exception(
                "Node.js was not found in PATH. Install it from https://nodejs.org/ "
                "and restart the app."
            )
        return node

    def ensure_node_dependencies(self):
        marker = os.path.join(CULT_SYNC_DIR, "node_modules", "@msgpack", "msgpack")
        if os.path.isdir(marker):
            return
        npm = shutil.which("npm") or shutil.which("npm.cmd")
        if not npm:
            raise Exception(
                "npm was not found in PATH. Install Node.js and run "
                "'npm install' in the app folder."
            )
        self.log("Installing Node.js dependencies (npm install)...")
        result = subprocess.run(
            [npm, "install", "--omit=dev"],
            cwd=CULT_SYNC_DIR,
            env=self.node_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        if result.returncode != 0:
            raise Exception(f"npm install failed:\n{result.stderr.strip()}")
        self.log("Node.js dependencies installed.")

    def node_env(self):
        env = os.environ.copy()
        # PyInstaller --onefile prepends its temporary _MEI folder to LD_LIBRARY_PATH.
        # Do not pass those bundled libraries (e.g. an old libffi) to external Node.js,
        # otherwise node can fail with missing symbol versions like LIBFFI_CALL_PLAN_8.4.
        if getattr(sys, "frozen", False) and platform.system() == "Linux":
            if "LD_LIBRARY_PATH_ORIG" in env:
                orig = env.pop("LD_LIBRARY_PATH_ORIG")
                if orig:
                    env["LD_LIBRARY_PATH"] = orig
                else:
                    env.pop("LD_LIBRARY_PATH", None)
            else:
                mei_dir = os.path.abspath(getattr(sys, "_MEIPASS", "") or "")
                parts = []
                for part in env.get("LD_LIBRARY_PATH", "").split(os.pathsep):
                    if not part:
                        continue
                    part_abs = os.path.abspath(part)
                    if mei_dir and (part_abs == mei_dir or part_abs.startswith(mei_dir + os.sep)):
                        continue
                    parts.append(part)
                if parts:
                    env["LD_LIBRARY_PATH"] = os.pathsep.join(parts)
                else:
                    env.pop("LD_LIBRARY_PATH", None)
        env["CULT_PC_SAVE_DIR"] = PC_SAVE_DIR
        env["CULT_PROFILE_NAME"] = (self.config.get("profile_name") or "sanchos").strip() or "sanchos"
        return env

    @staticmethod
    def _switch_gz_to_json_bytes(raw):
        if raw[:2] == b"ZB":
            raw = raw[2:]
        text = gzip.decompress(raw).decode("utf-8-sig")
        return text.encode("utf-8")

    def _ftp_find_jksv_dir(self, ftp):
        configured = (self.config.get("jksv_folder") or "").strip()
        candidates = []
        if configured:
            candidates.append(configured.rstrip("/") or "/")
            if not configured.startswith("/"):
                candidates.append("/" + configured.rstrip("/"))
        candidates += [
            "/JKSV/Cult of the Lamb",
            "/JKSV/Cult Of The Lamb",
            "/JKSV/Cult of the lamb",
        ]

        tried = set()
        for cand in candidates:
            if cand in tried:
                continue
            tried.add(cand)
            try:
                ftp.cwd(cand)
                return cand
            except Exception:
                pass

        try:
            ftp.cwd("/JKSV")
            entries = []
            for entry in ftp.nlst():
                name = os.path.basename(entry.rstrip("/"))
                if name and name not in (".", ".."):
                    entries.append(name)
            for name in entries:
                if "cult" in name.lower() and "lamb" in name.lower():
                    path = "/JKSV/" + name
                    try:
                        ftp.cwd(path)
                        return path
                    except Exception:
                        pass
            ftp.cwd("/JKSV")
            if any(os.path.basename(e).lower().endswith(".zip") for e in ftp.nlst()):
                return "/JKSV"
        except Exception:
            pass

        raise Exception("Could not find Cult of the Lamb saves under /JKSV/ on SD card.")

    def _ftp_list_zips_with_time(self, ftp):
        names = set()
        try:
            listing = ftp.nlst()
        except Exception:
            listing = []
        for entry in listing:
            name = os.path.basename(entry.rstrip("/"))
            if name and name.lower().endswith(".zip"):
                names.add(name)

        result = []
        for name in names:
            ts = 0.0
            try:
                resp = ftp.sendcmd(f"MDTM {name}")
                digits = resp.split()[-1][:14]
                dt = datetime.strptime(digits, "%Y%m%d%H%M%S")
                if dt.year < 2000:
                    raise ValueError("FTP server did not return a real modification time")
                ts = dt.timestamp()
            except Exception:
                ts = 0.0
                m = re.search(r"(\d{4})-(\d{2})-(\d{2})[ _-](\d{2})[-:_](\d{2})[-:_](\d{2})", name)
                if m:
                    try:
                        ts = datetime(*[int(x) for x in m.groups()]).timestamp()
                    except Exception:
                        ts = 0.0
            result.append((ts, name))
        result.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return result

    def _ftp_download_latest_valid_zip(self, ftp):
        candidates = self._ftp_list_zips_with_time(ftp)
        if not candidates:
            raise Exception(f"No .zip archives found in {ftp.pwd()}")
        last_err = None
        for _, name in candidates:
            self.log(f"Checking backup: {name}")
            try:
                zip_buffer = io.BytesIO()
                ftp.retrbinary(f"RETR {name}", zip_buffer.write)
                data = zip_buffer.getvalue()
                with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
                    if not any(re.search(r"(^|/)slot_\d+MP$", n) for n in zf.namelist()):
                        self.log(f"  Skipping {name}: no slot_NMP files inside.")
                        continue
                return name, data
            except Exception as e:
                last_err = e
                self.log(f"  Skipping {name}: {e}")
        raise Exception(f"No valid JKSV backup (.zip with slot_NMP) found in FTP folder. {last_err or ''}".strip())

    def run_switch_sync(self):
        self.save_config()
        self.sync_btn.config(state=tk.DISABLED, text="Syncing...")
        self.local_btn.config(state=tk.DISABLED)
        self.log("Starting Switch -> PC FTP synchronization...")

        if os.path.exists(CULT_SYNC_DIR):
            for f in os.listdir(CULT_SYNC_DIR):
                if f.endswith("_patched.bin"):
                    try:
                        os.remove(os.path.join(CULT_SYNC_DIR, f))
                    except Exception:
                        pass

        try:
            self.ensure_node_dependencies()

            ip = self.config["switch_ip"]
            port = self.config["ftp_port"]
            self.log(f"Connecting to Switch FTP at {ip}:{port}...")
            ftp = ftplib.FTP()
            ftp.connect(ip, port, timeout=10)
            ftp.login()

            try:
                self.log("Searching JKSV backups folder...")
                jksv_folder = self._ftp_find_jksv_dir(ftp)
                self.log(f"Using JKSV folder: {jksv_folder}")

                latest_zip, zip_data = self._ftp_download_latest_valid_zip(ftp)
                self.log(f"Found latest backup: {latest_zip}")
                self.log("Download completed successfully.")
            finally:
                try:
                    ftp.quit()
                except Exception:
                    try:
                        ftp.close()
                    except Exception:
                        pass

            zip_buffer = io.BytesIO(zip_data)

            os.makedirs(CULT_SYNC_DIR, exist_ok=True)
            local_zip = os.path.join(CULT_SYNC_DIR, os.path.basename(latest_zip))
            with open(local_zip, "wb") as f:
                f.write(zip_data)
            self.log(f"Backup zip saved locally to: {local_zip}")

            self.log("Extracting Switch save files...")
            temp_dir = os.path.join(CULT_SYNC_DIR, "temp_extracted")
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
            os.makedirs(temp_dir, exist_ok=True)

            zip_buffer.seek(0)
            with zipfile.ZipFile(zip_buffer, "r") as zf:
                zf.extractall(temp_dir)
            self._flatten_extracted(temp_dir)
            self.log("Save files extracted to temp directory.")

            self.log("Executing Node.js patcher script (patch_switch_binary.js)...")
            patcher_script = os.path.join(CULT_SYNC_DIR, "patch_switch_binary.js")
            if not os.path.exists(patcher_script):
                raise Exception("patch_switch_binary.js not found in the app folder!")

            result = subprocess.run(
                [self._find_node(), "patch_switch_binary.js", "s2p"],
                cwd=CULT_SYNC_DIR,
                env=self.node_env(),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            if result.returncode != 0:
                raise Exception(f"Node.js patcher failed:\n{result.stderr.strip()}")

            self.log("Save files successfully patched and re-compressed.")
            self.log(result.stdout.strip())

            self.log("Encrypting files and deploying to active PC saves folder...")
            self.encrypt_and_deploy_saves()
            self.log("[Success] Saves synced and deployed natively!")
            messagebox.showinfo(
                "Sync Success",
                "Saves successfully imported from Switch, patched, and deployed natively!\n"
                "Make sure Steam Cloud is off before starting."
            )

            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)

        except Exception as e:
            self.log(f"Error during synchronization: {e}")
            messagebox.showerror("Sync Error", f"Failed to sync saves:\n{e}")
        finally:
            self.sync_btn.config(state=tk.NORMAL, text="📥 Switch ➔ PC (FTP)")
            self.local_btn.config(state=tk.NORMAL)
            self.refresh_backups_list()

    def run_local_sync(self):
        self.save_config()
        src = self.local_entry.get().strip()

        if not src or not os.path.exists(src):
            messagebox.showwarning(
                "No Save Selected",
                "Select a local Switch save first:\n\n"
                "- a JKSV .zip backup,\n"
                "- an extracted JKSV folder, or\n"
                "- a raw slot_NMP / meta_NMP file."
            )
            return

        if os.path.isfile(src) and not src.lower().endswith(".zip"):
            if not messagebox.askyesno(
                "Single save file",
                "You selected a single raw save file.\n\n"
                "Only this file will be deployed and the rest of the current "
                "PC saves will be replaced.\n\nContinue?"
            ):
                return

        self.local_btn.config(state=tk.DISABLED, text="Patching...")
        self.sync_btn.config(state=tk.DISABLED)
        self.log(f"Using local Switch save: {src}")

        if os.path.exists(CULT_SYNC_DIR):
            for f in os.listdir(CULT_SYNC_DIR):
                if f.endswith("_patched.bin"):
                    try:
                        os.remove(os.path.join(CULT_SYNC_DIR, f))
                    except Exception:
                        pass

        temp_dir = os.path.join(CULT_SYNC_DIR, "temp_extracted")
        try:
            self.ensure_node_dependencies()

            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
            os.makedirs(temp_dir, exist_ok=True)
            self.log("Loading local save files...")
            self.prepare_switch_source(src, temp_dir)
            self.log(f"Loaded files: {', '.join(sorted(os.listdir(temp_dir)))}")

            if os.path.isfile(src) and src.lower().endswith(".zip"):
                os.makedirs(CULT_SYNC_DIR, exist_ok=True)
                kept_zip = os.path.join(CULT_SYNC_DIR, os.path.basename(src))
                if os.path.abspath(src) != os.path.abspath(kept_zip):
                    shutil.copy2(src, kept_zip)
                self.log(f"Original Switch backup kept at: {kept_zip}")

            self.log("Executing Node.js patcher (s2p)...")
            patcher_script = os.path.join(CULT_SYNC_DIR, "patch_switch_binary.js")
            if not os.path.exists(patcher_script):
                raise Exception("patch_switch_binary.js not found in the app folder!")

            result = subprocess.run(
                [self._find_node(), "patch_switch_binary.js", "s2p"],
                cwd=CULT_SYNC_DIR,
                env=self.node_env(),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            if result.returncode != 0:
                raise Exception(f"Node.js patcher failed:\n{result.stderr.strip()}")
            self.log(result.stdout.strip())

            self.log("Encrypting and deploying to the PC saves folder...")
            self.encrypt_and_deploy_saves()
            self.log("[Success] Local Switch save patched and deployed to PC.")
            messagebox.showinfo(
                "Patch Success",
                "Local Switch save was patched and deployed to the PC saves folder.\n\n"
                "Close the game and make sure Steam Cloud is OFF before launching."
            )
        except Exception as e:
            self.log(f"Error during patching: {e}")
            messagebox.showerror("Patch Error", f"Failed to patch the local save:\n{e}")
        finally:
            self.local_btn.config(state=tk.NORMAL, text="📥 Patch Local Save ➔ PC")
            self.sync_btn.config(state=tk.NORMAL)
            self.refresh_backups_list()
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)

    def encrypt_file_payload(self, raw_data):
        if raw_data.startswith(b'MP'):
            raw_data = raw_data[2:]
            
        pad_len = 16 - (len(raw_data) % 16)
        padded_data = raw_data + bytes([pad_len] * pad_len)
        
        key = get_random_bytes(16)
        iv = get_random_bytes(16)
        cipher = AES.new(key, AES.MODE_CBC, iv)
        ciphertext = cipher.encrypt(padded_data)
        
        return b'E' + key + iv + ciphertext

    def encrypt_and_deploy_saves(self):
        files_to_process = {}
        if os.path.exists(CULT_SYNC_DIR):
            for file_name in os.listdir(CULT_SYNC_DIR):
                if not file_name.endswith("_patched.bin"):
                    continue
                src_path = os.path.join(CULT_SYNC_DIR, file_name)
                base_name = file_name[:-len("_patched.bin")]
                slot_match = re.match(r"^slot_(\d+)MP$", base_name)
                meta_match = re.match(r"^meta_(\d+)MP$", base_name)
                if slot_match:
                    files_to_process[src_path] = f"slot_{slot_match.group(1)}.mp"
                elif meta_match:
                    files_to_process[src_path] = f"meta_{meta_match.group(1)}.mp"
                elif base_name == "persistence.json":
                    files_to_process[src_path] = "persistence.json"

        has_persistence = any(target == "persistence.json" for target in files_to_process.values())

        self.create_pc_backup(silent=True)
        os.makedirs(PC_SAVE_DIR, exist_ok=True)

        for f in os.listdir(PC_SAVE_DIR):
            fp = os.path.join(PC_SAVE_DIR, f)
            if not os.path.isfile(fp):
                continue
            replaceable = bool(re.match(r"^(slot|meta)_\d+\.mp$", f))
            if f == "persistence.json" and has_persistence:
                replaceable = True
            if f == "persistence" and has_persistence:
                replaceable = True
            if replaceable:
                try:
                    os.remove(fp)
                except Exception:
                    pass

        for src, target in files_to_process.items():
            if not os.path.exists(src):
                self.log(f"  [Warning] Missing {os.path.basename(src)}, skipping.")
                continue
            with open(src, "rb") as f:
                raw_data = f.read()

            enc_data = self.encrypt_file_payload(raw_data)
            dst_path = os.path.join(PC_SAVE_DIR, target)
            with open(dst_path, "wb") as f:
                f.write(enc_data)
            self.log(f"  Deployed encrypted {target} ({len(enc_data)} bytes)")

        settings_path = os.path.join(PC_SAVE_DIR, "settings.json")
        switch_settings = os.path.join(CULT_SYNC_DIR, "temp_extracted", "settings")
        if not os.path.exists(settings_path) and os.path.exists(switch_settings):
            try:
                with open(switch_settings, "rb") as f:
                    raw = f.read()
                json_bytes = self._switch_gz_to_json_bytes(raw)
                with open(settings_path, "wb") as f:
                    f.write(self.encrypt_file_payload(json_bytes))
                self.log("  Converted Switch settings to PC settings.json.")
            except Exception as e:
                self.log(f"  [Warning] Could not convert Switch settings: {e}")

    def create_pc_backup(self, silent=False):
        if not os.path.exists(PC_SAVE_DIR) or len(os.listdir(PC_SAVE_DIR)) == 0:
            if not silent:
                messagebox.showwarning("Backup Cancelled", "PC saves directory is empty! Nothing to backup.")
            return
            
        os.makedirs(BACKUPS_DIR, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        backup_path = os.path.join(BACKUPS_DIR, f"PC_Backup_{timestamp}")
        
        try:
            shutil.copytree(PC_SAVE_DIR, backup_path)
            self.log(f"Created PC saves backup: PC_Backup_{timestamp}")
            if not silent:
                messagebox.showinfo("Backup Created", f"PC saves backed up successfully to:\n{backup_path}")
        except Exception as e:
            self.log(f"Error creating PC saves backup: {e}")
            if not silent:
                messagebox.showerror("Backup Error", f"Failed to backup PC saves:\n{e}")
                
        self.refresh_backups_list()

    def restore_pc_backup(self):
        selection = self.backups_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a backup from the list to restore.")
            return
            
        backup_name = self.backups_listbox.get(selection[0])
        if backup_name == "FINAL_WORKING_BACKUP":
            backup_path = os.path.join(CULT_SYNC_DIR, "FINAL_WORKING_BACKUP")
        else:
            backup_path = os.path.join(BACKUPS_DIR, backup_name)
        
        confirm = messagebox.askyesno("Restore Save", f"Are you sure you want to restore backup:\n{backup_name}?\n\nThis will overwrite your current active saves!")
        if not confirm:
            return
            
        self.log(f"Restoring save backup: {backup_name}...")
        try:
            if os.path.exists(PC_SAVE_DIR):
                for f in os.listdir(PC_SAVE_DIR):
                    fp = os.path.join(PC_SAVE_DIR, f)
                    if os.path.isfile(fp):
                        os.remove(fp)
                    elif os.path.isdir(fp):
                        shutil.rmtree(fp)
            else:
                os.makedirs(PC_SAVE_DIR, exist_ok=True)
                
            for item in os.listdir(backup_path):
                s = os.path.join(backup_path, item)
                d = os.path.join(PC_SAVE_DIR, item)
                if os.path.isdir(s):
                    shutil.copytree(s, d)
                else:
                    shutil.copy2(s, d)
                    
            self.log(f"Backup restored successfully: {backup_name}")
            messagebox.showinfo("Restore Success", f"Save backup restored successfully:\n{backup_name}")
        except Exception as e:
            self.log(f"Failed to restore backup: {e}")
            messagebox.showerror("Restore Error", f"Failed to restore backup:\n{e}")

    def run_pc_to_switch_sync(self):
        self.save_config()
        self.export_btn.config(state=tk.DISABLED, text="Exporting...")
        self.sync_btn.config(state=tk.DISABLED)
        self.local_btn.config(state=tk.DISABLED)
        self.log("Starting PC to Switch Export workflow...")
        
        try:
            self.ensure_node_dependencies()

            self.log("Executing Node.js patcher in PC to Switch mode...")
            patcher_cmd = [self._find_node(), "patch_switch_binary.js", "p2s"]
            base_candidate = self.local_entry.get().strip()
            if base_candidate.lower().endswith(".zip") and os.path.isfile(base_candidate):
                patcher_cmd.append(base_candidate)
                self.log(f"Using selected ZIP as base: {base_candidate}")
            result = subprocess.run(
                patcher_cmd,
                cwd=CULT_SYNC_DIR,
                env=self.node_env(),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            if result.returncode != 0:
                raise Exception(f"Node.js patcher failed: {result.stderr}")
                
            self.log("PC saves patched, LZ4 compressed, and packed.")
            self.log(result.stdout.strip())
            
            zip_path = None
            for line in result.stdout.split('\n'):
                if line.startswith("ZIP_PATH:"):
                    zip_path = line.split("ZIP_PATH:")[1].strip()
                    break
                    
            if not zip_path or not os.path.exists(zip_path):
                raise Exception("Could not find generated Switch backup ZIP path in patcher output.")
                
            try:
                ip = self.config["switch_ip"]
                port = self.config["ftp_port"]
                self.log(f"Connecting to Switch FTP at {ip}:{port}...")
                ftp = ftplib.FTP()
                ftp.connect(ip, port, timeout=10)
                ftp.login()

                try:
                    self.log("Searching JKSV backups folder on SD card...")
                    jksv_folder = self._ftp_find_jksv_dir(ftp)
                    self.log(f"Using JKSV folder: {jksv_folder}")

                    zip_name = os.path.basename(zip_path)
                    self.log(f"Uploading {zip_name} to Switch FTP...")
                    with open(zip_path, "rb") as f:
                        ftp.storbinary(f"STOR {zip_name}", f)
                finally:
                    try:
                        ftp.quit()
                    except Exception:
                        try:
                            ftp.close()
                        except Exception:
                            pass

                self.log(f"[Success] Save backup uploaded to Switch: {zip_name}")
                messagebox.showinfo("Export Success", f"Saves successfully exported and uploaded to Switch!\n\nArchive name: {zip_name}\n\nNow, open JKSV on your Switch and RESTORE this backup to import it into your game.")
            except Exception as ftp_error:
                self.log(f"[Warning] FTP upload failed/skipped: {ftp_error}")
                messagebox.showwarning(
                    "Backup Created (FTP skipped)",
                    "Switch backup ZIP was created successfully, but it could not be uploaded:\n\n"
                    f"{zip_path}\n\n"
                    "Copy this ZIP manually to /JKSV/Cult of the Lamb/ on the SD card, "
                    "then restore it with JKSV on the Switch."
                )
            
        except Exception as e:
            self.log(f"Error during export: {e}")
            messagebox.showerror("Export Error", f"Failed to export saves to Switch:\n{e}")
            
        finally:
            self.export_btn.config(state=tk.NORMAL, text="📤 PC ➔ Switch")
            self.sync_btn.config(state=tk.NORMAL)
            self.local_btn.config(state=tk.NORMAL)

    def refresh_backups_list(self):
        self.backups_listbox.delete(0, tk.END)
        
        safe_dir = os.path.join(CULT_SYNC_DIR, "FINAL_WORKING_BACKUP")
        if os.path.exists(safe_dir):
            self.backups_listbox.insert(tk.END, "FINAL_WORKING_BACKUP")
            
        if os.path.exists(BACKUPS_DIR):
            dirs = [d for d in os.listdir(BACKUPS_DIR) if os.path.isdir(os.path.join(BACKUPS_DIR, d))]
            dirs.sort(reverse=True)
            for d in dirs:
                if d != "FINAL_WORKING_BACKUP": 
                    self.backups_listbox.insert(tk.END, d)

if __name__ == "__main__":
    root = tk.Tk()
    app = SaveSyncApp(root)
    root.mainloop()
