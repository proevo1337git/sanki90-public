@echo off
rem Buduje 8 kapsli w Blenderze (tryb batch): kapsle.blend, kapsle_gra.glb i rendery.
rem Bez renderow:  buduj_kapsle.bat --bez-renderu
setlocal
if not defined BLENDER set "BLENDER=%LOCALAPPDATA%\Programs\Blender5.3\blender.exe"
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_kapsle.py"
if errorlevel 1 (echo BLAD - szczegoly powyzej & exit /b 1)
if /i "%~1"=="--bez-renderu" goto koniec
rem Kontrola GLB w osobnym uruchomieniu: import, sprawdzenie siatek i rendery
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_kapsle.py" -- --kontrola "%~dp0kapsle_gra.glb" "%~dp0rendery"
if errorlevel 1 (echo BLAD kontroli GLB - szczegoly powyzej & exit /b 1)
:koniec
echo Gotowe: "%~dp0kapsle.blend"
