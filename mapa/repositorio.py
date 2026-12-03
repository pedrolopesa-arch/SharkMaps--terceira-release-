"""Camada de dados do SharkMaps em SQLite com validação geográfica, auditoria e backup."""

from datetime import datetime
from pathlib import Path
import shutil
from typing import Any, Dict, List, Optional, Tuple, Union
import pandas as pd

import config
from mapa.banco import inicializar_banco, obter_conexao

COLUNAS_PADRAO = config.COLUNAS_CSV


def _resolver_banco(caminho: Optional[Union[str, Path]]) -> Path:
    """Resolve o caminho do banco SQLite (mantém compatibilidade com chamadas legadas)."""
    if caminho is None:
        return config.BANCO_SQLITE
    caminho_path = Path(caminho)
    if caminho_path.suffix.lower() == ".db":
        return caminho_path
    return config.BANCO_SQLITE


def validar_coordenadas(lat: float, lon: float) -> Tuple[bool, str]:
    """Valida se as coordenadas estão dentro dos limites do litoral de PE ou Fernando de Noronha."""
    lim_pe = config.LIMITES_LITORAL_PE
    lim_fn = config.LIMITES_NORONHA

    no_litoral_pe = (
        lim_pe["lat_min"] <= lat <= lim_pe["lat_max"]
        and lim_pe["lon_min"] <= lon <= lim_pe["lon_max"]
    )
    em_noronha = (
        lim_fn["lat_min"] <= lat <= lim_fn["lat_max"]
        and lim_fn["lon_min"] <= lon <= lim_fn["lon_max"]
    )

    if no_litoral_pe or em_noronha:
        return True, "Coordenadas válidas para a zona de monitoramento de Pernambuco."

    return False, (
        "Trava Geográfica Ativada: As coordenadas informadas estão fora da área de monitoramento "
        "de Pernambuco. O SharkMaps aceita apenas pontos no litoral pernambucano (lat -8.95 a -7.50, "
        "lon -35.25 a -34.75) ou no Arquipélago de Fernando de Noronha (lat -3.95 a -3.75, lon -32.55 a -32.35)."
    )


def verificar_duplicidade(
    df: pd.DataFrame,
    lat: float,
    lon: float,
    data: str,
    nome: str,
    tolerancia_graus: float = 0.003,
) -> bool:
    """Verifica se já existe registro com a mesma data e coordenadas muito próximas ou mesmo nome."""
    if df.empty:
        return False

    data_limpa = str(data).strip()
    if data_limpa:
        # Mesma data e proximidade espacial (< ~300 metros)
        mesma_data = df[df["data"].astype(str).str.strip() == data_limpa]
        if not mesma_data.empty:
            for _, r in mesma_data.iterrows():
                try:
                    r_lat = float(r["lat"])
                    r_lon = float(r["lon"])
                    if abs(r_lat - lat) <= tolerancia_graus and abs(r_lon - lon) <= tolerancia_graus:
                        return True
                except Exception:
                    continue

    # Mesmo nome exato no mesmo município/trecho e mesma data
    nome_limpo = str(nome).strip().lower()
    if nome_limpo and data_limpa:
        nomes_existentes = df["nome"].astype(str).str.strip().str.lower()
        mesmo_nome_data = df[
            (nomes_existentes == nome_limpo) & (df["data"].astype(str).str.strip() == data_limpa)
        ]
        if not mesmo_nome_data.empty:
            return True

    return False


def registrar_auditoria(
    usuario: str,
    acao: str,
    registro_id: str,
    detalhes: str,
    caminho_banco: Path = config.BANCO_SQLITE,
) -> None:
    """Registra a operação na tabela auditoria do SQLite e também no arquivo auditoria.log."""
    timestamp_log = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    detalhe_completo = f"registro_id={registro_id} | {detalhes}"

    try:
        inicializar_banco(caminho_banco)
        with obter_conexao(caminho_banco) as conexao:
            conexao.execute(
                """
                INSERT INTO auditoria (data_hora, sessao, operacao, detalhe)
                VALUES (?, ?, ?, ?)
                """,
                (timestamp_log, usuario, acao, detalhe_completo),
            )
            conexao.commit()
    except Exception as e:
        print(f"Erro ao gravar auditoria no SQLite: {e}")

    # Mantém o registro em texto para rastreabilidade legível
    config.AUDITORIA_LOG.parent.mkdir(parents=True, exist_ok=True)
    linha = f"[{timestamp_log}] usuario={usuario} | acao={acao} | registro_id={registro_id} | detalhes={detalhes}\n"
    try:
        with open(config.AUDITORIA_LOG, "a", encoding="utf-8") as f:
            f.write(linha)
    except Exception as e:
        print(f"Erro ao gravar auditoria em arquivo: {e}")


def gerar_backup_banco(caminho_banco: Union[str, Path] = config.BANCO_SQLITE) -> Optional[Path]:
    """Cria uma cópia de backup do arquivo .db em dados/backups/ com carimbo de data/hora."""
    caminho_banco = Path(caminho_banco)
    if not caminho_banco.is_file():
        return None

    config.BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destino = config.BACKUPS_DIR / f"sharkmaps_backup_{timestamp}_{caminho_banco.name}"

    try:
        shutil.copy2(caminho_banco, destino)
        return destino
    except Exception as e:
        print(f"Erro ao gerar backup do banco: {e}")
        return None


class RepositorioPontos:
    """Repositório responsável pelo acesso aos pontos georreferenciados no SQLite."""

    def __init__(self, caminho_banco: Path = config.BANCO_SQLITE):
        self.caminho_banco = Path(caminho_banco)
        inicializar_banco(self.caminho_banco)

    def _gerar_proximo_id(self) -> str:
        """Gera um ID sequencial único no formato PE-XXX sem colidir com registros existentes."""
        with obter_conexao(self.caminho_banco) as conexao:
            linhas = conexao.execute("SELECT id FROM pontos").fetchall()

        maior_numero = 0
        for linha in linhas:
            reg_id = str(linha["id"])
            if reg_id.startswith("PE-"):
                sufixo = reg_id.replace("PE-", "", 1)
                if sufixo.isdigit():
                    maior_numero = max(maior_numero, int(sufixo))

        return f"PE-{maior_numero + 1:03d}"

    def carregar(self, apenas_oficiais: bool = False) -> pd.DataFrame:
        """Lê os pontos do SQLite e converte para DataFrame no formato esperado pelo mapa."""
        consulta = """
            SELECT
                id,
                tipo,
                local AS nome,
                latitude AS lat,
                longitude AS lon,
                data,
                especie,
                descricao,
                fonte,
                status
            FROM pontos
        """
        parametros: Tuple[Any, ...] = ()
        if apenas_oficiais:
            consulta += " WHERE LOWER(TRIM(status)) = ?"
            parametros = ("oficial",)

        consulta += " ORDER BY id"

        with obter_conexao(self.caminho_banco) as conexao:
            linhas = conexao.execute(consulta, parametros).fetchall()

        if not linhas:
            return pd.DataFrame(columns=COLUNAS_PADRAO)

        # Converte sqlite3.Row para lista de dicionários antes de montar o DataFrame
        registros: List[Dict[str, Any]] = [dict(linha) for linha in linhas]
        df = pd.DataFrame(registros, columns=COLUNAS_PADRAO)
        df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
        df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
        df = df.dropna(subset=["lat", "lon"])
        df["status"] = df["status"].fillna("oficial").astype(str).str.strip().str.lower()
        df = df.fillna("")
        return df.reset_index(drop=True)

    def adicionar(self, ponto: Dict[str, Any], usuario: Optional[str] = None) -> Tuple[bool, str]:
        """Valida coordenadas e duplicidade, faz backup e insere um novo ponto no banco."""
        try:
            lat = float(str(ponto.get("lat", 0)).replace(",", "."))
            lon = float(str(ponto.get("lon", 0)).replace(",", "."))
        except ValueError:
            return False, "Coordenadas numéricas inválidas."

        valido, msg_geo = validar_coordenadas(lat, lon)
        if not valido:
            return False, msg_geo

        nome_local = str(ponto.get("nome", ponto.get("local", ""))).strip()
        data_ocorrencia = str(ponto.get("data", "")).strip()

        df_atual = self.carregar(apenas_oficiais=False)
        if verificar_duplicidade(df_atual, lat, lon, data_ocorrencia, nome_local):
            return False, "Trava de Integridade: Já existe um registro cadastrado para esta mesma data e local aproximado."

        if usuario:
            gerar_backup_banco(self.caminho_banco)

        novo_id = str(ponto.get("id") or self._gerar_proximo_id())
        tipo = str(ponto.get("tipo", "incidente")).strip() or "incidente"
        especie = str(ponto.get("especie", "")).strip()
        descricao = str(ponto.get("descricao", "")).strip()
        fonte = str(ponto.get("fonte", "")).strip()
        status = str(ponto.get("status", "oficial" if usuario else "pendente")).strip().lower()
        criado_por = usuario.strip().lower() if usuario else None

        with obter_conexao(self.caminho_banco) as conexao:
            conexao.execute(
                """
                INSERT INTO pontos (
                    id, tipo, local, latitude, longitude, data,
                    especie, descricao, fonte, status, criado_por
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    novo_id,
                    tipo,
                    nome_local,
                    lat,
                    lon,
                    data_ocorrencia,
                    especie,
                    descricao,
                    fonte,
                    status,
                    criado_por,
                ),
            )
            conexao.commit()

        if usuario:
            registrar_auditoria(
                usuario,
                "ADICIONAR",
                novo_id,
                f"Tipo={tipo}, Nome={nome_local}",
                caminho_banco=self.caminho_banco,
            )
        else:
            registrar_auditoria(
                "VISITANTE",
                "RELATO_PENDENTE",
                novo_id,
                f"Nome={nome_local}",
                caminho_banco=self.caminho_banco,
            )

        return True, "Registro salvo com sucesso!"

    def aprovar(self, registro_id: str, usuario: str) -> bool:
        """Altera o status de um relato pendente para oficial."""
        gerar_backup_banco(self.caminho_banco)
        with obter_conexao(self.caminho_banco) as conexao:
            cursor = conexao.execute(
                "UPDATE pontos SET status = 'oficial' WHERE id = ?",
                (str(registro_id),),
            )
            conexao.commit()
            alterado = cursor.rowcount > 0

        if alterado:
            registrar_auditoria(
                usuario,
                "APROVAR",
                str(registro_id),
                "Status alterado para oficial",
                caminho_banco=self.caminho_banco,
            )
        return alterado

    def excluir(self, registro_id: str, usuario: str) -> bool:
        """Remove um registro pelo ID após gerar backup e registra auditoria."""
        gerar_backup_banco(self.caminho_banco)
        with obter_conexao(self.caminho_banco) as conexao:
            cursor = conexao.execute(
                "DELETE FROM pontos WHERE id = ?",
                (str(registro_id),),
            )
            conexao.commit()
            removido = cursor.rowcount > 0

        if removido:
            registrar_auditoria(
                usuario,
                "EXCLUIR",
                str(registro_id),
                "Registro removido da base",
                caminho_banco=self.caminho_banco,
            )
        return removido

    def editar(self, registro_id: str, novos_dados: Dict[str, Any], usuario: str) -> Tuple[bool, str]:
        """Atualiza os campos de um ponto existente com trava geográfica e auditoria."""
        with obter_conexao(self.caminho_banco) as conexao:
            atual = conexao.execute(
                "SELECT * FROM pontos WHERE id = ?",
                (str(registro_id),),
            ).fetchone()

        if atual is None:
            return False, "Registro não encontrado."

        try:
            lat = float(str(novos_dados.get("lat", novos_dados.get("latitude", atual["latitude"]))).replace(",", "."))
            lon = float(str(novos_dados.get("lon", novos_dados.get("longitude", atual["longitude"]))).replace(",", "."))
        except ValueError:
            return False, "Coordenadas numéricas inválidas."

        valido, msg = validar_coordenadas(lat, lon)
        if not valido:
            return False, msg

        gerar_backup_banco(self.caminho_banco)

        tipo = str(novos_dados.get("tipo", atual["tipo"]))
        local = str(novos_dados.get("nome", novos_dados.get("local", atual["local"])))
        data = str(novos_dados.get("data", atual["data"]))
        especie = str(novos_dados.get("especie", atual["especie"]))
        descricao = str(novos_dados.get("descricao", atual["descricao"]))
        fonte = str(novos_dados.get("fonte", atual["fonte"]))
        status = str(novos_dados.get("status", atual["status"])).strip().lower()

        with obter_conexao(self.caminho_banco) as conexao:
            conexao.execute(
                """
                UPDATE pontos
                SET tipo = ?, local = ?, latitude = ?, longitude = ?,
                    data = ?, especie = ?, descricao = ?, fonte = ?, status = ?
                WHERE id = ?
                """,
                (tipo, local, lat, lon, data, especie, descricao, fonte, status, str(registro_id)),
            )
            conexao.commit()

        registrar_auditoria(
            usuario,
            "EDITAR",
            str(registro_id),
            f"Campos={list(novos_dados.keys())}",
            caminho_banco=self.caminho_banco,
        )
        return True, "Registro atualizado com sucesso!"


# --- Funções públicas mantidas para compatibilidade com a camada de interface ---

def carregar_pontos(
    caminho: Optional[Union[str, Path]] = None,
    apenas_oficiais: bool = False,
) -> pd.DataFrame:
    """Carrega os pontos do banco SQLite em formato DataFrame."""
    repo = RepositorioPontos(_resolver_banco(caminho))
    return repo.carregar(apenas_oficiais=apenas_oficiais)


def adicionar_ponto(
    caminho: Optional[Union[str, Path]],
    ponto: Dict[str, Any],
    usuario: Optional[str] = None,
) -> Tuple[bool, str]:
    """Adiciona um novo ponto no banco SQLite com validações e auditoria."""
    repo = RepositorioPontos(_resolver_banco(caminho))
    return repo.adicionar(ponto, usuario=usuario)


def aprovar_ponto(
    caminho: Optional[Union[str, Path]],
    registro_id: str,
    usuario: str,
) -> bool:
    """Aprova um relato pendente no banco SQLite."""
    repo = RepositorioPontos(_resolver_banco(caminho))
    return repo.aprovar(registro_id, usuario=usuario)


def excluir_ponto(
    caminho: Optional[Union[str, Path]],
    registro_id: str,
    usuario: str,
) -> bool:
    """Exclui um ponto do banco SQLite."""
    repo = RepositorioPontos(_resolver_banco(caminho))
    return repo.excluir(registro_id, usuario=usuario)


def editar_ponto(
    caminho: Optional[Union[str, Path]],
    registro_id: str,
    novos_dados: Dict[str, Any],
    usuario: str,
) -> Tuple[bool, str]:
    """Edita um ponto existente no banco SQLite."""
    repo = RepositorioPontos(_resolver_banco(caminho))
    return repo.editar(registro_id, novos_dados, usuario=usuario)


def exportar_csv(
    caminho_origem: Optional[Union[str, Path]],
    caminho_destino: Union[str, Path],
    usuario: str,
) -> bool:
    """Exporta os pontos do banco SQLite para um arquivo CSV com registro de auditoria."""
    try:
        banco = _resolver_banco(caminho_origem)
        df = RepositorioPontos(banco).carregar(apenas_oficiais=False)
        Path(caminho_destino).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(caminho_destino, index=False, encoding="utf-8")
        registrar_auditoria(
            usuario,
            "EXPORTAR_CSV",
            "TODOS",
            f"Destino={caminho_destino}",
            caminho_banco=banco,
        )
        return True
    except Exception as e:
        print(f"Erro ao exportar CSV: {e}")
        return False
