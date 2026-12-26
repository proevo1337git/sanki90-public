@echo off
rem Buduje mezczyzne ze zdjecia w Blenderze (tryb batch): pan.blend, pan_gra.glb i rendery.
rem Bez renderow:  buduj_pana.bat --bez-renderu
setlocal
if not defined BLENDER set "BLENDER=%LOCALAPPDATA%\Programs\Blender5.3\blender.exe"
set "OPCJE=--render"
if /i "%~1"=="--bez-renderu" set "OPCJE="
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_pana.py" -- %OPCJE%
if errorlevel 1 (echo BLAD - szczegoly powyzej & exit /b 1)
if /i "%~1"=="--bez-renderu" goto koniec
rem Kontrola GLB w osobnym uruchomieniu: import, pozy i render planszy
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_pana.py" -- --kontrola "%~dp0pan_gra.glb" "%~dp0rendery\07_kontrola_glb.png"
if errorlevel 1 (echo BLAD kontroli GLB - szczegoly powyzej & exit /b 1)
:koniec
echo Gotowe: "%~dp0pan.blend"
