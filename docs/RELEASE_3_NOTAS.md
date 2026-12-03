# SharkMaps — Notas da Release 3.0 (UFRPE)

Documento de apoio para apresentação e explicação do código da Release 3.0.

---

## 1. Funcionalidades Novas e Mapeamento de Arquivos

| Funcionalidade | Descrição resumida | Arquivos principais | Conteúdo da ementa coberto |
| :--- | :--- | :--- | :--- |
| **Banco de Dados SQLite** | Substituição do CSV e JSON por banco relacional local (`dados/sharkmaps.db`) com chaves primárias, chaves estrangeiras, backups `.db`, auditoria em tabela e script de migração idempotente. | `config.py`, `mapa/banco.py`, `mapa/repositorio.py`, `seguranca/auth.py`, `dados/migrar_para_sqlite.py` | |
| **Avaliação de Usuários** | Sistema de notas (1 a 5) e comentários opcionais por espécie na aba educativa, com cálculo de média e total, validação de entrada e remoção restrita a usuários institucionais com auditoria. | `mapa/avaliacoes.py`, `mapa/banco.py`, `interface/aba_info.py`, `interface/janela.py` | |
| **Aba de Artigos via API (OpenAlex)** | Consulta à API pública do OpenAlex (sem chave, com `mailto`, timeout e tratamento de erros) executada em `QThread` para não travar a tela, extraindo apenas metadados e reconstruindo o resumo. | `artigos/api_openalex.py`, `interface/aba_artigos.py`, `interface/janela.py`, `config.py` | |
| **Classificação por Palavras-Chave** | Classificador sem IA com dicionários em português e inglês, pesos distintos para título e resumo, descarte de artigos fora do tema e testes unitários com `unittest`. | `artigos/classificador.py`, `tests/test_classificador.py`, `config.py` | |
| **Favoritos e Cache Offline** | Armazenamento local dos artigos no SQLite sem duplicação de DOI, marcação/desmarcação de favoritos, filtro "Só favoritos" e funcionamento completo mesmo sem internet. | `artigos/repositorio_artigos.py`, `interface/aba_artigos.py` | |

---

## 2. Os 10 Trechos de Código Mais Interessantes para Explicar no Vídeo

1. **`obter_conexao` e chaves estrangeiras em `mapa/banco.py`**  
   O SQLite não ativa chaves estrangeiras por padrão, então a função `obter_conexao` executa `PRAGMA foreign_keys = ON;` em toda conexão e configura `sqlite3.Row` para acessar colunas pelo nome. Isso garante integridade referencial entre `pontos.criado_por` e `admins.usuario`.

2. **Migração idempotente em `dados/migrar_para_sqlite.py` (`migrar_admins` e `migrar_pontos`)**  
   O script lê os arquivos legados (`admins.json` e `pontos.csv`) e usa `INSERT OR IGNORE` no SQLite. Assim, se alguém rodar a migração duas vezes por engano, nenhum registro é perdido nem duplicado.

3. **Adaptação na borda em `RepositorioPontos.carregar` (`mapa/repositorio.py`)**  
   Para não precisar reescrever o gerador de mapas em Folium, o repositório lê as linhas do SQLite, converte os `sqlite3.Row` para uma lista de dicionários e monta o `DataFrame` com os nomes de colunas esperados (`nome`, `lat`, `lon`). Isso mostra na prática o isolamento entre a camada de dados e a camada de visualização.

4. **Trava geográfica e auditoria dupla em `mapa/repositorio.py` (`validar_coordenadas` e `registrar_auditoria`)**  
   Antes de salvar qualquer ocorrência, `validar_coordenadas` verifica se latitude e longitude pertencem às caixas delimitadoras do litoral de Pernambuco ou de Fernando de Noronha. Depois da operação, `registrar_auditoria` grava o evento tanto na tabela `auditoria` do SQLite quanto no arquivo `dados/auditoria.log`.

5. **Hash com salt e comparação segura em `seguranca/auth.py` (`verificar_credenciais`)**  
   As senhas nunca são salvas em texto puro na tabela `admins`: cada usuário tem um `salt` aleatório gerado com `secrets.token_hex(16)` e um hash SHA-256. Na verificação, `secrets.compare_digest` compara os hashes evitando ataques de temporização.

6. **Média agrupada e controle de permissão em `mapa/avaliacoes.py` (`obter_resumo_por_alvo` e `remover`)**  
   A consulta SQL usa `ROUND(AVG(nota), 2)` e `COUNT(*)` com `GROUP BY alvo_id` e devolve um dicionário aninhado por espécie para a interface. Já o método `remover` bloqueia visitantes e exige usuário institucional, registrando a exclusão na auditoria.

7. **Reconstrução do resumo invertido em `artigos/api_openalex.py` (`reconstruir_resumo`)**  
   A API do OpenAlex não entrega o resumo como texto corrido, mas como um índice invertido (`{"palavra": [posicoes]}`). A função percorre esse dicionário, mapeia cada posição à sua palavra e ordena as chaves numéricas para reconstruir o texto original com `join`.

8. **Tratamento de falhas de rede em `artigos/api_openalex.py` (`buscar_artigos_openalex`)**  
   Cada consulta envia o parâmetro educado `mailto` e usa `timeout`, tratando explicitamente `ConnectionError` (sem internet), `Timeout` e código HTTP `429` (limite de requisições). Se a rede cair, a função retorna os erros amigáveis sem derrubar o programa.

9. **Classificador ponderado sem IA em `artigos/classificador.py` (`classificar_artigo`)**  
   A função percorre um dicionário de palavras-chave por categoria (em português e inglês) e soma `PESO_TITULO_ARTIGO` (3.0) para ocorrências no título e `PESO_RESUMO_ARTIGO` (1.0) no resumo. Se nenhuma categoria atingir `RELEVANCIA_MINIMA_ARTIGO` (3.0), o artigo é marcado como `"fora_do_tema"` e descartado.

10. **Busca em segundo plano e cache sem duplicar DOI em `interface/aba_artigos.py` (`WorkerAtualizarOpenAlex`) e `artigos/repositorio_artigos.py` (`salvar_lote`)**  
    A classe `WorkerAtualizarOpenAlex` herda de `QThread` para executar as requisições HTTP fora da thread principal da interface, evitando que a janela congele. Ao salvar no banco, `salvar_lote` usa `INSERT OR IGNORE` com `doi UNIQUE`, mantendo o cache offline limpo para filtros e favoritos.

---

## 3. Roteiro Sugerido de Demonstração (5 Minutos)

- **0:00 – 0:45 | Abertura e Arquitetura (Tela de Boas-Vindas)**
  - Execute `python main.py`, explique rapidamente que o SharkMaps roda em camadas (`interface/`, `mapa/`, `artigos/`, `seguranca/`) e agora persiste tudo em SQLite (`dados/sharkmaps.db`).
  - Mostre o arquivo `dados/migrar_para_sqlite.py` rapidamente ou comente que ele migrou os dados antigos do CSV/JSON sem duplicar.

- **0:45 – 1:45 | Mapa Interativo e Trava Geográfica (Modo Visitante)**
  - Entre como **Visitante / Banhista** e mostre o mapa com os pontos carregados do SQLite.
  - Tente enviar um relato com coordenada fora de Pernambuco (ex.: `-23.55, -46.63`) para demonstrar a **Trava Geográfica** bloqueando o envio.
  - Envie um relato válido em Boa Viagem (ex.: `-8.12, -34.90`) e mostre que ele entra como **PENDENTE**.

- **1:45 – 2:30 | Avaliações na Aba Educativa**
  - Vá para a aba **Conscientização & Rigor Científico**.
  - Selecione uma espécie (ex.: *Tubarão-cabeça-chata*), dê uma nota de 1 a 5 com um comentário e clique em **Enviar Avaliação**.
  - Mostre a média e o total atualizados na hora e explique que ficam salvos no SQLite.

- **2:30 – 3:45 | Artigos Científicos, Classificador e Favoritos**
  - Vá para a aba **Artigos Científicos** e clique em **Atualizar da API** (mostrando que a `QThread` mantém a janela responsiva).
  - Mostre na barra de status quantos artigos foram salvos e quantos foram descartados pelo classificador por estarem fora do tema.
  - Filtre por **Categoria** e **Ano**, abra os detalhes de um artigo, marque como **⭐ Favorito** e ative o filtro **Só favoritos**.

- **3:45 – 5:00 | Modo Administrador, Curadoria, Auditoria e Testes**
  - Clique em **Acesso Restrito / Login** e entre como `admin` (`SharkUFRPE@2026`).
  - Aprove o relato pendente na aba de **Curadoria Pendente** (mostrando o backup `.db` gerado em `dados/backups/`).
  - Mostre rapidamente o botão de remover avaliação/artigo (exclusivo de usuário institucional) e encerre mostrando no terminal `python -m unittest discover -s tests -v` passando todos os testes do classificador.
