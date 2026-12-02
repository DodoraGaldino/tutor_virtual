import os
import threading
from typing import Optional

import gradio as gr
from huggingface_hub import hf_hub_download, list_repo_files
from llama_cpp import Llama

GGUF_REPO_ID = os.getenv("GGUF_REPO_ID", "PedroLilo/llama-3.1-8b-c-tutor-gguf").strip()
GGUF_FILENAME = os.getenv("GGUF_FILENAME", "").strip()
HF_TOKEN = os.getenv("HF_TOKEN", "").strip() or None
SPACE_API_KEY = os.getenv("SPACE_API_KEY", "").strip()
LLM_CTX = int(os.getenv("LLM_CTX", "4096"))
LLM_THREADS = int(os.getenv("LLM_THREADS", "2"))

DEFAULT_SYSTEM_PROMPT = (
    "Você é o Tutor Virtual do PET-BSI, especializado em Sistemas de Informação. "
    "Responda de forma clara, didática e acolhedora, sem utilizar emojis."
)

_llm: Optional[Llama] = None
_load_error: Optional[str] = None
_load_done = threading.Event()
_infer_lock = threading.Lock()


def _escolher_arquivo_gguf(repo_id: str) -> str:
    if GGUF_FILENAME:
        return GGUF_FILENAME
    arquivos = [f for f in list_repo_files(repo_id, token=HF_TOKEN) if f.lower().endswith(".gguf")]
    if not arquivos:
        raise RuntimeError(f"Nenhum arquivo .gguf encontrado em {repo_id}")
    for arq in arquivos:
        if "q4_k_m" in arq.lower():
            return arq
    return arquivos[0]


def _carregar_modelo_em_background() -> None:
    global _llm, _load_error
    try:
        nome_arquivo = _escolher_arquivo_gguf(GGUF_REPO_ID)
        caminho = hf_hub_download(
            repo_id=GGUF_REPO_ID,
            filename=nome_arquivo,
            token=HF_TOKEN,
        )
        _llm = Llama(
            model_path=caminho,
            n_ctx=LLM_CTX,
            n_threads=LLM_THREADS,
            chat_format="llama-3",
            verbose=False,
        )
    except Exception as exc:
        _load_error = repr(exc)
        print("Erro ao carregar GGUF:", _load_error)
    finally:
        _load_done.set()


threading.Thread(target=_carregar_modelo_em_background, daemon=True).start()


def responder(pergunta: str, system_prompt: str = "", api_key: str = "") -> str:
    if SPACE_API_KEY and api_key != SPACE_API_KEY:
        raise gr.Error("Chave de API inválida.")

    if not pergunta or not pergunta.strip():
        raise gr.Error("Envie uma pergunta válida.")

    if not _load_done.is_set():
        raise gr.Error("O modelo ainda está sendo carregado. Tente novamente em instantes.")

    if _load_error or _llm is None:
        raise gr.Error(f"Falha ao carregar o modelo: {_load_error}")

    prompt_sistema = system_prompt.strip() if system_prompt and system_prompt.strip() else DEFAULT_SYSTEM_PROMPT
    mensagens = [
        {"role": "system", "content": prompt_sistema},
        {"role": "user", "content": pergunta.strip()},
    ]

    with _infer_lock:
        resultado = _llm.create_chat_completion(
            messages=mensagens,
            temperature=0.4,
            max_tokens=1024,
        )

    return resultado["choices"][0]["message"]["content"].strip()


with gr.Blocks(title="Tutor Virtual PET-BSI LLM") as demo:
    gr.Markdown("## Tutor Virtual PET-BSI — Modelo GGUF")
    gr.Markdown(f"Repositório carregado: `{GGUF_REPO_ID}`")

    entrada = gr.Textbox(label="Pergunta", placeholder="Digite sua dúvida...", lines=3)
    with gr.Accordion("Configurações avançadas (opcional)", open=False):
        sys_input = gr.Textbox(label="System Prompt", value="", lines=2)
        key_input = gr.Textbox(label="API Key (se configurada)", value="", type="password")

    botao = gr.Button("Enviar", variant="primary")
    saida = gr.Textbox(label="Resposta", lines=8)

    botao.click(
        fn=responder,
        inputs=[entrada, sys_input, key_input],
        outputs=saida,
        api_name="chat",
    )


if __name__ == "__main__":
    demo.launch()
