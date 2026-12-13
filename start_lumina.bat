@echo off
echo Starting Lumina AI Stack...

:: Start Backend using the project virtual environment
start "Lumina Backend" cmd /k "cd backend && ..\.venv\Scripts\python.exe main.py"

:: Start Frontend
start "Lumina Frontend" cmd /k "cd frontend && npm run dev"

echo Lumina AI is running!
echo Backend:  http://127.0.0.1:8080
echo Frontend: http://localhost:5173
