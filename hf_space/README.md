---
title: Tutor Virtual PET-BSI LLM
colorFrom: purple
colorTo: indigo
sdk: docker
app_port: 7860
---

# Tutor Virtual PET-BSI — Servidor GGUF (Hugging Face Space)

Este Space executa a versão GGUF (`Q4_K_M`) do modelo fine-tuned `PedroLilo/llama-3.1-8b-c-tutor` em CPU gratuita (`cpu-basic`, 16 GB RAM) usando `llama-cpp-python` + FastAPI.

## Variáveis de ambiente no Space
- `GGUF_REPO_ID`: repositório GGUF no Hugging Face (padrão: `PedroLilo/llama-3.1-8b-c-tutor-gguf`)
- `GGUF_FILENAME`: opcional — se vazio, busca automaticamente o primeiro `.gguf` (preferindo `Q4_K_M`)
- `SPACE_API_KEY`: opcional (Secret) — se definido, exige `Authorization: Bearer <chave>`
- `HF_TOKEN`: opcional (Secret) — necessário apenas se o repositório GGUF for privado
