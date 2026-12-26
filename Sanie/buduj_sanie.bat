@echo off
rem Buduje model san w Blenderze (tryb batch) i renderuje wszystkie ujecia.
rem Sam model, bez renderow:  buduj_sanie.bat --bez-renderu
setlocal
if not defined BLENDER set "BLENDER=%LOCALAPPDATA%\Programs\Blender5.3\blender.exe"
set "OPCJE=--render"
if /i "%~1"=="--bez-renderu" set "OPCJE="
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_sanie.py" -- %OPCJE%
if errorlevel 1 (echo BLAD - szczegoly powyzej & exit /b 1)
echo Gotowe: "%~dp0sanie.blend"
