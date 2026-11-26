"""
AXON - self-repair.

When one of AXON's tools raises an error, or AXON crashed and the guardian restarted it, this module:
  1. takes the traceback and finds AXON's own file where it failed,
  2. asks Gemini for a minimal fix (exact "replace this with that" edits, never a full rewrite),
  3. backs the file up, applies the edits and checks the code still compiles (otherwise it puts it back),
  4. restarts AXON with the fixed code and tells the owner what it fixed.
If AXON crashes again right after a repair, the next start undoes that repair automatically.

Not code bugs (no internet, API quota, a missing file the user named...) are ignored.
Everything is logged in logs/repairs/ (backups + repairs.json). Voice tool «self_repair»: fix | status | undo.
"""
from __future__ import annotations

import json
import os
import py_compile
import re
import shutil
import threading
import time
import traceback
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
LOGS = BASE_DIR / "logs"
REPAIR_DIR = LOGS / "repairs"
HISTORY = REPAIR_DIR / "repairs.json"
PENDING = REPAIR_DIR / "pending.json"         # last repair, until AXON has run fine for a while
MODELS = ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-flash-latest"]
MAX_PER_HOUR = 5
STABLE_AFTER_S = 300                           # a repair is "good" after 5 minutes without crashing
MAX_FILE_CHARS = 180_000

# errors that are not bugs in AXON's code
NOT_CODE = re.compile(r"api[_ ]?key|quota|rate.?limit|429|503|timed? ?out|timeout|connection|network|getaddrinfo|"
                      r"ssl|certificate|proxy|unreachable|no such file|cannot find the file|not found|permission denied|"
                      r"access is denied|winerror 5\b|resource_exhausted|unavailable|keyboardinterrupt", re.I)

_q: list[dict] = []
_cv = threading.Condition()
_recent: dict[str, float] = {}
_done_times: list[float] = []
_log = print
_speak = None
_restart = None
_started = False


# ───────────────────────── helpers ─────────────────────────
def _hist() -> list[dict]:
    try:
        return json.loads(HISTORY.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_hist(items: list[dict]):
    REPAIR_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY.write_text(json.dumps(items[-100:], indent=1, ensure_ascii=False), encoding="utf-8")


def _own_frames(tb_text: str) -> list[tuple[Path, int]]:
    """AXON's own files in a traceback (deepest last)."""
    out = []
    for m in re.finditer(r'File "([^"]+)", line (\d+)', tb_text):
        p = Path(m.group(1))
        try:
            rel = p.resolve().relative_to(BASE_DIR)
        except Exception:
            continue
        if rel.parts and rel.parts[0] in ("python", "venv", "Lib", "site-packages", "logs"):
            continue
        if p.suffix in (".py", ".pyw") and p.exists():
            out.append((p.resolve(), int(m.group(2))))
    return out


def _signature(tb_text: str) -> str:
    frames = _own_frames(tb_text)
    last = tb_text.strip().splitlines()[-1] if tb_text.strip() else ""
    where = f"{frames[-1][0].name}:{frames[-1][1]}" if frames else "?"
    return where + "|" + re.sub(r"\d+", "#", last)[:160]


def _gemini_json(prompt: str) -> dict:
    from actions import documents
    from google.genai import types
    client = documents._gemini()
    last = None
    for model in MODELS:
        try:
            r = client.models.generate_content(model=model, contents=prompt,
                                               config=types.GenerateContentConfig(response_mime_type="application/json",
                                                                                  temperature=0.1))
            return documents._parse_json(r.text or "{}")
        except Exception as e:
            last = e
    raise RuntimeError(f"Gemini no respondió: {last}")


FIX_PROMPT = """You are fixing a bug in AXON, a Python voice assistant for Windows (Gemini Live, PyQt6).
Make the SMALLEST safe change that fixes the error. Do not refactor, do not change behaviour that is unrelated,
do not remove features, do not add new dependencies. Keep the same indentation style.

ERROR / PROBLEM:
{problem}

FILE: {rel}
```python
{code}
```

Answer ONLY with JSON:
{{"fixable": true|false,
  "why": "one short sentence in Spanish: what was wrong and what you changed",
  "edits": [{{"old": "exact text copied from the file (several full lines, unique in the file)",
             "new": "replacement text"}}]}}
If the problem is not in this file's code (network, missing key, user input, external program), answer fixable=false."""


def _apply(path: Path, edits: list[dict]) -> tuple[bool, str]:
    src = path.read_text(encoding="utf-8")
    new = src
    for e in edits:
        old, rep = e.get("old", ""), e.get("new", "")
        if not old or new.count(old) != 1:
            return False, "una edición no encaja con el archivo"
        new = new.replace(old, rep, 1)
    if new == src:
        return False, "no cambia nada"
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bdir = REPAIR_DIR / stamp
    bdir.mkdir(parents=True, exist_ok=True)
    rel = path.relative_to(BASE_DIR)
    backup = bdir / str(rel).replace(os.sep, "__")
    shutil.copy2(path, backup)
    tmp = path.with_suffix(path.suffix + ".axonfix")
    tmp.write_text(new, encoding="utf-8")
    try:
        py_compile.compile(str(tmp), doraise=True)
    except py_compile.PyCompileError as e:
        tmp.unlink(missing_ok=True)
        return False, f"el arreglo no compila ({str(e).splitlines()[0][:120]})"
    os.replace(tmp, path)
    return True, str(backup)


def _repair(job: dict) -> dict | None:
    tb_text = job.get("traceback", "")
    problem = job.get("problem") or tb_text
    frames = _own_frames(tb_text)
    targets = [frames[-1][0]] if frames else []
    if job.get("file"):
        targets = [Path(job["file"]).resolve()]
    if not targets:
        return {"ok": False, "why": "no encuentro en qué archivo mío está el fallo"}
    path = targets[0]
    code = path.read_text(encoding="utf-8")
    if len(code) > MAX_FILE_CHARS:            # huge file (main.py): send the part around the failing line
        line = frames[-1][1] if frames else 1
        lines = code.splitlines(keepends=True)
        a, b = max(0, line - 400), min(len(lines), line + 400)
        code = "".join(lines[a:b])
    rel = str(path.relative_to(BASE_DIR))
    ans = _gemini_json(FIX_PROMPT.format(problem=problem[-6000:], rel=rel, code=code))
    if not ans.get("fixable") or not ans.get("edits"):
        return {"ok": False, "why": ans.get("why") or "no es un fallo de mi código", "file": rel}
    ok, info = _apply(path, ans["edits"])
    rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "file": rel, "why": ans.get("why", ""), "ok": ok,
           "backup": info if ok else "", "error": "" if ok else info, "signature": job.get("sig", "")}
    h = _hist()
    h.append(rec)
    _save_hist(h)
    if ok:
        PENDING.write_text(json.dumps({"ts": time.time(), "file": rel, "backup": info, "why": rec["why"]}), encoding="utf-8")
    return rec


# ───────────────────────── worker ─────────────────────────
def _worker():
    while True:
        with _cv:
            while not _q:
                _cv.wait()
            job = _q.pop(0)
        now = time.time()
        _done_times[:] = [t for t in _done_times if now - t < 3600]
        if len(_done_times) >= MAX_PER_HOUR and not job.get("manual"):
            continue
        try:
            _log("AUTO-REPARACIÓN: analizando un fallo…")
            rec = _repair(job)
        except Exception as e:
            rec = {"ok": False, "why": f"no pude repararme: {e}"}
            traceback.print_exc()
        _done_times.append(time.time())
        if job.get("reply") is not None:
            job["reply"].append(rec)
        if rec and rec.get("ok"):
            _log(f"AUTO-REPARACIÓN: {rec['file']} arreglado — {rec['why']}")
            if _speak:
                try:
                    _speak("[SISTEMA — no leas esto literal] Te acabas de auto-reparar: " + rec["why"] +
                           " Dilo en UNA frase corta con tu estilo y avisa de que te reinicias un momento.")
                except Exception:
                    pass
            if _restart:
                threading.Thread(target=_restart, args=("reparada",), daemon=True).start()
        elif rec:
            _log(f"AUTO-REPARACIÓN: sin cambios ({rec.get('why', '')})")


def report(tool: str, args: dict | None, exc: BaseException | None = None, tb_text: str = ""):
    """Called by main.py when a tool raises: queue a repair (once per distinct error and hour)."""
    tb_text = tb_text or "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)) if exc else tb_text
    if not tb_text or NOT_CODE.search(tb_text.strip().splitlines()[-1] if tb_text.strip() else ""):
        return
    if not _own_frames(tb_text):
        return
    sig = _signature(tb_text)
    if time.time() - _recent.get(sig, 0) < 3600:
        return
    _recent[sig] = time.time()
    problem = f"The tool «{tool}» failed with arguments {json.dumps(args or {}, ensure_ascii=False)[:800]}.\n\n{tb_text}"
    with _cv:
        _q.append({"traceback": tb_text, "problem": problem, "sig": sig})
        _cv.notify()


def _last_crash_traceback() -> str:
    """Last Python traceback written to logs/alberto.log (after a crash)."""
    p = LOGS / "alberto.log"
    try:
        with open(p, "rb") as f:
            f.seek(max(0, p.stat().st_size - 200_000))
            text = f.read().decode("utf-8", "replace")
    except Exception:
        return ""
    i = text.rfind("Traceback (most recent call last)")
    return text[i:i + 8000] if i >= 0 else ""


def _startup_checks():
    """After a crash: undo a repair that made things worse, or try to fix the crash itself."""
    crashed = bool(os.environ.get("ALBERTO_RESTART_REASON"))
    if PENDING.exists():
        try:
            pend = json.loads(PENDING.read_text(encoding="utf-8"))
        except Exception:
            pend = {}
        if crashed and time.time() - pend.get("ts", 0) < STABLE_AFTER_S + 120 and pend.get("backup"):
            try:
                shutil.copy2(pend["backup"], BASE_DIR / pend["file"])
                _log(f"AUTO-REPARACIÓN: el último arreglo de {pend['file']} falló; lo he deshecho.")
                h = _hist()
                h.append({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "file": pend["file"], "ok": False,
                          "why": "arreglo deshecho: después hubo un fallo"})
                _save_hist(h)
            except Exception as e:
                _log(f"AUTO-REPARACIÓN: no pude deshacer el arreglo: {e}")
            PENDING.unlink(missing_ok=True)
            return
    if crashed:
        tb_text = _last_crash_traceback()
        if tb_text and _own_frames(tb_text) and not NOT_CODE.search(tb_text.strip().splitlines()[-1]):
            sig = _signature(tb_text)
            if time.time() - _recent.get(sig, 0) > 3600:
                _recent[sig] = time.time()
                with _cv:
                    _q.append({"traceback": tb_text, "problem": "AXON crashed with:\n" + tb_text, "sig": sig})
                    _cv.notify()


def _stable_watch():
    time.sleep(STABLE_AFTER_S)
    PENDING.unlink(missing_ok=True)


def start(log=print, speak=None, restart=None):
    global _log, _speak, _restart, _started
    _log, _speak, _restart = log, speak, restart
    if _started:
        return
    _started = True
    REPAIR_DIR.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=_worker, daemon=True, name="axon-repair").start()
    _startup_checks()
    threading.Thread(target=_stable_watch, daemon=True, name="axon-repair-stable").start()


# ───────────────────────── voice tool ─────────────────────────
def _guess_file(problem: str) -> Path | None:
    """For «X is broken»: the module whose name appears in the problem, if any."""
    words = re.findall(r"[a-z_]{4,}", problem.lower())
    for f in (BASE_DIR / "actions").glob("*.py"):
        if any(w in f.stem for w in words):
            return f
    return None


def repair_tool(parameters: dict | None = None) -> str:
    p = parameters or {}
    act = (p.get("action") or "status").lower()
    if act == "status":
        h = _hist()[-5:]
        if not h:
            return "No me he tenido que reparar todavía."
        return "Últimas auto-reparaciones: " + "; ".join(
            f"{x['ts'][5:16]} {x.get('file', '')}: {'OK' if x.get('ok') else 'sin cambios'} ({x.get('why', '')})" for x in h)
    if act == "undo":
        for x in reversed(_hist()):
            if x.get("ok") and x.get("backup") and Path(x["backup"]).exists():
                shutil.copy2(x["backup"], BASE_DIR / x["file"])
                PENDING.unlink(missing_ok=True)
                if _restart:
                    threading.Thread(target=_restart, args=("deshecha",), daemon=True).start()
                return f"Deshecho el arreglo de {x['file']} ({x.get('why', '')}). Me reinicio."
        return "No hay ningún arreglo que deshacer."
    # fix: a problem the owner describes, or the last crash
    problem = (p.get("problem") or "").strip()
    tb_text = _last_crash_traceback()
    target = _guess_file(problem) if problem else None
    if not problem and not tb_text:
        return "No veo ningún fallo reciente. Dime qué es lo que no funciona."
    reply: list = []
    job = {"traceback": tb_text if not target else "", "problem": (problem + "\n\n" + tb_text).strip(),
           "manual": True, "reply": reply, "sig": "manual"}
    if target:
        job["file"] = str(target)
    with _cv:
        _q.insert(0, job)
        _cv.notify()
    for _ in range(180):
        if reply:
            break
        time.sleep(1)
    if not reply:
        return "Sigo analizándolo; te aviso cuando acabe."
    r = reply[0] or {}
    if r.get("ok"):
        return f"Arreglado {r['file']}: {r['why']}. Me reinicio para aplicarlo."
    return f"No he cambiado nada: {r.get('why', 'no encontré el fallo')}."
