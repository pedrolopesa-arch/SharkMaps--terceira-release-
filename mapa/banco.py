"""Conexão e criação das tabelas do banco de dados SQLite do SharkMaps."""

import sqlite3
from pathlib import Path

import config


def obter_conexao(caminho_banco: Path = config.BANCO_SQLITE) -> sqlite3.Connection:
    """Abre uma conexão SQLite com chaves estrangeiras ativadas e acesso por nome de coluna."""
    caminho_banco = Path(caminho_banco)
    caminho_banco.parent.mkdir(parents=True, exist_ok=True)

    conexao = sqlite3.connect(caminho_banco)
    conexao.row_factory = sqlite3.Row
    # O SQLite não ativa chaves estrangeiras por padrão; ativamos em toda conexão
    conexao.execute("PRAGMA foreign_keys = ON;")
    return conexao


def _criar_tabela_admins(cursor: sqlite3.Cursor) -> None:
    """Cria a tabela de usuários institucionais (pesquisadores e administradores)."""
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS admins (
            usuario TEXT PRIMARY KEY,
            nome TEXT NOT NULL,
            instituicao TEXT NOT NULL DEFAULT '',
            email TEXT NOT NULL DEFAULT '',
            nivel TEXT NOT NULL DEFAULT 'pesquisador',
            salt TEXT NOT NULL,
            hash_senha TEXT NOT NULL,
            ativo INTEGER NOT NULL DEFAULT 1,
            criado_por TEXT,
            criado_em TEXT,
            atualizado_em TEXT
        );
        """
    )


def _criar_tabela_pontos(cursor: sqlite3.Cursor) -> None:
    """Cria a tabela de pontos georreferenciados (incidentes e postos de salva-vidas)."""
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS pontos (
            id TEXT PRIMARY KEY,
            tipo TEXT NOT NULL,
            local TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            data TEXT NOT NULL DEFAULT '',
            especie TEXT NOT NULL DEFAULT '',
            descricao TEXT NOT NULL DEFAULT '',
            fonte TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'oficial',
            criado_por TEXT,
            FOREIGN KEY (criado_por) REFERENCES admins (usuario)
        );
        """
    )


def _criar_tabela_auditoria(cursor: sqlite3.Cursor) -> None:
    """Cria a tabela de auditoria de operações do sistema."""
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS auditoria (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data_hora TEXT NOT NULL,
            sessao TEXT NOT NULL,
            operacao TEXT NOT NULL,
            detalhe TEXT NOT NULL DEFAULT ''
        );
        """
    )


def _criar_tabela_avaliacoes(cursor: sqlite3.Cursor) -> None:
    """Cria a tabela de avaliações de espécies e conteúdos educativos."""
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS avaliacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alvo_tipo TEXT NOT NULL,
            alvo_id TEXT NOT NULL,
            nota INTEGER NOT NULL CHECK (nota >= 1 AND nota <= 5),
            comentario TEXT NOT NULL DEFAULT '',
            data TEXT NOT NULL,
            autor TEXT NOT NULL DEFAULT 'Visitante'
        );
        """
    )


def _criar_tabela_artigos(cursor: sqlite3.Cursor) -> None:
    """Cria a tabela de cache local de artigos científicos."""
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS artigos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            autores TEXT NOT NULL DEFAULT '',
            ano INTEGER,
            periodico TEXT NOT NULL DEFAULT '',
            doi TEXT UNIQUE,
            link TEXT NOT NULL DEFAULT '',
            resumo TEXT NOT NULL DEFAULT '',
            categoria TEXT NOT NULL DEFAULT '',
            acesso_aberto TEXT NOT NULL DEFAULT 'Não',
            relevancia REAL NOT NULL DEFAULT 0.0,
            favorito INTEGER NOT NULL DEFAULT 0
        );
        """
    )


def inicializar_banco(caminho_banco: Path = config.BANCO_SQLITE) -> None:
    """Inicializa o banco SQLite criando todas as tabelas necessárias."""
    with obter_conexao(caminho_banco) as conexao:
        cursor = conexao.cursor()
        _criar_tabela_admins(cursor)
        _criar_tabela_pontos(cursor)
        _criar_tabela_auditoria(cursor)
        _criar_tabela_avaliacoes(cursor)
        _criar_tabela_artigos(cursor)
        conexao.commit()
