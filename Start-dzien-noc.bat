@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where node >nul 2>nul || goto node
where npm >nul 2>nul || goto node
cd Osiedle || goto blad
call npm install --no-audit --no-fund --no-save || goto blad
cd ..\Gra || goto blad
if not exist "test-doba" mkdir "test-doba"
node pakuj.mjs test-doba\na_sanki.html || goto blad
node pakuj.mjs test-doba\na_sanki2.html --gorka=2 || goto blad
start "" "test-doba\na_sanki.html"
exit /b 0
:node
echo Zainstaluj Node.js LTS z https://nodejs.org/ i uruchom ponownie.
pause
exit /b 1
:blad
echo Nie udalo sie zbudowac gry. Sprawdz komunikaty powyzej.
pause
exit /b 1
