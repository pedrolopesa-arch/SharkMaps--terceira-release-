"""Script único de migração dos dados legados (CSV e JSON) para o banco SQLite."""

import csv
import json
from pathlib import Path
import sys

# Garante que a raiz do projeto esteja no sys.path ao executar diretamente
RAIZ_PROJETO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

import config
from mapa.banco import inicializar_banco, obter_conexao


def migrar_admins(caminho_json: Path = config.ADMINS_JSON, caminho_banco: Path = config.BANCO_SQLITE) -> int:
    """Importa administradores do admins.json para a tabela admins sem duplicar."""
    if not caminho_json.is_file():
        print(f"Arquivo não encontrado para migração de admins: {caminho_json}")
        return 0

    with open(caminho_json, "r", encoding="utf-8") as f:
        dados = json.load(f)

    inseridos = 0
    with obter_conexao(caminho_banco) as conexao:
        for usuario, info in dados.items():
            usuario_norm = str(usuario).strip().lower()
            cursor = conexao.execute(
                """
                INSERT OR IGNORE INTO admins (
                    usuario, nome, instituicao, email, nivel,
                    salt, hash_senha, ativo, criado_por, criado_em, atualizado_em
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    usuario_norm,
                    info.get("nome", ""),
                    info.get("instituicao", ""),
                    info.get("email", ""),
                    info.get("papel", info.get("nivel", "pesquisador")),
                    info.get("salt", ""),
                    info.get("hash", info.get("hash_senha", "")),
                    1 if info.get("ativo", True) else 0,
                    info.get("criado_por"),
                    info.get("criado_em"),
                    info.get("atualizado_em"),
                ),
            )
            inseridos += cursor.rowcount
        conexao.commit()

    return inseridos


def migrar_pontos(caminho_csv: Path = config.PONTOS_CSV, caminho_banco: Path = config.BANCO_SQLITE) -> int:
    """Importa ocorrências e postos do pontos.csv para a tabela pontos sem duplicar."""
    if not caminho_csv.is_file():
        print(f"Arquivo não encontrado para migração de pontos: {caminho_csv}")
        return 0

    inseridos = 0
    with open(caminho_csv, "r", encoding="utf-8") as f:
        leitor = csv.DictReader(f)
        with obter_conexao(caminho_banco) as conexao:
            for linha in leitor:
                try:
                    lat = float(str(linha.get("lat", "")).replace(",", "."))
                    lon = float(str(linha.get("lon", "")).replace(",", "."))
                except ValueError:
                    continue

                reg_id = str(linha.get("id", "")).strip()
                if not reg_id:
                    continue

                cursor = conexao.execute(
                    """
                    INSERT OR IGNORE INTO pontos (
                        id, tipo, local, latitude, longitude, data,
                        especie, descricao, fonte, status, criado_por
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        reg_id,
                        str(linha.get("tipo", "incidente")).strip(),
                        str(linha.get("nome", "")).strip(),
                        lat,
                        lon,
                        str(linha.get("data", "")).strip(),
                        str(linha.get("especie", "")).strip(),
                        str(linha.get("descricao", "")).strip(),
                        str(linha.get("fonte", "")).strip(),
                        str(linha.get("status", "oficial")).strip().lower() or "oficial",
                        None,
                    ),
                )
                inseridos += cursor.rowcount
            conexao.commit()

    return inseridos


def executar_migracao() -> None:
    """Executa a migração completa de admins e pontos para o SQLite."""
    inicializar_banco(config.BANCO_SQLITE)
    novos_admins = migrar_admins()
    novos_pontos = migrar_pontos()
    print(
        f"Migração concluída em {config.BANCO_SQLITE}:\n"
        f"  - Administradores importados: {novos_admins}\n"
        f"  - Pontos importados: {novos_pontos}"
    )


if __name__ == "__main__":
    executar_migracao()
