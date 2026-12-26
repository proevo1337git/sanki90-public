@echo off
rem Buduje jabluszko.blend, tekstury i rendery. Szybki podglad: buduj_jabluszko.bat podglad
cd /d "%~dp0"
"%LOCALAPPDATA%\Programs\Blender5.3\blender.exe" -b --factory-startup --python buduj_jabluszko.py -- %*
