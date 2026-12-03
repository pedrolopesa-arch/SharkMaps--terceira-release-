"""Camada de acesso a dados para avaliações de espécies e conteúdos no SQLite."""

from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import config
from mapa.banco import inicializar_banco, obter_conexao
from mapa.repositorio import registrar_auditoria


class RepositorioAvaliacoes:
    """Repositório responsável por gravar, consultar e remover avaliações no SQLite."""

    def __init__(self, caminho_banco: Path = config.BANCO_SQLITE):
        self.caminho_banco = Path(caminho_banco)
        inicializar_banco(self.caminho_banco)

    def adicionar(
        self,
        alvo_tipo: str,
        alvo_id: str,
        nota: Any,
        comentario: str = "",
        autor: str = "Visitante",
    ) -> Tuple[bool, str]:
        """Valida os campos e registra uma nova avaliação no banco."""
        tipo_limpo = str(alvo_tipo or "").strip().lower()
        alvo_limpo = str(alvo_id or "").strip()

        if not tipo_limpo or not alvo_limpo:
            return False, "Selecione um item válido para avaliar."

        try:
            nota_int = int(nota)
        except (TypeError, ValueError):
            return False, "Selecione uma nota válida entre 1 e 5."

        if nota_int < 1 or nota_int > 5:
            return False, "A nota deve estar entre 1 e 5."

        comentario_limpo = str(comentario or "").strip()
        if len(comentario_limpo) > config.TAMANHO_MAX_COMENTARIO:
            return (
                False,
                f"O comentário deve ter no máximo {config.TAMANHO_MAX_COMENTARIO} caracteres.",
            )

        autor_limpo = str(autor or "").strip() or "Visitante"
        autor_limpo = autor_limpo[:80]
        data_hoje = datetime.now().strftime("%Y-%m-%d %H:%M")

        with closing(obter_conexao(self.caminho_banco)) as conexao:
            conexao.execute(
                """
                INSERT INTO avaliacoes (alvo_tipo, alvo_id, nota, comentario, data, autor)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (tipo_limpo, alvo_limpo, nota_int, comentario_limpo, data_hoje, autor_limpo),
            )
            conexao.commit()

        return True, "Avaliação registrada com sucesso!"

    def listar(self, alvo_tipo: str, alvo_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retorna as avaliações ordenadas da mais recente para a mais antiga."""
        tipo_limpo = str(alvo_tipo or "").strip().lower()
        consulta = """
            SELECT id, alvo_tipo, alvo_id, nota, comentario, data, autor
            FROM avaliacoes
            WHERE alvo_tipo = ?
        """
        parametros: List[Any] = [tipo_limpo]

        if alvo_id is not None:
            consulta += " AND alvo_id = ?"
            parametros.append(str(alvo_id).strip())

        consulta += " ORDER BY id DESC"

        with closing(obter_conexao(self.caminho_banco)) as conexao:
            linhas = conexao.execute(consulta, tuple(parametros)).fetchall()

        return [dict(linha) for linha in linhas]

    def obter_resumo_por_alvo(self, alvo_tipo: str = "especie") -> Dict[str, Dict[str, Any]]:
        """Retorna um dicionário aninhado {alvo_id: {'media': float, 'total': int}}."""
        tipo_limpo = str(alvo_tipo or "").strip().lower()

        with closing(obter_conexao(self.caminho_banco)) as conexao:
            linhas = conexao.execute(
                """
                SELECT
                    alvo_id,
                    ROUND(AVG(nota), 2) AS media,
                    COUNT(*) AS total
                FROM avaliacoes
                WHERE alvo_tipo = ?
                GROUP BY alvo_id
                """,
                (tipo_limpo,),
            ).fetchall()

        resumo: Dict[str, Dict[str, Any]] = {}
        for linha in linhas:
            resumo[linha["alvo_id"]] = {
                "media": float(linha["media"] or 0.0),
                "total": int(linha["total"] or 0),
            }
        return resumo

    def remover(self, avaliacao_id: int, usuario: Optional[str]) -> Tuple[bool, str]:
        """Remove uma avaliação (exclusivo para usuários institucionais) com auditoria."""
        if not usuario or str(usuario).strip().upper() == "VISITANTE":
            return False, "Permissão negada. Apenas usuários institucionais podem remover avaliações."

        with closing(obter_conexao(self.caminho_banco)) as conexao:
            existente = conexao.execute(
                "SELECT id, alvo_tipo, alvo_id, nota FROM avaliacoes WHERE id = ?",
                (int(avaliacao_id),),
            ).fetchone()

            if existente is None:
                return False, "Avaliação não encontrada."

            conexao.execute("DELETE FROM avaliacoes WHERE id = ?", (int(avaliacao_id),))
            conexao.commit()

        registrar_auditoria(
            str(usuario).strip().lower(),
            "REMOVER_AVALIACAO",
            str(avaliacao_id),
            f"Alvo={existente['alvo_tipo']}:{existente['alvo_id']}, Nota={existente['nota']}",
            caminho_banco=self.caminho_banco,
        )
        return True, "Avaliação removida com registro de auditoria."


# --- Funções públicas para uso pela interface ---

def adicionar_avaliacao(
    alvo_tipo: str,
    alvo_id: str,
    nota: Any,
    comentario: str = "",
    autor: str = "Visitante",
    caminho_banco: Path = config.BANCO_SQLITE,
) -> Tuple[bool, str]:
    """Adiciona uma avaliação no banco SQLite."""
    return RepositorioAvaliacoes(caminho_banco).adicionar(
        alvo_tipo=alvo_tipo,
        alvo_id=alvo_id,
        nota=nota,
        comentario=comentario,
        autor=autor,
    )


def listar_avaliacoes(
    alvo_tipo: str,
    alvo_id: Optional[str] = None,
    caminho_banco: Path = config.BANCO_SQLITE,
) -> List[Dict[str, Any]]:
    """Lista avaliações de um tipo/alvo no banco SQLite."""
    return RepositorioAvaliacoes(caminho_banco).listar(alvo_tipo=alvo_tipo, alvo_id=alvo_id)


def obter_resumo_avaliacoes(
    alvo_tipo: str = "especie",
    caminho_banco: Path = config.BANCO_SQLITE,
) -> Dict[str, Dict[str, Any]]:
    """Retorna média e total de avaliações agrupados por alvo_id."""
    return RepositorioAvaliacoes(caminho_banco).obter_resumo_por_alvo(alvo_tipo=alvo_tipo)


def remover_avaliacao(
    avaliacao_id: int,
    usuario: Optional[str],
    caminho_banco: Path = config.BANCO_SQLITE,
) -> Tuple[bool, str]:
    """Remove uma avaliação se o solicitante for usuário institucional."""
    return RepositorioAvaliacoes(caminho_banco).remover(avaliacao_id=avaliacao_id, usuario=usuario)
