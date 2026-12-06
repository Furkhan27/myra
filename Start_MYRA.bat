@echo off
rem Compatibility alias. Use Start_StockLens.bat for new launches.
call "%~dp0Start_StockLens.bat" %*
exit /b %ERRORLEVEL%
