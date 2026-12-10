@echo off
rem tools\ollama.cmd  -  runs an ollama command against THIS project's Ollama (port 11435 only).
rem Example:  tools\ollama.cmd pull tev1      tools\ollama.cmd list
set OLLAMA_HOST=127.0.0.1:11435
set USERPROFILE=%~dp0..\.ollama_home
set HOME=%~dp0..\.ollama_home
"%~dp0..\ollama_app\ollama.exe" %*
