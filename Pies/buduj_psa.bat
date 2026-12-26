@echo off
rem Buduje psa ze zdjecia w Blenderze (tryb batch): pies.blend, rendery i lekka wersja do gry.
rem Bez renderow:  buduj_psa.bat --bez-renderu
rem Gotowego pies_gra.glb skrypt nie nadpisuje. Zeby zbudowac go od nowa:  buduj_psa.bat --gra
setlocal
if not defined BLENDER set "BLENDER=%LOCALAPPDATA%\Programs\Blender5.3\blender.exe"
set "OPCJE=--render"
if /i "%~1"=="--bez-renderu" set "OPCJE="
if /i "%~1"=="--gra" set "OPCJE=--tylko-gra"
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_psa.py" -- %OPCJE%
if errorlevel 1 (echo BLAD - szczegoly powyzej & exit /b 1)
if /i "%~1"=="--bez-renderu" goto koniec
rem Kontrola GLB w osobnym uruchomieniu: import i render planszy
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_psa.py" -- --kontrola "%~dp0pies_gra.glb" "%~dp0rendery\07_kontrola_glb.png"
if errorlevel 1 (echo BLAD kontroli GLB - szczegoly powyzej & exit /b 1)
:koniec
echo Gotowe: "%~dp0pies.blend"
