@echo off
rem Buduje model dloni (rekawiczki + rekawy) w Blenderze (tryb batch) i renderuje wszystkie ujecia.
rem Sam model, bez renderow:  buduj_dlonie.bat --bez-renderu
setlocal
if not defined BLENDER set "BLENDER=%LOCALAPPDATA%\Programs\Blender5.3\blender.exe"
set "OPCJE=--render"
if /i "%~1"=="--bez-renderu" set "OPCJE="
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_dlonie.py" -- %OPCJE%
if errorlevel 1 (echo BLAD - szczegoly powyzej & exit /b 1)
echo Gotowe: "%~dp0dlonie.blend"
