@echo off
REM Inicia o site Ideal Oficina no Windows (http://127.0.0.1:8000).
REM Antes da primeira vez: python -m venv venv  ^&^&  venv\Scripts\pip install -r requirements.txt
REM e copie senhas\.env.example para senhas\.env com os dados do seu banco.
call venv\Scripts\activate
start "" http://127.0.0.1:8000
python -m uvicorn app:app --reload
pause
