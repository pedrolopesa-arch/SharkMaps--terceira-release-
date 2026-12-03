"""Classificador e filtro temático de artigos científicos por palavras-chave (sem IA)."""

from typing import Any, Dict, List, Tuple

import config

# Dicionário de palavras-chave por categoria em português e inglês
PALAVRAS_CHAVE_CATEGORIAS: Dict[str, List[str]] = {
    "ataques": [
        "shark attack",
        "shark attacks",
        "shark bite",
        "shark incident",
        "ataque de tubarão",
        "ataques de tubarão",
        "incidente com tubarão",
        "incidentes com tubarões",
        "mordida de tubarão",
        "pernambuco",
        "recife",
        "boa viagem",
        "piedade",
        "cemit",
    ],
    "comportamento": [
        "shark behavior",
        "shark behaviour",
        "carcharhinus leucas",
        "galeocerdo cuvier",
        "negaprion brevirostris",
        "bull shark",
        "tiger shark",
        "lemon shark",
        "tubarão-cabeça-chata",
        "tubarão-tigre",
        "tubarão-limão",
        "comportamento",
        "foraging",
        "telemetry",
        "habitat use",
        "movement patterns",
    ],
    "conservação": [
        "shark conservation",
        "elasmobranch conservation",
        "endangered shark",
        "threatened shark",
        "bycatch",
        "overfishing",
        "elasmobranch",
        "conservação de tubarões",
        "conservação",
        "pesca predatória",
        "ameaçado de extinção",
        "icmbio",
        "cites",
    ],
    "papel ecológico": [
        "ecological role",
        "trophic",
        "apex predator",
        "food web",
        "marine ecosystem",
        "coastal ecosystem",
        "coral reef",
        "mesopredator",
        "papel ecológico",
        "cadeia alimentar",
        "predador de topo",
        "ecossistema costeiro",
        "teia trófica",
    ],
}


def classificar_artigo(titulo: str, resumo: str = "") -> Tuple[str, float]:
    """Classifica um artigo pelo título e resumo e retorna (categoria, pontuacao).

    Palavras encontradas no título têm peso maior do que no resumo.
    Se nenhuma categoria atingir a pontuação mínima configurada, retorna 'fora_do_tema'.
    """
    titulo_norm = str(titulo or "").lower()
    resumo_norm = str(resumo or "").lower()

    melhor_categoria = "fora_do_tema"
    melhor_pontuacao = 0.0

    for categoria, palavras in PALAVRAS_CHAVE_CATEGORIAS.items():
        pontuacao = 0.0
        for palavra in palavras:
            if palavra in titulo_norm:
                pontuacao += config.PESO_TITULO_ARTIGO
            if palavra in resumo_norm:
                pontuacao += config.PESO_RESUMO_ARTIGO

        if pontuacao > melhor_pontuacao:
            melhor_pontuacao = pontuacao
            melhor_categoria = categoria

    if melhor_pontuacao < config.RELEVANCIA_MINIMA_ARTIGO:
        return "fora_do_tema", melhor_pontuacao

    return melhor_categoria, melhor_pontuacao


def filtrar_e_classificar_artigos(
    artigos: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], int]:
    """Filtra artigos fora do tema e atribui categoria e relevância aos válidos."""
    validos: List[Dict[str, Any]] = []
    descartados = 0

    for artigo in artigos:
        categoria, relevancia = classificar_artigo(
            artigo.get("titulo", ""),
            artigo.get("resumo", ""),
        )
        if categoria == "fora_do_tema":
            descartados += 1
            continue

        artigo_classificado = dict(artigo)
        artigo_classificado["categoria"] = categoria
        artigo_classificado["relevancia"] = relevancia
        validos.append(artigo_classificado)

    return validos, descartados
