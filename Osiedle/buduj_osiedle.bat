@echo off
chcp 65001 >nul
rem Pelna przebudowa: Blender (geometria + wypalenie swiatla), potem zlozenie osiedle.html
rem   buduj_osiedle.bat          pelna jakosc
rem   buduj_osiedle.bat szybko   tekstury 2048, mniej probek
rem   buduj_osiedle.bat strona   tylko strona (po zmianach w src)
setlocal
cd /d "%~dp0"
set "BL=%LOCALAPPDATA%\Programs\Blender5.3\blender.exe"
if /i "%~1"=="strona" goto strona
if not exist "%BL%" for /f "delims=" %%B in ('where blender 2^>nul') do set "BL=%%B"
if not exist "%BL%" (echo Nie znaleziono Blendera. Ustaw sciezke w zmiennej BL w tym pliku. & pause & exit /b 1)
"%BL%" -b --factory-startup --python-exit-code 1 --python blender\scena.py -- wypal %*
if errorlevel 1 (echo Blad w Blenderze. & pause & exit /b 1)
:strona
if not exist node_modules call npm install
node pakuj.mjs
if errorlevel 1 (echo Blad pakowania. & pause & exit /b 1)
echo Gotowe: osiedle.html
