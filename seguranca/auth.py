"""Módulo de autenticação institucional em SQLite com hash SHA-256 + salt."""

from datetime import datetime
import hashlib
from pathlib import Path
import re
import secrets
from typing import Any, Dict, List, Optional, Tuple

import config
from mapa.banco import inicializar_banco, obter_conexao

DOMINIOS_AUTORIZADOS = (
    "@ufrpe.br",
    "@ufpe.br",
    "@upe.br",
    "@pe.gov.br",
    "@cemit.pe.gov.br",
    "@bombeiros.pe.gov.br",
    "@ibama.gov.br",
    "@icmbio.gov.br",
    "@gov.br",
)


def _gerar_salt() -> str:
    """Gera um salt criptográfico aleatório e seguro."""
    return secrets.token_hex(16)


def _calcular_hash(senha: str, salt: str) -> str:
    """Calcula o hash SHA-256 combinando a senha e o salt."""
    conteudo = (salt + senha).encode("utf-8")
    return hashlib.sha256(conteudo).hexdigest()


def inicializar_admins_se_necessario(caminho_banco: Path = config.BANCO_SQLITE) -> None:
    """Cria as tabelas e insere os administradores padrão se a tabela admins estiver vazia."""
    inicializar_banco(caminho_banco)

    with obter_conexao(caminho_banco) as conexao:
        total = conexao.execute("SELECT COUNT(*) AS total FROM admins").fetchone()["total"]
        if total > 0:
            return

        salt_super = _gerar_salt()
        hash_super = _calcular_hash("SharkUFRPE@2026", salt_super)

        salt_cemit = _gerar_salt()
        hash_cemit = _calcular_hash("SharkUFRPE@2026", salt_cemit)

        agora = datetime.now().isoformat()
        admins_iniciais = [
            (
                "admin",
                "Super-Administrador do Sistema",
                "UFRPE / Projeto SharkMaps",
                "admin@ufrpe.br",
                "superadmin",
                salt_super,
                hash_super,
                1,
                None,
                agora,
            ),
            (
                "admin_cemit",
                "Comitê Estadual de Monitoramento de Incidentes com Tubarões",
                "CEMIT - Pernambuco",
                "contato.cemit@pe.gov.br",
                "pesquisador",
                salt_cemit,
                hash_cemit,
                1,
                "admin",
                agora,
            ),
        ]

        conexao.executemany(
            """
            INSERT INTO admins (
                usuario, nome, instituicao, email, nivel,
                salt, hash_senha, ativo, criado_por, criado_em
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            admins_iniciais,
        )
        conexao.commit()


def _buscar_usuario(usuario: str, caminho_banco: Path = config.BANCO_SQLITE) -> Optional[Dict[str, Any]]:
    """Busca um registro de administrador pelo nome de usuário normalizado."""
    inicializar_admins_se_necessario(caminho_banco)
    usuario_normalizado = usuario.strip().lower()

    with obter_conexao(caminho_banco) as conexao:
        linha = conexao.execute(
            "SELECT * FROM admins WHERE usuario = ?",
            (usuario_normalizado,),
        ).fetchone()

    return dict(linha) if linha else None


def verificar_credenciais(
    usuario: str,
    senha: str,
    caminho_banco: Path = config.BANCO_SQLITE,
) -> Optional[Dict[str, Any]]:
    """Verifica usuário e senha contra a tabela admins.

    Retorna os dados do usuário (sem salt/hash) se válido e ativo, ou None.
    """
    dados = _buscar_usuario(usuario, caminho_banco)
    if not dados or not bool(dados.get("ativo", 1)):
        return None

    salt = dados.get("salt", "")
    hash_esperado = dados.get("hash_senha", "")
    hash_calculado = _calcular_hash(senha, salt)

    if secrets.compare_digest(hash_calculado, hash_esperado):
        return {
            "usuario": dados["usuario"],
            "nome": dados.get("nome", ""),
            "instituicao": dados.get("instituicao", ""),
            "email": dados.get("email", ""),
            "papel": dados.get("nivel", "pesquisador"),
        }
    return None


def trocar_senha(
    usuario: str,
    senha_atual: str,
    nova_senha: str,
    caminho_banco: Path = config.BANCO_SQLITE,
) -> Tuple[bool, str]:
    """Altera a senha de um usuário autenticado."""
    if len(nova_senha) < 8:
        return False, "A nova senha deve ter pelo menos 8 caracteres."

    dados = _buscar_usuario(usuario, caminho_banco)
    if not dados:
        return False, "Usuário não encontrado."

    salt = dados.get("salt", "")
    hash_esperado = dados.get("hash_senha", "")

    if not secrets.compare_digest(_calcular_hash(senha_atual, salt), hash_esperado):
        return False, "Senha atual incorreta."

    novo_salt = _gerar_salt()
    novo_hash = _calcular_hash(nova_senha, novo_salt)
    agora = datetime.now().isoformat()

    with obter_conexao(caminho_banco) as conexao:
        conexao.execute(
            """
            UPDATE admins
            SET salt = ?, hash_senha = ?, atualizado_em = ?
            WHERE usuario = ?
            """,
            (novo_salt, novo_hash, agora, dados["usuario"]),
        )
        conexao.commit()

    return True, "Senha alterada com sucesso!"


def validar_email_institucional(email: str) -> bool:
    """Verifica se o e-mail pertence aos domínios acadêmicos ou oficiais credenciados."""
    email_limpo = email.strip().lower()
    return any(email_limpo.endswith(dom) for dom in DOMINIOS_AUTORIZADOS)


def cadastrar_pesquisador(
    solicitante: str,
    novo_usuario: str,
    senha_inicial: str,
    nome: str,
    instituicao_matricula: str,
    email: str,
    papel: str = "pesquisador",
    caminho_banco: Path = config.BANCO_SQLITE,
) -> Tuple[bool, str]:
    """Cadastra um novo pesquisador/moderador no sistema (exclusivo para Super-Admin)."""
    dados_solicitante = _buscar_usuario(solicitante, caminho_banco)
    if not dados_solicitante or dados_solicitante.get("nivel") != "superadmin":
        return False, "Permissão negada. Apenas Super-Administradores podem credenciar pesquisadores."

    usuario_norm = re.sub(r"[^a-zA-Z0-9_.-]", "", novo_usuario.strip().lower())
    if not usuario_norm or len(usuario_norm) < 3:
        return False, "Identificador de usuário inválido (mínimo de 3 caracteres alfanuméricos)."

    if _buscar_usuario(usuario_norm, caminho_banco) is not None:
        return False, f"O usuário '{usuario_norm}' já está cadastrado no sistema."

    if len(senha_inicial) < 8:
        return False, "A senha inicial deve possuir no mínimo 8 caracteres."

    if not validar_email_institucional(email):
        return False, (
            "E-mail institucional inválido. É obrigatório utilizar domínio acadêmico ou oficial "
            "(@ufrpe.br, @ufpe.br, @upe.br ou órgãos governamentais autorizados)."
        )

    salt = _gerar_salt()
    hash_senha = _calcular_hash(senha_inicial, salt)
    nivel = papel if papel in ("pesquisador", "superadmin") else "pesquisador"
    agora = datetime.now().isoformat()

    with obter_conexao(caminho_banco) as conexao:
        conexao.execute(
            """
            INSERT INTO admins (
                usuario, nome, instituicao, email, nivel,
                salt, hash_senha, ativo, criado_por, criado_em
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                usuario_norm,
                nome.strip(),
                instituicao_matricula.strip(),
                email.strip().lower(),
                nivel,
                salt,
                hash_senha,
                dados_solicitante["usuario"],
                agora,
            ),
        )
        conexao.commit()

    return True, f"Pesquisador '{usuario_norm}' cadastrado com sucesso!"


def alternar_status_usuario(
    solicitante: str,
    usuario_alvo: str,
    ativo: bool,
    caminho_banco: Path = config.BANCO_SQLITE,
) -> Tuple[bool, str]:
    """Ativa ou desativa o acesso de um pesquisador."""
    dados_solicitante = _buscar_usuario(solicitante, caminho_banco)
    alvo_norm = usuario_alvo.strip().lower()

    if not dados_solicitante or dados_solicitante.get("nivel") != "superadmin":
        return False, "Permissão negada. Apenas Super-Administradores podem gerenciar acessos."

    if alvo_norm == dados_solicitante["usuario"]:
        return False, "Não é permitido desativar a própria conta de Super-Administrador."

    if _buscar_usuario(alvo_norm, caminho_banco) is None:
        return False, "Usuário alvo não encontrado."

    with obter_conexao(caminho_banco) as conexao:
        conexao.execute(
            "UPDATE admins SET ativo = ? WHERE usuario = ?",
            (1 if ativo else 0, alvo_norm),
        )
        conexao.commit()

    status_str = "ativado" if ativo else "desativado"
    return True, f"Usuário '{alvo_norm}' {status_str} com sucesso!"


def listar_usuarios(
    solicitante: str,
    caminho_banco: Path = config.BANCO_SQLITE,
) -> List[Dict[str, Any]]:
    """Retorna a lista de usuários sem dados sensíveis (para o painel de gestão)."""
    dados_solicitante = _buscar_usuario(solicitante, caminho_banco)
    if not dados_solicitante or dados_solicitante.get("nivel") != "superadmin":
        return []

    with obter_conexao(caminho_banco) as conexao:
        linhas = conexao.execute(
            """
            SELECT usuario, nome, instituicao, email, nivel, ativo, criado_em
            FROM admins
            ORDER BY usuario
            """
        ).fetchall()

    resultado = []
    for linha in linhas:
        resultado.append({
            "usuario": linha["usuario"],
            "nome": linha["nome"],
            "instituicao": linha["instituicao"],
            "email": linha["email"],
            "papel": linha["nivel"],
            "ativo": bool(linha["ativo"]),
            "criado_em": (linha["criado_em"] or "")[:10],
        })
    return resultado
