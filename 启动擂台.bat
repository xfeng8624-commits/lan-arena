@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 局域网擂台 - 教师机
echo.
echo   正在启动擂台服务，请稍候...
echo.
python server.py
echo.
echo   服务已退出。按任意键关闭窗口。
pause >nul
