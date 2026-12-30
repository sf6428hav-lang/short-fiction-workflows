@echo off
setlocal
cd /d "%~dp0"
where node >nul 2>&1
if errorlevel 1 (
  echo Node.js 24 is required.
  pause
  exit /b 1
)
node --env-file-if-exists=.env server.mjs
if errorlevel 1 pause
