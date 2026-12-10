@echo off
rem tools\start_ollama.cmd
rem Starts THIS project's own Ollama (portable copy in ollama_app\) on port 11435.
rem Everything it writes stays inside the project folder:
rem   models -> ollama_models\     its key and logs -> .ollama_home\
rem The PC's other Ollama (port 11434, used by other people) is never touched.
rem Keep this window open while the project runs; close it to stop Ollama.
set OLLAMA_HOST=127.0.0.1:11435
set OLLAMA_MODELS=%~dp0..\ollama_models
set USERPROFILE=%~dp0..\.ollama_home
set HOME=%~dp0..\.ollama_home
set LOCALAPPDATA=%~dp0..\.ollama_home
if not exist "%~dp0..\.ollama_home" mkdir "%~dp0..\.ollama_home"
"%~dp0..\ollama_app\ollama.exe" serve
