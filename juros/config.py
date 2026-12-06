from __future__ import annotations

import io
import os
from pathlib import Path

from dotenv import dotenv_values

VARIAVEIS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_MODEL")
PLACEHOLDERS = {"cole-sua-chave-aqui", "sua-chave", "sua_chave", "your-api-key", ""}
RAIZ_PROJETO = Path(__file__).resolve().parent.parent


class ErroConfiguracao(RuntimeError):
    pass


def mascarar(chave: str) -> str:
    if len(chave) <= 10:
        return f"'{chave}' ({len(chave)} caracteres)"
    return f"{chave[:4]}…{chave[-4:]} ({len(chave)} caracteres)"


def _ler_texto(caminho: Path) -> tuple[str, str | None]:
    dados = caminho.read_bytes()
    if dados[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return dados.decode("utf-16"), "UTF-16"
    if dados[:3] == b"\xef\xbb\xbf":
        return dados[3:].decode("utf-8", errors="replace"), "UTF-8 com BOM"
    return dados.decode("utf-8", errors="replace"), None


def _localizar(caminho: Path, explicito: bool, avisos: list[str]) -> Path | None:
    if caminho.is_file():
        return caminho
    if explicito:
        raise ErroConfiguracao(f"Arquivo {caminho} não encontrado.")
    for pasta in dict.fromkeys([Path.cwd(), RAIZ_PROJETO]):
        for nome in (".env.txt", "env", "env.txt", ".env.env"):
            if (pasta / nome).is_file():
                raise ErroConfiguracao(
                    f"Encontrei '{pasta / nome}', mas o nome precisa ser exatamente '.env' "
                    f"(sem extensão). No Windows: ren \"{pasta / nome}\" .env")
    alternativo = RAIZ_PROJETO / ".env"
    if alternativo.is_file():
        avisos.append(f"Não há .env em {Path.cwd()}; usando {alternativo}.")
        return alternativo
    return None


def carregar_env(caminho: Path = Path(".env"), explicito: bool = False) -> list[str]:
    avisos: list[str] = []
    arquivo = _localizar(caminho, explicito, avisos)
    if arquivo is None:
        return avisos
    texto, codificacao = _ler_texto(arquivo)
    if codificacao:
        avisos.append(f"{arquivo} está em {codificacao}; li mesmo assim. Prefira salvar como UTF-8.")
    valores = {k.strip().lstrip("﻿"): (v or "").strip()
               for k, v in dotenv_values(stream=io.StringIO(texto)).items()}
    avisos.insert(0, f"Configuração lida de {arquivo.resolve()}")

    if not any(k in valores for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY")):
        parecidos = [k for k in valores if "KEY" in k.upper() or "GEMINI" in k.upper()]
        dica = f" Encontrei {parecidos}; renomeie para GEMINI_API_KEY." if parecidos else ""
        avisos.append(f"O arquivo não define GEMINI_API_KEY.{dica}")

    for nome in VARIAVEIS:
        if nome not in valores:
            continue
        do_arquivo = valores[nome]
        no_terminal = os.environ.get(nome)
        if no_terminal is not None and no_terminal != do_arquivo:
            if nome == "GEMINI_MODEL":
                avisos.append(f"GEMINI_MODEL do terminal ('{no_terminal}') tem prioridade sobre o "
                              f".env ('{do_arquivo}').")
            else:
                avisos.append(
                    f"ATENÇÃO: {nome} também está definida no terminal ({mascarar(no_terminal)}) e "
                    f"ela tem prioridade sobre o .env ({mascarar(do_arquivo)}). Se não é a que você "
                    f"quer, feche e abra o terminal ou rode: Remove-Item Env:{nome} (PowerShell) / "
                    f"unset {nome} (bash).")
            continue
        os.environ[nome] = do_arquivo
    return avisos


def chave_configurada() -> tuple[str, str]:
    for nome in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        valor = os.environ.get(nome)
        if valor is not None:
            valor = valor.strip().strip('"').strip("'")
            if valor.lower() in PLACEHOLDERS:
                raise ErroConfiguracao(
                    f"{nome} ainda tem o valor de exemplo ('{valor}'). Cole a sua chave real do "
                    f"https://aistudio.google.com/apikey no lugar.")
            return valor, nome
    raise ErroConfiguracao(
        "Chave do Gemini não encontrada. Na pasta do projeto, copie .env.example para .env e preencha GEMINI_API_KEY (crie em https://aistudio.google.com/apikey), ou rode com --sem-ia.")
