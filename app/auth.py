"""Autenticação por token: clientes autorizados ficam em tokens.json.

Formato do arquivo:
    [
      {"cliente": "empresa-a", "token": "..."},
      {"cliente": "sistema-b", "token": "..."}
    ]

O arquivo é relido automaticamente quando muda (não precisa reiniciar o serviço).
Para gerar um token novo: python -m app.auth novo <cliente>
"""

import hmac
import json
import logging
import secrets
import sys
import threading
from pathlib import Path

from app.config import settings

log = logging.getLogger("uvicorn.error")


def _ler(caminho: Path) -> dict[str, str]:
    """Lê e valida o arquivo. Retorna {token: cliente}."""
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise RuntimeError(
            f"Arquivo de tokens não encontrado: {caminho}\n"
            f"  Crie com: python -m app.auth novo <nome-do-cliente>\n"
            f"  (modelo em tokens.example.json)"
        ) from None
    except json.JSONDecodeError as e:
        raise RuntimeError(f"JSON inválido em {caminho}: {e}") from None

    if not isinstance(dados, list):
        raise RuntimeError(f"{caminho}: o conteúdo deve ser uma lista de {{\"cliente\", \"token\"}}.")

    tokens: dict[str, str] = {}
    for i, item in enumerate(dados):
        cliente = item.get("cliente") if isinstance(item, dict) else None
        token = item.get("token") if isinstance(item, dict) else None
        if not isinstance(cliente, str) or not cliente.strip() or not isinstance(token, str) or not token.strip():
            raise RuntimeError(f"{caminho}: item {i} precisa de \"cliente\" e \"token\" preenchidos.")
        token, cliente = token.strip(), cliente.strip()
        if token in tokens:
            raise RuntimeError(f"{caminho}: token repetido (clientes {tokens[token]!r} e {cliente!r}).")
        tokens[token] = cliente
    if not tokens:
        raise RuntimeError(f"{caminho}: nenhum token cadastrado.")
    return tokens


class Tokens:
    def __init__(self, caminho: Path) -> None:
        self.caminho = caminho
        self._lock = threading.Lock()
        self._tokens = _ler(caminho)  # na inicialização, erro impede o serviço de subir
        self._mtime = caminho.stat().st_mtime_ns
        log.info("Tokens carregados de %s: %d cliente(s)", caminho, len(self._tokens))

    def _recarregar_se_mudou(self) -> None:
        try:
            mtime = self.caminho.stat().st_mtime_ns
        except FileNotFoundError:
            mtime = None
        if mtime == self._mtime:
            return
        with self._lock:
            if mtime == self._mtime:
                return
            try:
                self._tokens = _ler(self.caminho)
                log.info("Tokens recarregados: %d cliente(s)", len(self._tokens))
            except RuntimeError as e:
                # Mantém a última lista válida (ex.: arquivo salvo pela metade durante a edição)
                log.error("Falha ao recarregar tokens, mantendo a lista anterior: %s", e)
            self._mtime = mtime

    def cliente(self, token: str | None) -> str | None:
        """Nome do cliente dono do token, ou None se inválido."""
        if not token:
            return None
        self._recarregar_se_mudou()
        encontrado = None
        for valido, cliente in self._tokens.items():
            # Comparação em tempo constante; percorre todos para não vazar a posição
            if hmac.compare_digest(token.encode(), valido.encode()):
                encontrado = cliente
        return encontrado


def _novo(cliente: str) -> None:
    caminho = settings.tokens_file
    dados = json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else []
    if any(isinstance(d, dict) and d.get("cliente") == cliente for d in dados):
        sys.exit(f"Já existe um token para o cliente {cliente!r} em {caminho}.")
    token = secrets.token_urlsafe(32)
    dados.append({"cliente": cliente, "token": token})
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    caminho.chmod(0o600)
    print(f"Cliente: {cliente}\nToken:   {token}\nSalvo em {caminho}")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "novo":
        sys.exit("Uso: python -m app.auth novo <nome-do-cliente>")
    _novo(sys.argv[2])
