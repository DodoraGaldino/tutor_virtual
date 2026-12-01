import json
import sqlite3
from typing import Optional
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from services.ia_service import gerar_resposta

app = FastAPI(
    title="Tutor Virtual PET-BSI",
    description="Assistente educacional com IA para Sistemas de Informação",
    version="1.3.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

# Permite conexões do frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Schema da requisição
class Mensagem(BaseModel):
    pergunta: str = ""
    imagem: Optional[str] = None


@app.get("/")
def raiz():
    return {"status": "ok"}


@app.post("/chat")
def conversar(mensagem: Mensagem):
    try:
        resposta = gerar_resposta(mensagem.pergunta, mensagem.imagem)
        return {
            "pergunta_recebida": mensagem.pergunta,
            "resposta": resposta
        }
    except Exception as erro:
        print("ERRO:", repr(erro))
        return {
            "erro": repr(erro)
        }


def init_db():
    with sqlite3.connect("historico.db") as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS historico_usuario (
                user_id TEXT PRIMARY KEY,
                dados TEXT,
                atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

init_db()


class HistoricoPayload(BaseModel):
    conversations: list


@app.get("/history/{user_id}")
def obter_historico(user_id: str):
    try:
        with sqlite3.connect("historico.db") as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT dados FROM historico_usuario WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            if row and row[0]:
                return {"conversations": json.loads(row[0])}
            return {"conversations": []}
    except Exception as e:
        return {"conversations": [], "erro": str(e)}


@app.post("/history/{user_id}")
def salvar_historico(user_id: str, payload: HistoricoPayload):
    try:
        with sqlite3.connect("historico.db") as conn:
            conn.execute(
                "INSERT OR REPLACE INTO historico_usuario (user_id, dados, atualizado_em) VALUES (?, ?, CURRENT_TIMESTAMP)",
                (user_id, json.dumps(payload.conversations))
            )
        return {"status": "ok"}
    except Exception as e:
        return {"status": "erro", "detalhe": str(e)}
