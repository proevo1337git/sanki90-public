@echo off
cd /d "%~dp0"
"%LOCALAPPDATA%\Programs\Blender5.3\blender.exe" -b --factory-startup --python buduj_nartosanki.py -- %*
