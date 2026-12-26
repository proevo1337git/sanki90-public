@echo off
rem Sklada gre do jednego pliku na_sanki.html
rem   buduj_gre.bat                      samo pakowanie (kod, modele, dzwieki -> na_sanki.html)
rem   buduj_gre.bat dzwieki [plik]       dogenerowuje brakujace dzwieki w ElevenLabs i pakuje
rem                                      klucz: z podanego pliku albo ze zmiennej ELEVENLABS_API_KEY
rem   buduj_gre.bat modele               eksport dloni, sanek i nog z Blendera i pakowanie
setlocal
cd /d "%~dp0"
set "BL=%BLENDER%"
if not defined BL set "BL=%LOCALAPPDATA%\Programs\Blender5.3\blender.exe"
if not exist "..\Osiedle\node_modules\three" (pushd ..\Osiedle & call npm install & popd)
if /i "%~1"=="dzwieki" (
  if "%~2"=="" (node narzedzia\dzwieki.mjs env) else (node narzedzia\dzwieki.mjs "%~2")
)
if /i "%~1"=="modele" (
  "%BL%" -b --factory-startup --python-exit-code 1 --python blender\eksport.py || exit /b 1
  if not exist build\nawierzchnia.npy "%BL%" -b --factory-startup --python-exit-code 1 --python blender\nawierzchnia.py -- 4080 || exit /b 1
  "%BL%" -b --factory-startup --python-exit-code 1 --python blender\zloz_dane.py || exit /b 1
)
node pakuj.mjs || exit /b 1
