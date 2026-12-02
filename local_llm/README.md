# Rodando a IA dos colegas localmente (PC próprio ou do laboratório)

Este diretório contém o script para rodar `PedroLilo/llama-3.1-8b-c-tutor` no seu computador ou em um PC do laboratório usando **Ollama** + **Cloudflare Tunnel**, sem pagar nenhuma hospedagem.

## Pré-requisitos na máquina
1. **Hardware recomendado:** mínimo 16 GB de RAM (ou GPU NVIDIA com 6–8+ GB VRAM; com 4 GB VRAM + 16 GB RAM o Ollama divide as camadas automaticamente).
2. **Modelo em formato GGUF:** o repositório `PedroLilo/llama-3.1-8b-c-tutor` no Hugging Face contém apenas o adaptador LoRA. Antes da primeira execução, converta para GGUF (`Q4_K_M`) uma única vez rodando [converter_gguf_colab.py](../hf_space/converter_gguf_colab.py) no Google Colab (GPU T4 grátis).
3. **Programas instalados:**
   - [Ollama](https://ollama.com/download)
   - `cloudflared` (no Windows: `winget install Cloudflare.cloudflared`)

## Como iniciar
1. Execute [iniciar_ollama_tunel.bat](iniciar_ollama_tunel.bat).
   *(Ele já configura `OLLAMA_HOST=0.0.0.0:11434` e `OLLAMA_ORIGINS=*` para evitar erro `403` no túnel.)*
2. Copie a URL gerada (`https://xxxx.trycloudflare.com`).
3. No painel do **Render → Environment**, configure:
   - `CUSTOM_LLM_URL` = `https://xxxx.trycloudflare.com`
   - `CUSTOM_LLM_MODEL` = `PedroLilo/llama-3.1-8b-c-tutor`

> Quando o PC estiver desligado ou o túnel fechado, o backend faz **fallback automático para a Groq**, mantendo o site funcionando normalmente.
