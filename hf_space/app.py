import os
import threading
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException
from huggingface_hub import hf_hub_download, list_repo_files
from llama_cpp import Llama
from pydantic import BaseModel

GGUF_REPO_ID = os.getenv("GGUF_REPO_ID", "PedroLilo/llama-3.1-8b-c-tutor-gguf").strip()
GGUF_FILENAME = os.getenv("GGUF_FILENAME", "").strip()
HF_TOKEN = os.getenv("HF_TOKEN", "").strip() or None
SPACE_API_KEY = os.getenv("SPACE_API_KEY", "").strip()
LLM_CTX = int(os.getenv("LLM_CTX", "4096"))
LLM_THREADS = int(os.getenv("LLM_THREADS", "2"))

_llm: Optional[Llama] = None
_load_error: Optional[str] = None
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


def _carregar_modelo() -> None:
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


@asynccontextmanager
async def lifespan(_app: FastAPI):
    threading.Thread(target=_carregar_modelo, daemon=True).start()
    yield


app = FastAPI(
    title="Tutor Virtual GGUF Inference",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatCompletionRequest(BaseModel):
    model: Optional[str] = None
    messages: List[ChatMessage]
    temperature: float = 0.4
    max_tokens: int = 1024


class SimpleChatRequest(BaseModel):
    pergunta: str
    system_prompt: Optional[str] = None


def _validar_chave(authorization: Optional[str]) -> None:
    if not SPACE_API_KEY:
        return
    esperado = f"Bearer {SPACE_API_KEY}"
    if authorization != esperado:
        raise HTTPException(status_code=401, detail="Não autorizado.")


def _garantir_modelo_pronto() -> Llama:
    if _load_error:
        raise HTTPException(status_code=500, detail=f"Falha ao carregar modelo: {_load_error}")
    if _llm is None:
        raise HTTPException(status_code=503, detail="Modelo ainda está sendo baixado/carregado.")
    return _llm


@app.get("/")
def health():
    if _load_error:
        return {"status": "error", "detail": _load_error}
    if _llm is None:
        return {"status": "loading", "repo": GGUF_REPO_ID}
    return {"status": "ok", "repo": GGUF_REPO_ID}


@app.post("/v1/chat/completions")
def chat_completions(
    body: ChatCompletionRequest,
    authorization: Optional[str] = Header(default=None),
):
    _validar_chave(authorization)
    llm = _garantir_modelo_pronto()

    msgs = [{"role": m.role, "content": m.content} for m in body.messages]
    with _infer_lock:
        resultado = llm.create_chat_completion(
            messages=msgs,
            temperature=body.temperature,
            max_tokens=body.max_tokens,
        )
    return resultado


@app.post("/chat")
def simple_chat(
    body: SimpleChatRequest,
    authorization: Optional[str] = Header(default=None),
):
    _validar_chave(authorization)
    llm = _garantir_modelo_pronto()

    msgs = []
    if body.system_prompt:
        msgs.append({"role": "system", "content": body.system_prompt})
    msgs.append({"role": "user", "content": body.pergunta})

    with _infer_lock:
        resultado = llm.create_chat_completion(
            messages=msgs,
            temperature=0.4,
            max_tokens=1024,
        )
    conteudo = resultado["choices"][0]["message"]["content"]
    return {"resposta": conteudo}
