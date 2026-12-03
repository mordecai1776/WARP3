# WARP2 Closeout & Handoff to WARP3 (2026-11-20)

WARP2 has been gracefully closed out and archived in **read-only** state while **WARP3** (`c:\Users\morde\OneDrive\Desktop\APEX\WARP3`) takes over as the active system.

## Closeout Actions Completed
1. Raised WARP2's unconditional `ALL_STOP` (`ALL_STOP.bat`), stopping `warp2.house.server`, `warp2.run web`, and `warp2.control.preflight` gracefully.
2. Disabled the Windows Scheduled Task `WARP2 Restart Watcher` so WARP2 will not auto-relaunch.
3. Stopped the remaining live WARP2 processes (`watcher_service`, `watcher --managed`, `warp2.app`, and `na_1950_1120.py`).
4. Left `WARP2/state/` and `WARP2/projects/` **100% intact as a read-only archive** so WARP3 can continue porting TensorBooks (`models_small`, `media_small`, `eye/pairs_small`) incrementally on demand.

## WARP3 Handoff Status (Build 0032)
- **Live State (outside OneDrive):** `C:\Users\morde\AppData\Local\WARP3\state`
- **Verification:** `62/62` pytest passed, `WARP3 Gate: ACCEPTED (97 files, 0 contract failures)`
- **Coverage:** `19/19` pillars ported, `19/19` live-researched, `0` unwired modules, `43/43` WARP2 subsystems mapped (`0` unported), `67/67` WARP2 projects registered, `6/6` operational parity.
- **Launchers in `WARP3/`:**
  - `WARP3.bat` — preflight + continuous `BoundedLoop` daemon
  - `OPEN_WINDOW.bat` — non-blocking PySide6 desktop cockpit
  - `ALL_STOP.bat` — unconditional emergency stop
  - `python -m warp3 web` — dark-mode browser Web Cockpit (`http://127.0.0.1:8751`)
  - `python -m warp3 house` — local Model House HTTP server (`http://127.0.0.1:8741`)
