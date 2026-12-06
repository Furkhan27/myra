@echo off
rem Compatibility alias. Use Test_StockLens.bat for new checks.
call "%~dp0Test_StockLens.bat" %*
exit /b %ERRORLEVEL%
