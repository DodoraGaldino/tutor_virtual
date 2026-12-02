"""
Script para rodar no Google Colab (GPU T4 gratuita) e converter
o adaptador LoRA PedroLilo/llama-3.1-8b-c-tutor para GGUF (Q4_K_M),
enviando direto para um repositório GGUF no Hugging Face Hub.

Como usar no Google Colab:
1. Runtime -> Change runtime type -> T4 GPU
2. Instale o Unsloth em uma célula:
   !pip install unsloth
3. Cole e execute o código abaixo preenchendo seu HF_TOKEN (permissão Write).
"""

from unsloth import FastLanguageModel

REPO_ORIGEM = "PedroLilo/llama-3.1-8b-c-tutor"
REPO_DESTINO_GGUF = "PedroLilo/llama-3.1-8b-c-tutor-gguf"
HF_TOKEN = "COLE_SEU_TOKEN_WRITE_AQUI"

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name=REPO_ORIGEM,
    max_seq_length=2048,
    dtype=None,
    load_in_4bit=True,
)

model.push_to_hub_gguf(
    REPO_DESTINO_GGUF,
    tokenizer,
    quantization_method="q4_k_m",
    token=HF_TOKEN,
    private=False,
)

print(f"Concluído! Modelo GGUF disponível em: https://huggingface.co/{REPO_DESTINO_GGUF}")

