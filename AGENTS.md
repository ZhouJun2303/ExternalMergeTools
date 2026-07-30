# Repository Guidelines

## Project Structure
This is a Windows-focused Python/Tkinter configuration tool for UnityYAMLMerge, Git, Fork, and GitHub Desktop. Runtime code lives in `Scripts/`, the root `ExternalMergeTools.py` is a thin launcher, and the lightweight Go launcher lives in `Tools/lite_launcher/`. Tests live in `Tests/`; generated output belongs in `build/` and `dist/`.

## Development
- `python ExternalMergeTools.py` opens the settings center.
- `python -m unittest discover -s Tests -v` runs the isolated test suite.
- `package.bat --test --no-pause` builds the full and lite executables and runs tests.

Keep Python code compatible with Python 3.7+, preserve unrelated Git/Fork settings, and never run integration tests against the user's real global Git configuration.
