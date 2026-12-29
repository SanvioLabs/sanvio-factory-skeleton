@echo off
rem One command for the factory, for PowerShell and Command Prompt: scripts\cli.py does the work.
rem Never start this file with text someone else wrote: Windows reads its arguments again, and can run
rem part of one as a command. Start scripts\cli.py, or the script itself, instead (SPEC-009 SEC-002).
rem Look for programs on PATH only, not in the current folder (scripts\hooks.py).
setlocal
if not defined NoDefaultCurrentDirectoryInExePath set "NoDefaultCurrentDirectoryInExePath=sanvio-factory"
call python3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1 && goto python3
call python -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1 && goto python
call py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1 && goto py
echo factory: needs Python 3.9 or newer, and found none on PATH>&2
exit /b 2
:python3
python3 "%~dp0scripts\cli.py" %*
exit /b %errorlevel%
:python
python "%~dp0scripts\cli.py" %*
exit /b %errorlevel%
:py
py -3 "%~dp0scripts\cli.py" %*
exit /b %errorlevel%
