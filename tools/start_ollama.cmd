@echo off
rem tools\start_ollama.cmd
rem Starts THIS project's own Ollama (portable copy in ollama_app\) on port 11435.
rem It is gentle on a shared PC:
rem   - runs at BELOW-NORMAL priority, so everyone else's programs come first;
rem   - keeps at most one model in memory and answers one request at a time;
rem   - unloads the model after 1 minute of no use, so it uses almost no RAM when idle.
rem Everything it writes stays inside the project folder:
rem   models -> ollama_models\     its key and logs -> .ollama_home\
rem The PC's other Ollama (port 11434, used by other people) is never touched.
rem It opens in its own window titled "turbofan-ollama". To stop Ollama, close that window.
set OLLAMA_HOST=127.0.0.1:11435
set OLLAMA_MODELS=%~dp0..\ollama_models
set OLLAMA_MAX_LOADED_MODELS=1
set OLLAMA_NUM_PARALLEL=1
set OLLAMA_KEEP_ALIVE=1m
set USERPROFILE=%~dp0..\.ollama_home
set HOME=%~dp0..\.ollama_home
set LOCALAPPDATA=%~dp0..\.ollama_home
if not exist "%~dp0..\.ollama_home" mkdir "%~dp0..\.ollama_home"
start "turbofan-ollama" /BELOWNORMAL "%~dp0..\ollama_app\ollama.exe" serve
