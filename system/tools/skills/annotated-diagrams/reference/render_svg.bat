@echo off
cd /d C:\cc\shots
"C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new --disable-gpu --no-sandbox --hide-scrollbars --user-data-dir=C:\cc\shots\prof --window-size=1600,900 --screenshot=C:\cc\shots\render.png file:///C:/cc/bridge-panel-annotated.svg
