@echo off
chcp 65001 >nul
title TIOKhor frontend
cd /d "%~dp0frontend"
where node >nul 2>nul || (echo Node.js is not installed: https://nodejs.org ^(LTS^) & pause & exit /b)
if not exist "node_modules" (
  echo [setup] npm install, the first time takes a few minutes...
  call npm install || (echo npm install FAILED & pause & exit /b)
)
echo Open: http://localhost:4321
call npm run dev
pause
