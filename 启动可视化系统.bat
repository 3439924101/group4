@echo off
chcp 65001 >nul
title 海南民族文旅社交网络分析系统

cd /d "%~dp0visual-system"

if not exist "package.json" (
  echo 未找到 visual-system 项目目录，请确认脚本仍位于 group_4 根目录。
  pause
  exit /b 1
)

powershell -NoProfile -Command "try { $r=Invoke-WebRequest -Uri 'http://localhost:4173/' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch { exit 1 }"
if not errorlevel 1 (
  echo 网站已经在运行，正在打开浏览器……
  start "" "http://localhost:4173/"
  exit /b 0
)

if not exist "node_modules\" (
  echo 首次运行，正在安装依赖，请稍候……
  call npm install
  if errorlevel 1 (
    echo 依赖安装失败，请检查网络或 Node.js 环境。
    pause
    exit /b 1
  )
)

echo.
echo 网站地址：http://localhost:4173/
echo 请保持此窗口打开；关闭窗口后网站将停止运行。
echo.

start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 2; Start-Process 'http://localhost:4173/'"
call npm run dev -- --port 4173

echo.
echo 网站服务已停止。
pause
