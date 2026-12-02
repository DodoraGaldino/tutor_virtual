@echo off
chcp 65001 > nul
echo ===================================================
echo   Tutor Virtual PET-BSI - Servidor Local Ollama
echo ===================================================
echo.

set OLLAMA_HOST=0.0.0.0:11434
set OLLAMA_ORIGINS=*
set MODELO_HF=hf.co/PedroLilo/llama-3.1-8b-c-tutor-gguf:Q4_K_M
set MODELO_LOCAL=PedroLilo/llama-3.1-8b-c-tutor

where ollama > nul 2>&1
if errorlevel 1 (
    echo [ERRO] Ollama nao encontrado. Instale em: https://ollama.com/download
    pause
    exit /b 1
)

where cloudflared > nul 2>&1
if errorlevel 1 (
    echo [ERRO] cloudflared nao encontrado.
    echo Instale no PowerShell com: winget install Cloudflare.cloudflared
    pause
    exit /b 1
)

echo [1/4] Iniciando servidor Ollama em 0.0.0.0:11434...
start "Ollama Server" cmd /k "set OLLAMA_HOST=0.0.0.0:11434 && set OLLAMA_ORIGINS=* && ollama serve"
timeout /t 4 /nobreak > nul

echo [2/4] Verificando modelo %MODELO_LOCAL%...
ollama list | findstr /C:"%MODELO_LOCAL%" > nul 2>&1
if errorlevel 1 (
    echo Baixando modelo GGUF do Hugging Face...
    ollama pull %MODELO_HF%
    if errorlevel 1 (
        echo [ERRO] Falha ao baixar %MODELO_HF%.
        echo Confira se o GGUF ja foi gerado com hf_space\converter_gguf_colab.py
        pause
        exit /b 1
    )
    ollama cp %MODELO_HF% %MODELO_LOCAL%
)

echo [3/4] Aquecendo modelo na memoria...
ollama run %MODELO_LOCAL% "Responda apenas: OK"

echo.
echo [4/4] Abrindo tunel Cloudflare...
echo Copie a URL https://....trycloudflare.com exibida abaixo e cole em CUSTOM_LLM_URL no Render!
echo.
cloudflared tunnel --url http://localhost:11434
