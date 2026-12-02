---
title: Tutor Virtual PET-BSI LLM
colorFrom: purple
colorTo: indigo
sdk: gradio
sdk_version: 5.12.0
python_version: "3.10"
app_file: app.py
---

# Tutor Virtual PET-BSI — Servidor GGUF (Hugging Face Space Gratuito)

Este Space usa o **SDK Gradio (100% gratuito em `CPU basic`)** para executar a versão GGUF (`Q4_K_M`) do modelo fine-tuned `PedroLilo/llama-3.1-8b-c-tutor` usando `llama-cpp-python` pré-compilado.

## Variáveis de ambiente opcionais no Space (Settings → Variables & secrets)
- `GGUF_REPO_ID`: repositório GGUF no Hugging Face (padrão: `PedroLilo/llama-3.1-8b-c-tutor-gguf`)
- `GGUF_FILENAME`: opcional — se vazio, busca automaticamente o arquivo `.gguf` (preferindo `Q4_K_M`)
- `SPACE_API_KEY`: opcional (Secret) — se definido, exige essa chave nas chamadas via API
- `HF_TOKEN`: opcional (Secret) — necessário apenas se o repositório GGUF for privado
