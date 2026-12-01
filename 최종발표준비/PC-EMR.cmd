@echo off
setlocal
set "chrome=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not exist "%chrome%" set "chrome=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not exist "%chrome%" set "chrome=%LocalAppData%\Google\Chrome\Application\chrome.exe"
if not exist "%chrome%" (
  echo Google Chrome was not found.
  pause
  exit /b 1
)
set "base=http://127.0.0.1:18035"
set "emr=%base%/hospital/emr-demo.html?hid="
start "" "%chrome%" --user-data-dir="%TEMP%\Quick119-PC-crew" --no-first-run --no-default-browser-check --window-position=0,0 --window-size=560,1000 --app="%base%/"
start "" "%chrome%" --user-data-dir="%TEMP%\Quick119-PC-hospitals" --no-first-run --no-default-browser-check --window-position=560,0 --window-size=1360,1000 --new-window "%emr%H01" "%emr%H03" "%emr%H06" "%emr%H02"
