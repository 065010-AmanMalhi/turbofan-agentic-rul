@echo off
rem tools\start_ollama.cmd
rem Starts THIS project's own Ollama (the portable copy unpacked into ollama_app\) on port 11435.
rem The models are stored in the project's ollama_models\ folder, so nothing is written outside
rem the project, and the PC's other Ollama (port 11434) is never touched.
rem Keep this window open while the project runs. Close it (or press Ctrl+C) to stop Ollama.
set OLLAMA_HOST=127.0.0.1:11435
set OLLAMA_MODELS=%~dp0..\ollama_models
"%~dp0..\ollama_app\ollama.exe" serve
