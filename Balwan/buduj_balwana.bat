@echo off
rem Buduje balwana w Blenderze (tryb batch): balwan.blend, balwan_gra.glb i rendery kontrolne z GLB.
rem Bez renderow:  buduj_balwana.bat --bez-renderu
setlocal
if not defined BLENDER set "BLENDER=%LOCALAPPDATA%\Programs\Blender5.3\blender.exe"
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_balwana.py"
if errorlevel 1 (echo BLAD - szczegoly powyzej & exit /b 1)
if /i "%~1"=="--bez-renderu" goto koniec
rem Kontrola GLB w osobnym uruchomieniu: import, sprawdzenie siatek i trzy rendery
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_balwana.py" -- --kontrola "%~dp0balwan_gra.glb" "%~dp0rendery"
if errorlevel 1 (echo BLAD kontroli GLB - szczegoly powyzej & exit /b 1)
:koniec
echo Gotowe: "%~dp0balwan_gra.glb"
