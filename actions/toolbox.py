"""
AXON - toolbox: the free programming, automation, cybersecurity and ethical-hacking tools, installed and used on demand.

«AXON, instala nmap» · «instala el kit de hacking ético» · «instala todo» · «qué herramientas tengo» ·
«escanea mi red con nmap» (AXON then runs the tool with pc_command / toolbox run).

Install methods: winget (Windows' own package manager; if the exact id isn't found it searches by name),
pip (into AXON's Python), npm (needs Node) and go install (needs Go). Long installs run in the background and AXON
says when they finish. Everything is free / open source.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
HOME = Path.home()
GOBIN = HOME / "go" / "bin"
PF = os.environ.get("ProgramFiles", r"C:\Program Files")
PF86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
LAD = os.environ.get("LOCALAPPDATA", "")

# key: (category, name, method, package, command or path to check, what it is)
T = [
    # ── programming ──
    ("git", "prog", "Git", "winget", "Git.Git", "git", "control de versiones"),
    ("vscode", "prog", "Visual Studio Code", "winget", "Microsoft.VisualStudioCode", "code", "editor de código"),
    ("node", "prog", "Node.js LTS", "winget", "OpenJS.NodeJS.LTS", "node", "JavaScript / npm"),
    ("go", "prog", "Go", "winget", "GoLang.Go", "go", "lenguaje Go (y herramientas de seguridad hechas en Go)"),
    ("rust", "prog", "Rust (rustup)", "winget", "Rustlang.Rustup", "rustup", "lenguaje Rust"),
    ("java", "prog", "Java JDK 21 (Temurin)", "winget", "EclipseAdoptium.Temurin.21.JDK", "java", "Java (lo necesitan Ghidra y otras)"),
    ("gh", "prog", "GitHub CLI", "winget", "GitHub.cli", "gh", "GitHub desde la terminal"),
    ("terminal", "prog", "Windows Terminal", "winget", "Microsoft.WindowsTerminal", "wt", "terminal moderna"),
    ("pwsh", "prog", "PowerShell 7", "winget", "Microsoft.PowerShell", "pwsh", "PowerShell moderno"),
    ("postman", "prog", "Postman", "winget", "Postman.Postman", LAD + r"\Postman\Postman.exe", "probar APIs"),
    ("dbeaver", "prog", "DBeaver", "winget", "DBeaver.DBeaver", PF + r"\DBeaver\dbeaver.exe", "bases de datos"),
    ("notepadpp", "prog", "Notepad++", "winget", "Notepad++.Notepad++", PF + r"\Notepad++\notepad++.exe", "editor ligero"),
    ("sqlite", "prog", "SQLite", "winget", "SQLite.SQLite", "sqlite3", "base de datos en un archivo"),
    ("ollama", "prog", "Ollama", "winget", "Ollama.Ollama", "ollama", "modelos de IA en local"),
    ("docker", "prog", "Docker Desktop", "winget", "Docker.DockerDesktop", "docker", "contenedores (pesado, pide reiniciar)"),
    ("pydev", "prog", "Python dev (ruff, black, pytest, ipython, jupyterlab, httpie, poetry)", "pip",
     "ruff black pytest ipython jupyterlab httpie poetry", "ruff", "herramientas de Python"),
    # ── automation ──
    ("autohotkey", "auto", "AutoHotkey", "winget", "AutoHotkey.AutoHotkey", PF + r"\AutoHotkey\v2\AutoHotkey64.exe", "atajos y macros"),
    ("powertoys", "auto", "PowerToys", "winget", "Microsoft.PowerToys", LAD + r"\PowerToys\PowerToys.exe", "utilidades de Windows"),
    ("n8n", "auto", "n8n", "npm", "n8n", "n8n", "flujos de automatización (como Zapier, gratis y local)"),
    ("nodered", "auto", "Node-RED", "npm", "node-red", "node-red", "automatización visual"),
    ("pyauto", "auto", "Python automatización (selenium, schedule, watchdog, apscheduler, pywinauto, typer, rich)", "pip",
     "selenium schedule watchdog apscheduler pywinauto typer rich", "pywinauto", "scripts que manejan programas y webs"),
    # ── cybersecurity (defensive) ──
    ("nmap", "sec", "Nmap", "winget", "Insecure.Nmap", PF86 + r"\Nmap\nmap.exe", "escáner de red y puertos"),
    ("wireshark", "sec", "Wireshark", "winget", "WiresharkFoundation.Wireshark", PF + r"\Wireshark\Wireshark.exe", "analizar tráfico de red"),
    ("sysinternals", "sec", "Sysinternals Suite", "winget", "Microsoft.Sysinternals.Suite", "procexp", "Process Explorer, Autoruns, TCPView…"),
    ("keepassxc", "sec", "KeePassXC", "winget", "KeePassXCTeam.KeePassXC", PF + r"\KeePassXC\KeePassXC.exe", "gestor de contraseñas"),
    ("veracrypt", "sec", "VeraCrypt", "winget", "IDRIX.VeraCrypt", PF + r"\VeraCrypt\VeraCrypt.exe", "cifrar discos y carpetas"),
    ("clamav", "sec", "ClamAV", "winget", "Cisco.ClamAV", PF + r"\ClamAV\clamscan.exe", "antivirus de segunda opinión"),
    ("osquery", "sec", "osquery", "winget", "osquery.osquery", PF + r"\osquery\osqueryi.exe", "consultar el sistema con SQL"),
    ("7zip", "sec", "7-Zip", "winget", "7zip.7zip", PF + r"\7-Zip\7z.exe", "comprimir / abrir muestras"),
    ("pysec", "sec", "Python seguridad (yara, volatility3, pefile, python-nmap, scapy, dnspython, shodan, cryptography)",
     "pip", "yara-python volatility3 pefile python-nmap scapy dnspython shodan cryptography", "vol", "forense y análisis"),
    # ── ethical hacking (own systems / authorised tests only) ──
    ("zap", "hack", "OWASP ZAP", "winget", "ZAP.ZAP", PF + r"\ZAP\Zed Attack Proxy\zap.bat", "auditar webs (proxy y escáner)"),
    ("burp", "hack", "Burp Suite Community", "winget", "PortSwigger.BurpSuite.Community", LAD + r"\Programs\BurpSuiteCommunity\BurpSuiteCommunity.exe", "proxy de pentesting web"),
    ("nuclei", "hack", "Nuclei", "go", "github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest", "nuclei", "escáner de vulnerabilidades por plantillas"),
    ("subfinder", "hack", "Subfinder", "go", "github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest", "subfinder", "subdominios"),
    ("httpx", "hack", "httpx", "go", "github.com/projectdiscovery/httpx/cmd/httpx@latest", "httpx", "sondear webs"),
    ("ffuf", "hack", "ffuf", "go", "github.com/ffuf/ffuf/v2@latest", "ffuf", "fuzzing web"),
    ("gobuster", "hack", "Gobuster", "go", "github.com/OJ/gobuster/v3@latest", "gobuster", "directorios y DNS"),
    ("hashcat", "hack", "Hashcat", "winget", "hashcat.hashcat", "hashcat", "auditar contraseñas (hashes propios)"),
    ("john", "hack", "John the Ripper", "winget", "Openwall.JohnTheRipper", "john", "auditar contraseñas"),
    ("ghidra", "hack", "Ghidra", "winget", "NSA.Ghidra", "ghidraRun", "ingeniería inversa (necesita Java)"),
    ("putty", "hack", "PuTTY", "winget", "PuTTY.PuTTY", "putty", "SSH / Telnet"),
    ("winscp", "hack", "WinSCP", "winget", "WinSCP.WinSCP", PF + r"\WinSCP\WinSCP.exe", "SFTP / SCP"),
    ("pyhack", "hack", "Python pentesting (sqlmap, impacket, dirsearch, arjun, paramiko, pwntools)", "pip",
     "sqlmap impacket dirsearch arjun paramiko pwntools", "sqlmap", "SQLi, protocolos Windows, recon web"),
]
CATS = {"prog": "programación", "auto": "automatización", "sec": "ciberseguridad", "hack": "hacking ético"}
NEEDS = {"npm": "node", "go": "go"}
TOOLS = {t[0]: dict(key=t[0], cat=t[1], name=t[2], how=t[3], pkg=t[4], check=t[5], what=t[6]) for t in T}

_job = {"running": False, "done": [], "failed": [], "current": "", "total": 0}
_speak = None
_log = print


def set_callbacks(speak=None, log=None):
    global _speak, _log
    _speak, _log = speak or _speak, log or _log


def _env() -> dict:
    env = dict(os.environ)
    extra = [str(GOBIN), str(HOME / ".cargo" / "bin"), os.path.join(PF, "nodejs"), os.path.join(os.environ.get("APPDATA", ""), "npm"),
             os.path.join(PF, "Go", "bin"), os.path.join(PF86, "Nmap"), os.path.join(PF, "Wireshark"),
             str(Path(sys.executable).parent / "Scripts")]
    env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "")])
    return env


def installed(key: str) -> bool:
    t = TOOLS[key]
    c = t["check"]
    if os.sep in c or ":" in c:
        return os.path.exists(c)
    if t["how"] == "pip":
        from importlib.util import find_spec
        mod = {"ruff": "ruff", "pywinauto": "pywinauto", "vol": "volatility3", "sqlmap": "sqlmap"}.get(c, c)
        try:
            return find_spec(mod) is not None
        except Exception:
            return False
    return shutil.which(c, path=_env()["PATH"]) is not None


def _run(cmd: list[str], timeout: int = 3600) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           creationflags=FLAGS, env=_env())
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "timeout"
    except Exception as e:
        return -1, str(e)


def _winget(pkg: str, name: str) -> bool:
    base = ["--accept-package-agreements", "--accept-source-agreements", "--silent", "--disable-interactivity"]
    rc, out = _run(["winget", "install", "-e", "--id", pkg] + base)
    if rc == 0 or "already installed" in out.lower() or "ya está instalado" in out.lower():
        return True
    rc, out = _run(["winget", "install", "--name", name] + base)          # id not found: by name
    return rc == 0 or "already installed" in out.lower()


def install_one(key: str) -> tuple[bool, str]:
    t = TOOLS[key]
    if installed(key):
        return True, "ya estaba"
    need = NEEDS.get(t["how"])
    if need and not installed(need):
        ok, _ = install_one(need)
        if not ok:
            return False, f"necesita {TOOLS[need]['name']}"
    if t["how"] == "winget":
        ok = _winget(t["pkg"], t["name"])
    elif t["how"] == "pip":
        rc, out = _run([sys.executable.replace("pythonw.exe", "python.exe"), "-m", "pip", "install", "-q"] + t["pkg"].split())
        ok = rc == 0
    elif t["how"] == "npm":
        npm = shutil.which("npm", path=_env()["PATH"]) or "npm"
        rc, out = _run([npm, "install", "-g", t["pkg"]])
        ok = rc == 0
    elif t["how"] == "go":
        go = shutil.which("go", path=_env()["PATH"]) or "go"
        rc, out = _run([go, "install", "-v", t["pkg"]])
        ok = rc == 0
    else:
        ok = False
    return ok, "instalado" if ok else "falló"


def _resolve(what: str) -> list[str]:
    w = (what or "").lower().strip()
    if w in ("all", "todo", "todas", "kit completo", "completo"):
        return [k for k in TOOLS if k != "docker"]
    for c, label in CATS.items():
        if w in (c, label) or label.startswith(w) or (w and w in label):
            return [k for k, t in TOOLS.items() if t["cat"] == c and k != "docker"]
    keys = []
    for part in w.replace(",", " ").replace(" y ", " ").split():
        for k, t in TOOLS.items():
            if part == k or part in t["name"].lower():
                keys.append(k)
                break
    return list(dict.fromkeys(keys))


def _install_job(keys: list[str]):
    _job.update(running=True, done=[], failed=[], total=len(keys))
    for k in keys:
        _job["current"] = TOOLS[k]["name"]
        _log(f"KIT: instalando {TOOLS[k]['name']}…")
        ok, info = install_one(k)
        (_job["done"] if ok else _job["failed"]).append(TOOLS[k]["name"])
        _log(f"KIT: {TOOLS[k]['name']} — {info}")
    _job.update(running=False, current="")
    msg = f"Instaladas {len(_job['done'])} de {len(keys)} herramientas."
    if _job["failed"]:
        msg += " Fallaron: " + ", ".join(_job["failed"][:8]) + "."
    if _speak:
        try:
            _speak("[SISTEMA — no leas esto literal] Ha terminado la instalación de herramientas. " + msg +
                   " Díselo en una o dos frases con tu estilo.")
        except Exception:
            pass


def toolbox_tool(parameters: dict | None = None) -> str:
    p = parameters or {}
    act = (p.get("action") or "list").lower()
    what = p.get("tools") or p.get("tool") or p.get("category") or ""
    if act in ("list", "status"):
        keys = _resolve(what) if what else list(TOOLS)
        lines = []
        for c, label in CATS.items():
            ks = [k for k in keys if TOOLS[k]["cat"] == c]
            if ks:
                lines.append(f"{label}: " + ", ".join(f"{TOOLS[k]['name']}{' ✓' if installed(k) else ''}" for k in ks))
        extra = ""
        if _job["running"]:
            extra = f" Instalando ahora: {_job['current']} ({len(_job['done']) + len(_job['failed'])}/{_job['total']})."
        return "Herramientas (✓ = instalada). " + " | ".join(lines) + extra
    if act == "install":
        if _job["running"]:
            return f"Ya estoy instalando ({_job['current']}). Te aviso al terminar."
        keys = _resolve(what)
        if not keys:
            return f"No conozco «{what}». Usa action=list para ver el catálogo, o instálalo con pc_command (winget/pip)."
        todo = [k for k in keys if not installed(k)]
        if not todo:
            return "Ya está todo instalado."
        threading.Thread(target=_install_job, args=(todo,), daemon=True, name="axon-toolbox").start()
        return (f"Instalando {len(todo)} herramienta(s) en segundo plano: " + ", ".join(TOOLS[k]["name"] for k in todo[:12]) +
                ("…" if len(todo) > 12 else "") + ". Te aviso al acabar (Windows puede pedir permiso de administrador).")
    if act == "run":
        cmd = (p.get("command") or "").strip()
        if not cmd:
            return "Falta el comando."
        rc, out = _run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd], timeout=int(p.get("timeout") or 600))
        out = out.strip() or f"(sin salida, código {rc})"
        return out[:5000] + ("\n…(cortado)" if len(out) > 5000 else "")
    return "Acción desconocida: list | status | install | run."


TOOL_DECLARATION = {
    "name": "toolbox",
    "description": (
        "AXON's free toolkit for programming, automation, cybersecurity and ethical hacking: Git, VS Code, Node, Go, Rust, "
        "Java, GitHub CLI, Docker, Postman, DBeaver, Ollama, Python dev tools; AutoHotkey, PowerToys, n8n, Node-RED, "
        "Selenium/pywinauto; Nmap, Wireshark, Sysinternals, KeePassXC, VeraCrypt, ClamAV, osquery, YARA, Volatility; "
        "OWASP ZAP, Burp Community, Nuclei, Subfinder, httpx, ffuf, Gobuster, Hashcat, John, Ghidra, sqlmap, impacket. "
        "action=list|status (what is installed), install (tools = names, a category: programación / automatización / "
        "ciberseguridad / hacking ético, or 'todo'), run (command = the command line to run with these tools on PATH, "
        "e.g. 'nmap -sV 192.168.1.0/24'). Scanning/attacking only the owner's own systems or explicitly authorised targets."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action":  {"type": "STRING", "description": "list | status | install | run"},
        "tools":   {"type": "STRING", "description": "Tool names, a category or 'todo'"},
        "command": {"type": "STRING", "description": "For run: full command line"},
        "timeout": {"type": "INTEGER", "description": "For run: seconds (default 600)"}},
        "required": ["action"]},
}
