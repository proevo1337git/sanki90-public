@echo off
rem Buduje zdartego resoraka (czerwony maluch) w Blenderze (tryb batch): resoraki.blend, resoraki_gra.glb i rendery.
rem Bez renderow:  buduj_resoraki.bat --bez-renderu
setlocal
if not defined BLENDER set "BLENDER=%LOCALAPPDATA%\Programs\Blender5.3\blender.exe"
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_resoraki.py"
if errorlevel 1 (echo BLAD - szczegoly powyzej & exit /b 1)
if /i "%~1"=="--bez-renderu" goto koniec
rem Kontrola GLB w osobnym uruchomieniu: sprawdzenie danych, import i render planszy
"%BLENDER%" -b --factory-startup --python-exit-code 1 --python "%~dp0buduj_resoraki.py" -- --kontrola "%~dp0resoraki_gra.glb" "%~dp0rendery"
if errorlevel 1 (echo BLAD kontroli GLB - szczegoly powyzej & exit /b 1)
:koniec
echo Gotowe: "%~dp0resoraki_gra.glb"
