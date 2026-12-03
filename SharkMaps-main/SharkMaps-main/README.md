# SharkMaps — Litoral de Pernambuco (Release 3.0)

Aplicação desktop em Python voltada à **educação ambiental, rigor científico e segurança costeira** no litoral de Pernambuco e no Arquipélago de Fernando de Noronha (projeto acadêmico UFRPE).

---

## Principais Funcionalidades

- **Mapa Interativo e Monitoramento (`AbaMapa`)**
  - Visualização de incidentes oficiais (CEMIT), postos de guarda-vidas (CBMPE), relatos pendentes, áreas de atenção máxima (`GeoJSON`), agrupamento (`MarkerCluster`) e mapa de calor (`HeatMap`).
  - **Trava Geográfica:** aceita apenas coordenadas dentro das caixas delimitadoras do litoral de Pernambuco e de Fernando de Noronha.
  - **Modo Visitante vs. Modo Pesquisador/Administrador:** visitantes podem enviar relatos de avistamento (status `pendente`); pesquisadores autenticados podem cadastrar registros oficiais, aprovar/excluir relatos na curadoria e exportar CSV.

- **Conscientização e Avaliação de Espécies (`AbaInfo`)**
  - Leitura de materiais educativos em Markdown sobre prevenção, fatores ambientais e fichas técnicas das espécies, além de resumo estatístico dos registros.
  - **Avaliação por Usuários:** visitantes e pesquisadores podem avaliar espécies com nota de 1 a 5 e comentário opcional, com cálculo automático de média e total de avaliações. Apenas usuários institucionais podem remover avaliações (com auditoria).

- **Artigos Científicos via OpenAlex (`AbaArtigos`)**
  - Consulta à API pública do OpenAlex (sem chave, usando parâmetro `mailto`, timeout e tratamento de erros) executada em `QThread` para não travar a interface.
  - **Classificador por Palavras-Chave (sem IA):** categoriza artigos em `ataques`, `comportamento`, `conservação` ou `papel ecológico` com pesos distintos para título e resumo, descartando resultados fora do tema.
  - **Cache Offline e Favoritos:** salva metadados no SQLite sem duplicar DOI, funciona offline e permite filtrar por categoria, ano, texto e **Só favoritos**.

- **Persistência SQLite, Segurança e Auditoria**
  - Banco relacional local em `dados/sharkmaps.db` (`admins`, `pontos`, `auditoria`, `avaliacoes`, `artigos`) com chaves primárias e estrangeiras (`PRAGMA foreign_keys = ON`).
  - Autenticação institucional com `SHA-256 + salt`, `secrets.compare_digest` e validação de domínios acadêmicos/oficiais.
  - Backups automáticos do arquivo `.db` em `dados/backups/` antes de alterações e registro de auditoria na tabela `auditoria` e em `dados/auditoria.log`.

---

## Estrutura do Projeto

```text
├── config.py                     # Constantes, caminhos, limites geográficos e temas OpenAlex
├── main.py                       # Ponto de entrada da aplicação PySide6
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
│   ├── auditoria.log             # Log textual de auditoria
│   ├── backups/                  # Backups automáticos do banco
│   └── camadas/                  # Camadas GeoJSON (áreas de perigo)
├── conteudo/                     # Materiais educativos em Markdown e imagens
├── tests/
│   └── test_classificador.py     # Testes unitários do classificador (unittest)
└── docs/
    └── RELEASE_3_NOTAS.md        # Notas da Release 3.0 e roteiro de apresentação
```

---

## Como Instalar e Executar

1. **Instalar as dependências** (Python 3.10+):
   ```powershell
   pip install -r requirements.txt
   ```

2. **(Opcional) Migrar dados legados (`pontos.csv` e `admins.json`) para SQLite:**
   ```powershell
   python dados/migrar_para_sqlite.py
   ```

3. **Executar o aplicativo:**
   ```powershell
   python main.py
   ```

4. **Executar os testes unitários:**
   ```powershell
   python -m unittest discover -s tests -v
   ```

> **Nota de apresentação:** Consulte [docs/RELEASE_3_NOTAS.md](docs/RELEASE_3_NOTAS.md) para o mapeamento completo das funcionalidades da Release 3.0, os trechos de código comentados e o roteiro de demonstração.
