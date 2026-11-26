# AXON

Ouail's personal AI for Windows: programming, security/cybersecurity, automation and full control of the PC,
with a sarcastic hacker personality, an animated desktop (Lively Wallpaper) and **self-repair**.

## Install (Windows 11, no cmd)
1. Code → Download ZIP. Right-click the ZIP → Properties → tick **Unblock** → OK → Extract all.
2. Double-click **Instalar AXON** → name → Gemini key → (optional) image key. A small window does the rest.

## Updates
AXON updates itself from this repository (a few minutes after starting, then every 6 hours), or say «AXON, actualízate».
Needs the repository to be public (or a read-only token in `config/update.json`).

## Self-repair
When a tool fails or AXON crashes, it finds the bug in its own code, asks Gemini for a minimal fix, backs the file up,
applies it if it compiles and restarts. If it crashes again right after, the repair is undone automatically.
History and backups: `logs/repairs/`. Voice: «AXON, arréglate…», «¿qué te has arreglado?», «deshaz el último arreglo».

Never commit keys: `config/*.json`, `memory/`, `logs/` are ignored.
