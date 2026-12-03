"""Cliente da API pública OpenAlex para busca de metadados de artigos científicos."""

from typing import Any, Dict, List, Optional, Tuple
import requests

import config


def reconstruir_resumo(indice_invertido: Optional[Dict[str, List[int]]]) -> str:
    """Reconstrói o texto do resumo a partir do índice invertido retornado pelo OpenAlex."""
    if not indice_invertido or not isinstance(indice_invertido, dict):
        return ""

    posicoes: Dict[int, str] = {}
    for palavra, indices in indice_invertido.items():
        if not isinstance(indices, list):
            continue
        for pos in indices:
            posicoes[pos] = palavra

    if not posicoes:
        return ""

    return " ".join(posicoes[i] for i in sorted(posicoes.keys())).strip()


def extrair_metadados_trabalho(work: Dict[str, Any], categoria: str) -> Dict[str, Any]:
    """Extrai apenas os metadados bibliográficos de um item retornado pelo OpenAlex."""
    titulo = str(work.get("title") or "Título não informado").strip()

    # Lista de autores limitada para exibição limpa
    autores_lista = []
    for autoria in work.get("authorships") or []:
        autor_info = autoria.get("author") or {}
        nome_autor = autor_info.get("display_name")
        if nome_autor:
            autores_lista.append(str(nome_autor).strip())
    autores = ", ".join(autores_lista) if autores_lista else "Autores não informados"

    ano = work.get("publication_year")

    # Periódico / fonte de publicação
    local_primario = work.get("primary_location") or {}
    fonte = local_primario.get("source") or {}
    periodico = str(fonte.get("display_name") or "Periódico não informado").strip()

    # DOI normalizado (None quando ausente para permitir múltiplos nulos no SQLite UNIQUE)
    doi_bruto = work.get("doi")
    doi = str(doi_bruto).strip() if doi_bruto else None

    # Link de acesso prioritário (DOI > página de destino > OpenAlex ID)
    acesso_oa = work.get("open_access") or {}
    link = (
        doi
        or acesso_oa.get("oa_url")
        or local_primario.get("landing_page_url")
        or work.get("id")
        or ""
    )

    resumo = reconstruir_resumo(work.get("abstract_inverted_index"))
    acesso_aberto = "Sim" if acesso_oa.get("is_oa") else "Não"

    return {
        "titulo": titulo,
        "autores": autores,
        "ano": int(ano) if isinstance(ano, int) else None,
        "periodico": periodico,
        "doi": doi,
        "link": str(link).strip(),
        "resumo": resumo,
        "categoria": categoria,
        "acesso_aberto": acesso_aberto,
        "relevancia": 0.0,
        "favorito": 0,
    }


def buscar_artigos_openalex(
    temas: Optional[Dict[str, List[str]]] = None,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Consulta a API do OpenAlex para os temas configurados e retorna (artigos, erros)."""
    mapa_temas = temas or config.TEMAS_OPENALEX
    artigos_coletados: List[Dict[str, Any]] = []
    dois_vistos = set()
    erros: List[str] = []

    cabecalhos = {
        "User-Agent": f"SharkMaps-UFRPE/3.0 (mailto:{config.OPENALEX_EMAIL})"
    }

    for categoria, termos_busca in mapa_temas.items():
        for termo in termos_busca:
            parametros = {
                "search": termo,
                "per-page": config.OPENALEX_POR_PAGINA,
                "mailto": config.OPENALEX_EMAIL,
            }

            try:
                resposta = requests.get(
                    config.OPENALEX_URL,
                    params=parametros,
                    headers=cabecalhos,
                    timeout=config.OPENALEX_TIMEOUT,
                )

                if resposta.status_code == 429:
                    erros.append(
                        f"Limite de requisições atingido no OpenAlex ao buscar '{termo}'. Tente novamente em instantes."
                    )
                    continue

                if resposta.status_code != 200:
                    erros.append(
                        f"Erro HTTP {resposta.status_code} ao consultar OpenAlex para '{termo}'."
                    )
                    continue

                dados_json = resposta.json()
                resultados = dados_json.get("results") or []
                if not resultados:
                    continue

                for work in resultados:
                    artigo = extrair_metadados_trabalho(work, categoria=categoria)
                    doi = artigo.get("doi")
                    if doi:
                        if doi in dois_vistos:
                            continue
                        dois_vistos.add(doi)
                    artigos_coletados.append(artigo)

            except requests.exceptions.Timeout:
                erros.append(f"Tempo esgotado ao consultar OpenAlex para '{termo}'.")
            except requests.exceptions.ConnectionError:
                erros.append(
                    "Sem conexão com a internet ou falha ao acessar a API do OpenAlex."
                )
                return artigos_coletados, erros
            except ValueError:
                erros.append(f"Resposta inválida (JSON) recebida do OpenAlex para '{termo}'.")
            except requests.exceptions.RequestException as exc:
                erros.append(f"Erro na requisição ao OpenAlex ({termo}): {exc}")

    return artigos_coletados, erros
