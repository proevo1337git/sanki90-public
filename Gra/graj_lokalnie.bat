@echo off
rem Gra razem z lokalnym serwerem rekordow i duchow: http://127.0.0.1:8790
rem Wyniki sa tylko na tym komputerze, w %LOCALAPPDATA%\sanki90-rekordy
rem Serwer dziala w zminimalizowanym oknie; zeby go wylaczyc, zamknij to okno.
setlocal
cd /d "%~dp0"
set "REKORDY_DANE=%LOCALAPPDATA%\sanki90-rekordy"
if not exist "%REKORDY_DANE%" mkdir "%REKORDY_DANE%"
netstat -ano | findstr "LISTENING" | findstr "127.0.0.1:8790 " >nul || start "Sanki 90: rekordy i duchy" /min python ..\Serwer\rekordy.py serwer --gra na_sanki.html
timeout /t 2 /nobreak >nul
start "" http://127.0.0.1:8790/
