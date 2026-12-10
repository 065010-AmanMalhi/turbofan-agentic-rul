@echo off
rem tools\setup_python.cmd
rem Creates the project's private Python environment in .venv\ and installs the pinned packages.
rem Nothing is installed for the whole PC. Run it once, from the project folder.
cd /d %~dp0..
python -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -c "import crewai, numpy, sklearn; print('Python environment ready')"
