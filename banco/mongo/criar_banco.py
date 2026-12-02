import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from dotenv import dotenv_values
from pymongo import MongoClient
from pymongo.errors import PyMongoError, WriteError

PASTA = Path(__file__).resolve().parent
CODIGO_VALIDACAO = 121


def carregar(nome):
    return json.loads((PASTA / nome).read_text(encoding="utf-8"))


def converter(valor):
    if isinstance(valor, dict):
        if set(valor) == {"$date"}:
            return datetime.fromisoformat(valor["$date"].replace("Z", "+00:00"))
        return {chave: converter(item) for chave, item in valor.items()}
    if isinstance(valor, list):
        return [converter(item) for item in valor]
    return valor


def verificar_vazio(db):
    ocupadas = [nome for nome in db.list_collection_names() if db[nome].find_one() is not None]
    if ocupadas:
        raise SystemExit(
            f"O banco '{db.name}' já tem dados em: {', '.join(sorted(ocupadas))}.\n"
            "Nada foi alterado. Defina um nome novo em MONGODB_DB no .env e rode de novo."
        )


def criar(db, colecoes, validadores):
    existentes = set(db.list_collection_names())
    for nome, definicao in colecoes.items():
        validador = validadores.get(nome)
        if nome not in existentes:
            db.create_collection(nome, **({"validator": validador} if validador else {}))
        elif validador:
            db.command("collMod", nome, validator=validador)
        for indice in definicao["indexes"]:
            db[nome].create_index(list(indice["keys"].items()), **indice.get("options", {}))
        print(f"criada: {nome} ({len(definicao['indexes'])} índices, validação: {'sim' if validador else 'não'})")


def testar(db, colecoes, validadores):
    falhas = []
    for nome in validadores:
        for caso, exemplo in colecoes[nome]["documentos_exemplo"].items():
            documento = converter(exemplo)
            try:
                inserido = db[nome].insert_one(documento).inserted_id
            except WriteError as erro:
                falhas.append(f"{nome}/{caso}: exemplo recusado (código {erro.code})")
            else:
                db[nome].delete_one({"_id": inserido})
        try:
            inserido = db[nome].insert_one({"teste_invalido": True}).inserted_id
        except WriteError as erro:
            if erro.code != CODIGO_VALIDACAO:
                falhas.append(f"{nome}: erro inesperado (código {erro.code})")
        else:
            db[nome].delete_one({"_id": inserido})
            falhas.append(f"{nome}: documento inválido foi aceito")
    return falhas


def main():
    ambiente = {**dotenv_values(PASTA.parents[1] / ".env"), **os.environ}
    uri = ambiente.get("MONGODB_URI")
    if not uri:
        raise SystemExit("MONGODB_URI não encontrada no .env.")
    colecoes = carregar("modelagem.json")["collections"]
    validadores = carregar("validadores.json")
    try:
        with MongoClient(uri, serverSelectionTimeoutMS=15000) as cliente:
            nome_banco = ambiente.get("MONGODB_DB")
            if not nome_banco:
                raise SystemExit("MONGODB_DB não encontrada no .env.")
            db = cliente[nome_banco]
            db.command("ping")
            print(f"Conectado. Banco: {db.name}")
            verificar_vazio(db)
            criar(db, colecoes, validadores)
            falhas = testar(db, colecoes, validadores)
    except PyMongoError as erro:
        mensagem = re.sub(r"mongodb(\+srv)?://\S+", "<uri>", str(erro))
        raise SystemExit(f"Falhou: {type(erro).__name__}: {mensagem}")
    if falhas:
        print("\n".join(falhas))
        sys.exit(1)
    print(f"Pronto: {len(colecoes)} coleções criadas e validações testadas.")


if __name__ == "__main__":
    main()
