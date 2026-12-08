# Y-mt DNA Analyzer - rules for every work session

Status, decisions and open items: `docs/STATUS.md` (read it first). Changes: `CHANGELOG.md`.

## The computer program and the Android app stay the same
- Any change the user sees in the computer program (`y-mt-dna-analyzer.py`, `tab_*.py`) is made in the Android app
  (`android/app/src/main/java/com/sgbmzm/ymtdna/MainActivity.kt` + `android/app/src/main/python/*_android.py`)
  in the same change. If that is not possible now, add it to `docs/STATUS.md` as an open item.
- A new or renamed menu item or button: update `docs/PARITY.md`, and run `python3 tests/parity_check.py` before pushing
  (it also runs on GitHub with every push).
- Logic and wording go in the shared code (`yda_core.py`, `mtda_core.py`, `help_content.py`, `app_version.py`),
  and both programs call it; not written twice.
- Android Kotlin cannot be built in the cloud container (no Android SDK); the build and the emulator check run on
  GitHub (`build_android.yml`, `test_android.yml`).

## Branches
- Only `main` (the user does not want extra branches): work and push on `main`; do not create branches.
- Test results (screenshots, logs) are Actions artifacts of the run, not branches.

## Checks
- `python3 tests/results_check.py` - the branches of the sample files must not change.
- `python3 tests/parity_check.py` - the computer and Android match.
