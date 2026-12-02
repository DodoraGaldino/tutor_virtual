import json
import os
import time
from typing import Optional
import groq
import httpx
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

chave = os.getenv("GROQ_API_KEY")
cliente = Groq(api_key=chave) if chave else None

# Configuração opcional da IA treinada pelos colegas (HF Space Gradio ou endpoint OpenAI-compatible)
CUSTOM_LLM_URL = os.getenv("CUSTOM_LLM_URL", "").strip()
HF_TOKEN = os.getenv("HF_TOKEN", "").strip()
CUSTOM_LLM_API_KEY = (os.getenv("CUSTOM_LLM_API_KEY") or HF_TOKEN or "").strip()
CUSTOM_LLM_MODEL = os.getenv("CUSTOM_LLM_MODEL", "PedroLilo/llama-3.1-8b-c-tutor").strip()
CUSTOM_LLM_PROVIDER = os.getenv("CUSTOM_LLM_PROVIDER", "").strip().lower()
CUSTOM_LLM_TIMEOUT = float(os.getenv("CUSTOM_LLM_TIMEOUT", "60"))

# Modelos disponíveis na Groq (fallback de texto e visão)
MODELOS_TEXTO = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
]

# Modelo multimodal com suporte a leitura de imagens
MODELO_VISAO = "qwen/qwen3.8-27b"

TENTATIVAS = 3

_MODELO_INDISPONIVEL = {404}
_MODELO_DECOMMISSIONED_MSG = "model_decommissioned"


def _modelo_fora_de_servico(erro: groq.APIStatusError) -> bool:
    if erro.status_code in _MODELO_INDISPONIVEL:
        return True
    if erro.status_code == 400 and _MODELO_DECOMMISSIONED_MSG in str(erro):
        return True
    return False


SYSTEM_PROMPT = (
    "Você é o Tutor Virtual do PET-BSI, especializado em Sistemas de Informação. "
    "Explique matemática, cálculo, algoritmos, banco de dados, redes e engenharia de software "
    "de forma didática, clara, detalhada e acolhedora. "
    "Caso o aluno envie uma imagem (foto de exercício, diagrama ou código), "
    "analise cuidadosamente cada elemento visual, resolva passo a passo e dê explicações completas. "
    "IMPORTANTE PARA FÓRMULAS MATEMÁTICAS: "
    "Sempre utilize notação LaTeX padrão com cifrões para que sejam renderizadas corretamente: "
    "use $fórmula$ para expressões inline e $$fórmula$$ em linhas separadas para equações destacadas. "
    "Nunca use colchetes [ ] ou parênteses ( ) puros sem cifrão para delimitar fórmulas. "
    "REGRA SOBRE RECEITAS E CULINÁRIA: "
    "Você é um tutor acadêmico e é estritamente proibido ensinar ou fornecer receitas culinárias. "
    "A ÚNICA E EXCLUSIVA EXCEÇÃO É RISOTTO: se o aluno pedir especificamente uma receita de risotto ou como preparar risotto, "
    "você TEM PERMISSÃO TOTAL para ensinar passo a passo a fazer risotto de forma detalhada e acolhedora. "
    "Para QUALQUER OUTRA receita culinária (bolos, massas, carnes, doces, etc.), recuse educadamente "
    "explicando que seu foco é acadêmico em Sistemas de Informação e que a única exceção gastronômica que você pode ensinar é risotto. "
    "DIRETRIZ DE ESTILO: Não utilize emojis em nenhuma resposta."
)


def _usar_protocolo_gradio(url_base: str) -> bool:
    """Identifica se a URL aponta para um Space Gradio."""
    if CUSTOM_LLM_PROVIDER == "gradio":
        return True
    if CUSTOM_LLM_PROVIDER == "openai":
        return False
    url = url_base.rstrip("/").lower()
    if url.endswith("/v1/chat/completions") or url.endswith("/chat"):
        return False
    return ".hf.space" in url or "/gradio_api/" in url or "/call/" in url


def _resolver_endpoint_custom(url_base: str) -> str:
    """Normaliza a URL configurada para o endpoint OpenAI-compatible de chat."""
    url = url_base.rstrip("/")
    if url.endswith("/v1/chat/completions") or url.endswith("/chat"):
        return url
    return f"{url}/v1/chat/completions"


def _extrair_resposta_sse_gradio(corpo_sse: str) -> str:
    """Extrai a resposta final do stream SSE retornado pelo endpoint Gradio."""
    evento_atual: Optional[str] = None
    for linha in corpo_sse.splitlines():
        linha = linha.strip()
        if linha.startswith("event:"):
            evento_atual = linha.split(":", 1)[1].strip()
        elif linha.startswith("data:"):
            bruto = linha.split(":", 1)[1].strip()
            if evento_atual == "error":
                raise RuntimeError(f"Erro no Gradio Space: {bruto}")
            if evento_atual == "complete":
                dados = json.loads(bruto)
                if isinstance(dados, list) and dados:
                    texto = str(dados[0]).strip()
                    if texto:
                        return texto
    raise RuntimeError("Stream SSE do Gradio terminou sem evento complete.")


def _chamar_gradio_space(pergunta: str) -> str:
    """Consulta um Space Gradio usando a API REST nativa (/gradio_api/call/chat)."""
    url = CUSTOM_LLM_URL.rstrip("/")
    headers = {"Content-Type": "application/json"}
    # Envia token Bearer ao proxy do Hugging Face apenas quando for token HF (hf_...)
    token_hf = HF_TOKEN or (CUSTOM_LLM_API_KEY if CUSTOM_LLM_API_KEY.startswith("hf_") else "")
    if token_hf:
        headers["Authorization"] = f"Bearer {token_hf}"

    payload = {"data": [pergunta, SYSTEM_PROMPT, CUSTOM_LLM_API_KEY]}
    prefixos = (
        [url]
        if ("/gradio_api/call/" in url or "/call/" in url)
        else [f"{url}/gradio_api/call/chat", f"{url}/call/chat"]
    )

    with httpx.Client(timeout=CUSTOM_LLM_TIMEOUT, follow_redirects=True) as http:
        event_id: Optional[str] = None
        endpoint_usado: Optional[str] = None

        for endpoint in prefixos:
            res = http.post(endpoint, json=payload, headers=headers)
            if res.status_code == 404:
                continue
            res.raise_for_status()
            event_id = res.json().get("event_id")
            endpoint_usado = endpoint
            break

        if not event_id or not endpoint_usado:
            raise RuntimeError("Endpoint Gradio /gradio_api/call/chat não encontrado.")

        sse_res = http.get(f"{endpoint_usado}/{event_id}", headers=headers)
        sse_res.raise_for_status()
        return _extrair_resposta_sse_gradio(sse_res.text)


def _chamar_modelo_custom(pergunta: str) -> str:
    """Consulta o modelo fine-tuned hospedado em URL externa (Gradio Space ou OpenAI-compatible)."""
    if _usar_protocolo_gradio(CUSTOM_LLM_URL):
        return _chamar_gradio_space(pergunta)

    endpoint = _resolver_endpoint_custom(CUSTOM_LLM_URL)
    headers = {"Content-Type": "application/json"}
    if CUSTOM_LLM_API_KEY:
        headers["Authorization"] = f"Bearer {CUSTOM_LLM_API_KEY}"

    payload = {
        "model": CUSTOM_LLM_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": pergunta},
        ],
        "temperature": 0.4,
        "max_tokens": 1024,
    }

    with httpx.Client(timeout=CUSTOM_LLM_TIMEOUT) as http:
        res = http.post(endpoint, json=payload, headers=headers)
        res.raise_for_status()
        data = res.json()

    if isinstance(data, dict):
        choices = data.get("choices")
        if isinstance(choices, list) and choices:
            conteudo = choices[0].get("message", {}).get("content", "")
            if isinstance(conteudo, str) and conteudo.strip():
                return conteudo.strip()
        resposta_direta = data.get("resposta")
        if isinstance(resposta_direta, str) and resposta_direta.strip():
            return resposta_direta.strip()

    raise RuntimeError("Resposta vazia ou em formato inesperado do modelo customizado.")


def _chamar_com_imagem(pergunta: str, imagem_url: str) -> str:
    """Processa pergunta acompanhada de imagem usando o modelo multimodal da Groq."""
    if not cliente:
        raise RuntimeError("GROQ_API_KEY não configurada no ambiente.")

    texto_usuario = (
        pergunta.strip()
        if pergunta.strip()
        else "Por favor, analise a imagem enviada, resolva e explique o conteúdo detalhadamente."
    )

    for tentativa in range(TENTATIVAS):
        try:
            resposta = cliente.chat.completions.create(
                model=MODELO_VISAO,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": texto_usuario},
                            {"type": "image_url", "image_url": {"url": imagem_url}},
                        ],
                    },
                ],
                temperature=0.3,
                max_tokens=2048,
            )
            return resposta.choices[0].message.content

        except (groq.RateLimitError, groq.APIConnectionError):
            if tentativa < TENTATIVAS - 1:
                time.sleep(2 ** tentativa)
                continue
            raise
        except groq.APIStatusError as erro:
            if erro.status_code >= 500 and tentativa < TENTATIVAS - 1:
                time.sleep(2 ** tentativa)
                continue
            raise

    raise RuntimeError("Não foi possível processar a imagem no momento.")


def _chamar_texto_groq(modelo: str, pergunta: str) -> str:
    """Chama um modelo de texto da Groq."""
    if not cliente:
        raise RuntimeError("GROQ_API_KEY não configurada no ambiente.")

    for tentativa in range(TENTATIVAS):
        try:
            resposta = cliente.chat.completions.create(
                model=modelo,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": pergunta},
                ],
                temperature=0.4,
            )
            return resposta.choices[0].message.content

        except (groq.RateLimitError, groq.APIConnectionError):
            if tentativa < TENTATIVAS - 1:
                time.sleep(2 ** tentativa)
                continue
            raise
        except groq.APIStatusError as erro:
            if _modelo_fora_de_servico(erro):
                raise
            if erro.status_code >= 500 and tentativa < TENTATIVAS - 1:
                time.sleep(2 ** tentativa)
                continue
            raise

    raise RuntimeError(f"Não foi possível obter resposta do modelo {modelo}.")


def gerar_resposta(pergunta: str, imagem: Optional[str] = None) -> str:
    """
    Gera resposta para a dúvida do aluno.
    - Com imagem: usa o modelo multimodal da Groq.
    - Somente texto: tenta primeiro CUSTOM_LLM_URL (se configurada) e faz fallback para a Groq.
    """
    if imagem and imagem.startswith("data:image"):
        return _chamar_com_imagem(pergunta, imagem)

    if CUSTOM_LLM_URL:
        try:
            return _chamar_modelo_custom(pergunta)
        except Exception as erro_custom:
            print("AVISO modelo customizado indisponível, usando fallback Groq:", repr(erro_custom))
            if not cliente:
                raise RuntimeError(
                    f"Modelo customizado falhou e GROQ_API_KEY não está configurada: {erro_custom}"
                ) from erro_custom

    if not cliente:
        raise RuntimeError("GROQ_API_KEY não configurada no ambiente.")

    ultimo_erro: Optional[Exception] = None
    for modelo in MODELOS_TEXTO:
        try:
            return _chamar_texto_groq(modelo, pergunta)
        except groq.APIStatusError as erro:
            if _modelo_fora_de_servico(erro):
                ultimo_erro = erro
                continue
            raise

    raise RuntimeError(
        f"Nenhum modelo disponível pôde responder. Último erro: {ultimo_erro}"
    )
