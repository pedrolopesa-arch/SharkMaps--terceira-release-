# SharkMaps — Litoral de Pernambuco (Release 3.0)

Aplicação desktop em Python voltada à **educação ambiental, rigor científico e segurança costeira** no litoral de Pernambuco e no Arquipélago de Fernando de Noronha (projeto acadêmico UFRPE).

---

## Visão Geral e Stack Tecnológica

- **Linguagem:** Python 3.10+
- **Interface Gráfica:** PySide6 (`QMainWindow`, `QTabWidget`, `QWebEngineView`, `QThread`, `QTextBrowser`)
- **Mapas Interativos:** Folium (`MarkerCluster`, `HeatMap`, camadas `GeoJSON`)
- **Manipulação de Dados:** `pandas` e `sqlite3` (biblioteca padrão)
- **Requisições HTTP:** `requests` (integração com a API pública do OpenAlex)
- **Segurança:** `hashlib` (SHA-256 + salt) e `secrets` (`token_hex`, `compare_digest`)
- **Testes:** `unittest` (biblioteca padrão)

---

## Principais Funcionalidades

### 1. Mapa Interativo e Monitoramento (`AbaMapa`)
- Visualização de **incidentes oficiais (CEMIT)**, **postos de guarda-vidas (CBMPE)**, **relatos pendentes** (para curadoria), **áreas de atenção máxima** (`GeoJSON`), agrupamento de marcadores (`MarkerCluster`) e **mapa de calor** (`HeatMap`).
- **Painel fixo de Emergência Aquática (SOS):** exibe os telefones 193 (Bombeiros) e 192 (SAMU) e orientações básicas de primeiros socorros.
- **Trava Geográfica:** aceita apenas coordenadas dentro das caixas delimitadoras do **litoral de Pernambuco** (`lat` -8.95 a -7.50, `lon` -35.25 a -34.75) e de **Fernando de Noronha** (`lat` -3.95 a -3.75, `lon` -32.55 a -32.35).
- **Trava de Duplicidade:** impede o cadastro de registros repetidos na mesma data e local aproximado.
- **Perfis de Acesso:**
  - **Visitante / Banhista:** visualiza pontos oficiais e pode enviar relatos de avistamento (salvos com status `pendente`).
  - **Pesquisador / Administrador:** cadastra ocorrências oficiais, aprova ou exclui relatos pendentes na curadoria, visualiza pendentes no mapa e exporta a base para CSV com registro de auditoria.
  - **Super-Administrador:** gerencia o credenciamento de novos pesquisadores (com validação de e-mail institucional) e ativa/desativa acessos.

### 2. Conscientização e Avaliação de Espécies (`AbaInfo`)
- Exibição de materiais educativos em Markdown (`especies.md`, `fatores_ambientais.md`, `prevencao.md`) com imagens ilustrativas e um painel de **Resumo Científico dos Registros** (contadores de incidentes, postos de guarda-vidas, oficiais, pendentes e distribuição por espécie).
- **Avaliação de Usuários por Espécie:**
  - Visitantes e pesquisadores podem avaliar as espécies catalogadas (*Tubarão-cabeça-chata*, *Tubarão-tigre*, *Tubarão-lixa*, *Tubarão-bico-fino* e *Tubarão-limão*) com nota de **1 a 5** e comentário opcional (até 300 caracteres).
  - Exibe automaticamente a **média** e o **total de avaliações** de cada espécie, além da lista de comentários registrados.
  - Apenas usuários institucionais autenticados podem remover avaliações, gerando registro na auditoria.

### 3. Artigos Científicos via OpenAlex, Classificação e Favoritos (`AbaArtigos`)
- **Busca na API Pública do OpenAlex (`https://api.openalex.org/works`):**
  - Sem chave de API, utilizando `requests`, `timeout`, cabeçalho/parâmetro `mailto` e tratamento de erros (sem internet, tempo esgotado, HTTP 429 e resposta inválida).
  - Executada em `QThread` (`WorkerAtualizarOpenAlex`) para manter a interface responsiva.
  - Extrai apenas metadados bibliográficos (título, autores, ano, periódico, DOI, link, resumo reconstruído a partir do índice invertido e indicação de acesso aberto), sem baixar ou hospedar PDFs.
- **Classificador por Palavras-Chave (sem IA):**
  - Classifica os artigos em 4 categorias (**ataques**, **comportamento**, **conservação** e **papel ecológico**) usando dicionários de termos em português e inglês.
  - Aplica pesos distintos para título (`3.0`) e resumo (`1.0`), descartando artigos fora do tema com pontuação abaixo de `3.0`.
- **Cache Offline e Favoritos:**
  - Salva os artigos válidos no SQLite sem duplicar o mesmo DOI.
  - Funciona normalmente sem internet exibindo os artigos já salvos no cache.
  - Permite filtrar por **categoria**, **ano**, **busca textual** e **⭐ Só favoritos**, além de marcar/desmarcar favoritos e abrir o link original no navegador.
  - Apenas usuários institucionais podem remover artigos do cache (com auditoria).

### 4. Banco de Dados SQLite, Segurança e Auditoria
- Banco relacional local em `dados/sharkmaps.db` com `PRAGMA foreign_keys = ON` e 5 tabelas:
  - `admins`: usuários institucionais, nível (`superadmin` / `pesquisador`), `salt`, `hash_senha` e status `ativo`.
  - `pontos`: ocorrências e postos georreferenciados com chave estrangeira `criado_por` referenciando `admins(usuario)`.
  - `auditoria`: histórico de operações (`ADICIONAR`, `RELATO_PENDENTE`, `APROVAR`, `EXCLUIR`, `EDITAR`, `EXPORTAR_CSV`, `REMOVER_AVALIACAO`, `REMOVER_ARTIGO`).
  - `avaliacoes`: notas (1 a 5) e comentários por espécie.
  - `artigos`: cache local de metadados científicos com `doi UNIQUE`, `relevancia` e `favorito`.
- **Backups Automáticos:** antes de alterações na tabela `pontos`, gera uma cópia do banco `.db` em `dados/backups/`.
- **Auditoria Dupla:** grava tanto na tabela `auditoria` do SQLite quanto no arquivo `dados/auditoria.log`.
- **Autenticação Segura:** senhas armazenadas com `SHA-256 + salt` aleatório (`secrets.token_hex(16)`), verificação com `secrets.compare_digest` e restrição de domínios institucionais (`@ufrpe.br`, `@ufpe.br`, `@upe.br`, `@pe.gov.br`, `@cemit.pe.gov.br`, `@bombeiros.pe.gov.br`, `@ibama.gov.br`, `@icmbio.gov.br`, `@gov.br`).

---

## Estrutura do Projeto

```text
├── config.py                     # Constantes, caminhos, limites geográficos, temas OpenAlex e pesos
├── main.py                       # Ponto de entrada da aplicação PySide6 (com --disable-gpu no WebEngine)
├── requirements.txt              # Dependências externas (PySide6, folium, pandas, requests)
├── interface/
│   ├── boas_vindas.py            # Tela inicial e diálogo de login institucional
│   ├── janela.py                 # Janela principal com abas e controle de sessão
│   ├── aba_mapa.py               # Mapa interativo, filtros, relatos e curadoria
│   ├── aba_info.py               # Conteúdo educativo, resumo e avaliações de espécies
│   ├── aba_artigos.py            # Busca OpenAlex em QThread, filtros, cache e favoritos
│   └── estilos.py                # Tema visual oceânico (QSS)
├── mapa/
│   ├── banco.py                  # Conexão SQLite e criação das tabelas
│   ├── repositorio.py            # Repositório de pontos, trava geográfica, backups e auditoria
│   ├── avaliacoes.py             # Repositório de avaliações das espécies
│   └── gerador.py                # Geração do mapa interativo com Folium
├── artigos/
│   ├── api_openalex.py           # Cliente OpenAlex e reconstrução de resumo invertido
│   ├── classificador.py          # Classificador por palavras-chave (sem IA)
│   └── repositorio_artigos.py    # Cache SQLite, filtros e favoritos de artigos
├── seguranca/
│   └── auth.py                   # Autenticação institucional em SQLite (SHA-256 + salt)
├── dados/
│   ├── migrar_para_sqlite.py     # Script idempotente de migração de CSV/JSON para SQLite
│   ├── sharkmaps.db              # Banco de dados SQLite
│   ├── pontos.csv                # Base legada em CSV (usada na migração inicial)
│   ├── admins.json               # Base legada em JSON (usada na migração inicial)
│   ├── auditoria.log             # Log textual de auditoria
│   ├── backups/                  # Backups automáticos do banco
│   └── camadas/                  # Camadas GeoJSON (areas_perigo.geojson)
├── conteudo/                     # Materiais educativos em Markdown e imagens
└── tests/
    └── test_classificador.py     # Testes unitários do classificador (unittest)
```

---

## Como Instalar e Executar

1. **Instalar as dependências** (Python 3.10+):
   ```powershell
   pip install -r requirements.txt
   ```

2. **(Opcional) Importar dados legados (`pontos.csv` e `admins.json`) para o SQLite:**
   ```powershell
   python dados/migrar_para_sqlite.py
   ```
   > O script é idempotente (`INSERT OR IGNORE`): pode ser executado mais de uma vez sem duplicar registros.

3. **Executar o aplicativo:**
   ```powershell
   python main.py
   ```
   > O programa define `QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu` por padrão para garantir compatibilidade com GPUs integradas no Windows.

4. **Executar os testes unitários:**
   ```powershell
   python -m unittest discover -s tests -v
   ```

---

## Resumo da Arquitetura e Fluxo de Dados (Release 3.0)

- **Separação em camadas:** os módulos da pasta `interface/` não executam SQL diretamente; toda leitura e gravação passa pelos repositórios (`mapa/repositorio.py`, `mapa/avaliacoes.py`, `artigos/repositorio_artigos.py` e `seguranca/auth.py`), que utilizam `mapa/banco.py`.
- **Compatibilidade com o gerador de mapas:** `RepositorioPontos.carregar` lê os registros do SQLite e os converte na borda para `pandas.DataFrame` com as colunas esperadas por `mapa/gerador.py`.
- **Reconstrução do resumo do OpenAlex:** `reconstruir_resumo` transforma o dicionário `abstract_inverted_index` (onde cada palavra aponta para suas posições) em texto contínuo ordenado pelos índices.
- **Processamento assíncrono na UI:** `WorkerAtualizarOpenAlex` (`QThread`) executa a coleta da API, a classificação por palavras-chave e a gravação no cache em segundo plano, emitindo sinais ao concluir ou falhar.
