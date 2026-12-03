"""Repositório SQLite para cache local e gerenciamento de artigos científicos."""

from contextlib import closing
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import config
from mapa.banco import inicializar_banco, obter_conexao
from mapa.repositorio import registrar_auditoria


class RepositorioArtigos:
    """Camada de acesso a dados da tabela artigos no SQLite."""

    def __init__(self, caminho_banco: Path = config.BANCO_SQLITE):
        self.caminho_banco = Path(caminho_banco)
        inicializar_banco(self.caminho_banco)

    def salvar_lote(self, artigos: List[Dict[str, Any]]) -> Tuple[int, int]:
        """Salva artigos no cache local evitando duplicação de DOI ou título."""
        inseridos = 0
        ignorados = 0

        with closing(obter_conexao(self.caminho_banco)) as conexao:
            for artigo in artigos:
                doi = artigo.get("doi")
                titulo = str(artigo.get("titulo") or "").strip()
                if not titulo:
                    ignorados += 1
                    continue

                # Quando não há DOI, evita duplicar pelo título exato
                if not doi:
                    existente = conexao.execute(
                        "SELECT id FROM artigos WHERE LOWER(titulo) = LOWER(?)",
                        (titulo,),
                    ).fetchone()
                    if existente is not None:
                        ignorados += 1
                        continue

                cursor = conexao.execute(
                    """
                    INSERT OR IGNORE INTO artigos (
                        titulo, autores, ano, periodico, doi, link,
                        resumo, categoria, acesso_aberto, relevancia, favorito
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        titulo,
                        str(artigo.get("autores") or ""),
                        artigo.get("ano"),
                        str(artigo.get("periodico") or ""),
                        doi,
                        str(artigo.get("link") or ""),
                        str(artigo.get("resumo") or ""),
                        str(artigo.get("categoria") or ""),
                        str(artigo.get("acesso_aberto") or "Não"),
                        float(artigo.get("relevancia") or 0.0),
                        int(artigo.get("favorito") or 0),
                    ),
                )
                if cursor.rowcount > 0:
                    inseridos += 1
                else:
                    ignorados += 1

            conexao.commit()

        return inseridos, ignorados

    def listar(
        self,
        categoria: Optional[str] = None,
        ano: Optional[int] = None,
        busca: str = "",
        apenas_favoritos: bool = False,
    ) -> List[Dict[str, Any]]:
        """Lista artigos do cache local aplicando filtros opcionais."""
        consulta = "SELECT * FROM artigos WHERE 1=1"
        parametros: List[Any] = []

        if categoria and categoria != "Todas":
            consulta += " AND categoria = ?"
            parametros.append(categoria)

        if ano is not None:
            consulta += " AND ano = ?"
            parametros.append(int(ano))

        if apenas_favoritos:
            consulta += " AND favorito = 1"

        termo = busca.strip()
        if termo:
            consulta += (
                " AND (LOWER(titulo) LIKE ? OR LOWER(autores) LIKE ? "
                "OR LOWER(resumo) LIKE ? OR LOWER(periodico) LIKE ?)"
            )
            padrao = f"%{termo.lower()}%"
            parametros.extend([padrao, padrao, padrao, padrao])

        consulta += " ORDER BY relevancia DESC, ano DESC, id DESC"

        with closing(obter_conexao(self.caminho_banco)) as conexao:
            linhas = conexao.execute(consulta, tuple(parametros)).fetchall()

        return [dict(linha) for linha in linhas]

    def listar_anos(self) -> List[int]:
        """Retorna os anos distintos presentes no cache, em ordem decrescente."""
        with closing(obter_conexao(self.caminho_banco)) as conexao:
            linhas = conexao.execute(
                "SELECT DISTINCT ano FROM artigos WHERE ano IS NOT NULL ORDER BY ano DESC"
            ).fetchall()
        return [int(linha["ano"]) for linha in linhas]

    def remover(self, artigo_id: int, usuario: Optional[str]) -> Tuple[bool, str]:
        """Remove um artigo do cache local (exclusivo para usuários institucionais)."""
        if not usuario or str(usuario).strip().upper() == "VISITANTE":
            return False, "Permissão negada. Apenas usuários institucionais podem remover artigos."

        with closing(obter_conexao(self.caminho_banco)) as conexao:
            existente = conexao.execute(
                "SELECT id, titulo, doi FROM artigos WHERE id = ?",
                (int(artigo_id),),
            ).fetchone()

            if existente is None:
                return False, "Artigo não encontrado no cache."

            conexao.execute("DELETE FROM artigos WHERE id = ?", (int(artigo_id),))
            conexao.commit()

        registrar_auditoria(
            str(usuario).strip().lower(),
            "REMOVER_ARTIGO",
            str(artigo_id),
            f"Titulo={existente['titulo'][:80]}",
            caminho_banco=self.caminho_banco,
        )
        return True, "Artigo removido do cache com registro de auditoria."

    def alternar_favorito(self, artigo_id: int) -> Tuple[bool, bool, str]:
        """Marca ou desmarca um artigo como favorito no cache SQLite."""
        with closing(obter_conexao(self.caminho_banco)) as conexao:
            linha = conexao.execute(
                "SELECT id, favorito FROM artigos WHERE id = ?",
                (int(artigo_id),),
            ).fetchone()

            if linha is None:
                return False, False, "Artigo não encontrado no cache."

            novo_valor = 0 if int(linha["favorito"] or 0) == 1 else 1
            conexao.execute(
                "UPDATE artigos SET favorito = ? WHERE id = ?",
                (novo_valor, int(artigo_id)),
            )
            conexao.commit()

        eh_favorito = novo_valor == 1
        msg = "Artigo marcado como favorito." if eh_favorito else "Artigo removido dos favoritos."
        return True, eh_favorito, msg


# --- Funções públicas para uso pela interface ---

def salvar_artigos_cache(
    artigos: List[Dict[str, Any]],
    caminho_banco: Path = config.BANCO_SQLITE,
) -> Tuple[int, int]:
    """Salva uma lista de artigos no cache SQLite."""
    return RepositorioArtigos(caminho_banco).salvar_lote(artigos)


def listar_artigos(
    categoria: Optional[str] = None,
    ano: Optional[int] = None,
    busca: str = "",
    apenas_favoritos: bool = False,
    caminho_banco: Path = config.BANCO_SQLITE,
) -> List[Dict[str, Any]]:
    """Lista artigos do cache SQLite com filtros."""
    return RepositorioArtigos(caminho_banco).listar(
        categoria=categoria,
        ano=ano,
        busca=busca,
        apenas_favoritos=apenas_favoritos,
    )


def listar_anos_artigos(caminho_banco: Path = config.BANCO_SQLITE) -> List[int]:
    """Retorna a lista de anos disponíveis no cache de artigos."""
    return RepositorioArtigos(caminho_banco).listar_anos()


def remover_artigo(
    artigo_id: int,
    usuario: Optional[str],
    caminho_banco: Path = config.BANCO_SQLITE,
) -> Tuple[bool, str]:
    """Remove um artigo do cache (apenas usuários institucionais)."""
    return RepositorioArtigos(caminho_banco).remover(artigo_id=artigo_id, usuario=usuario)


def alternar_favorito_artigo(
    artigo_id: int,
    caminho_banco: Path = config.BANCO_SQLITE,
) -> Tuple[bool, bool, str]:
    """Marca ou desmarca um artigo como favorito no banco SQLite."""
    return RepositorioArtigos(caminho_banco).alternar_favorito(artigo_id=artigo_id)
