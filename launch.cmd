@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (.venv\Scripts\python.exe workbench.py) else (py -3.11 workbench.py)
