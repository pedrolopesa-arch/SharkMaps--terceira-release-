"""Aba de Artigos Científicos com consulta ao OpenAlex em segundo plano e cache offline."""

import html
from typing import Any, Dict, List, Optional
from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

import config
from artigos.api_openalex import buscar_artigos_openalex
from artigos.classificador import filtrar_e_classificar_artigos
from artigos.repositorio_artigos import (
    alternar_favorito_artigo,
    listar_anos_artigos,
    listar_artigos,
    remover_artigo,
    salvar_artigos_cache,
)


class WorkerAtualizarOpenAlex(QThread):
    """Thread em segundo plano para buscar artigos no OpenAlex sem congelar a interface."""

    concluido = Signal(int, int, int, list)
    falha = Signal(str)

    def run(self):
        try:
            artigos_brutos, erros = buscar_artigos_openalex()
            artigos_validos, descartados = filtrar_e_classificar_artigos(artigos_brutos)
            inseridos, ignorados = salvar_artigos_cache(artigos_validos)
            self.concluido.emit(inseridos, ignorados, descartados, erros)
        except Exception as exc:
            self.falha.emit(str(exc))


class AbaArtigos(QWidget):
    """Aba de pesquisa e leitura de metadados de artigos científicos (cache + API OpenAlex)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.usuario_atual: Optional[Dict[str, Any]] = None
        self.worker: Optional[WorkerAtualizarOpenAlex] = None
        self.artigos_atuais: List[Dict[str, Any]] = []

        layout_principal = QVBoxLayout(self)
        layout_principal.setContentsMargins(10, 10, 10, 10)
        layout_principal.setSpacing(8)

        # 1. Barra de filtros e atualização da API
        layout_principal.addLayout(self._criar_barra_filtros())

        self.lbl_status = QLabel("Exibindo artigos salvos no cache local (funciona offline).")
        self.lbl_status.setStyleSheet("color: #475569; font-size: 12px;")
        layout_principal.addWidget(self.lbl_status)

        # 2. Divisor: lista de artigos à esquerda, detalhes à direita
        splitter = QSplitter(Qt.Horizontal)
        layout_principal.addWidget(splitter)

        self.lista_artigos = QListWidget()
        self.lista_artigos.currentItemChanged.connect(self._ao_selecionar_artigo)
        splitter.addWidget(self.lista_artigos)

        painel_detalhe = QWidget()
        layout_detalhe = QVBoxLayout(painel_detalhe)
        layout_detalhe.setContentsMargins(6, 0, 0, 0)
        layout_detalhe.setSpacing(8)

        self.browser_detalhe = QTextBrowser()
        self.browser_detalhe.setOpenExternalLinks(True)
        layout_detalhe.addWidget(self.browser_detalhe)

        barra_acoes = QHBoxLayout()
        self.btn_abrir_link = QPushButton("🌐 Abrir Link no Navegador")
        self.btn_abrir_link.setEnabled(False)
        self.btn_abrir_link.clicked.connect(self._abrir_link_selecionado)
        barra_acoes.addWidget(self.btn_abrir_link)

        self.btn_favorito = QPushButton("⭐ Favoritar")
        self.btn_favorito.setObjectName("btn_secundario")
        self.btn_favorito.setEnabled(False)
        self.btn_favorito.clicked.connect(self._alternar_favorito_selecionado)
        barra_acoes.addWidget(self.btn_favorito)

        barra_acoes.addStretch()

        self.btn_remover_artigo = QPushButton("🗑️ Remover do Cache")
        self.btn_remover_artigo.setObjectName("btn_perigo")
        self.btn_remover_artigo.setVisible(False)
        self.btn_remover_artigo.clicked.connect(self._remover_artigo_selecionado)
        barra_acoes.addWidget(self.btn_remover_artigo)

        layout_detalhe.addLayout(barra_acoes)
        splitter.addWidget(painel_detalhe)
        splitter.setSizes([430, 720])

        self.recarregar_anos()
        self.atualizar_lista()

    def _criar_barra_filtros(self) -> QHBoxLayout:
        """Cria a barra superior com filtros de categoria, ano, busca textual e botão da API."""
        barra = QHBoxLayout()
        barra.setSpacing(8)

        barra.addWidget(QLabel("Categoria:"))
        self.combo_categoria = QComboBox()
        self.combo_categoria.addItem("Todas")
        for categoria in config.TEMAS_OPENALEX.keys():
            self.combo_categoria.addItem(categoria)
        self.combo_categoria.currentTextChanged.connect(self.atualizar_lista)
        barra.addWidget(self.combo_categoria)

        barra.addWidget(QLabel("Ano:"))
        self.combo_ano = QComboBox()
        self.combo_ano.addItem("Todos", None)
        self.combo_ano.currentIndexChanged.connect(self.atualizar_lista)
        barra.addWidget(self.combo_ano)

        self.input_busca = QLineEdit()
        self.input_busca.setPlaceholderText("Buscar por título, autor, periódico ou resumo...")
        self.input_busca.textChanged.connect(self.atualizar_lista)
        barra.addWidget(self.input_busca)

        self.chk_favoritos = QCheckBox("⭐ Só favoritos")
        self.chk_favoritos.toggled.connect(self.atualizar_lista)
        barra.addWidget(self.chk_favoritos)

        self.btn_atualizar_api = QPushButton("🔄 Atualizar da API")
        self.btn_atualizar_api.clicked.connect(self._iniciar_atualizacao_api)
        barra.addWidget(self.btn_atualizar_api)

        return barra

    def definir_usuario(self, usuario: Optional[Dict[str, Any]]):
        """Atualiza permissões conforme o perfil (Visitante ou Usuário Institucional)."""
        self.usuario_atual = usuario
        self.btn_remover_artigo.setVisible(usuario is not None)

    def recarregar_anos(self):
        """Atualiza o seletor de anos a partir dos registros presentes no cache."""
        ano_selecionado = self.combo_ano.currentData()
        self.combo_ano.blockSignals(True)
        self.combo_ano.clear()
        self.combo_ano.addItem("Todos", None)
        for ano in listar_anos_artigos():
            self.combo_ano.addItem(str(ano), ano)
        if ano_selecionado is not None:
            idx = self.combo_ano.findData(ano_selecionado)
            if idx >= 0:
                self.combo_ano.setCurrentIndex(idx)
        self.combo_ano.blockSignals(False)

    def atualizar_lista(self):
        """Recarrega a lista de artigos a partir do cache SQLite aplicando os filtros."""
        categoria = self.combo_categoria.currentText()
        ano = self.combo_ano.currentData()
        busca = self.input_busca.text().strip()
        apenas_favoritos = self.chk_favoritos.isChecked()

        try:
            self.artigos_atuais = listar_artigos(
                categoria=categoria,
                ano=ano,
                busca=busca,
                apenas_favoritos=apenas_favoritos,
            )
        except Exception as exc:
            self.artigos_atuais = []
            QMessageBox.critical(self, "Erro ao Carregar Artigos", f"Não foi possível ler o cache local:\n{exc}")

        self.lista_artigos.clear()
        for artigo in self.artigos_atuais:
            ano_txt = str(artigo["ano"]) if artigo.get("ano") else "s/d"
            cat_txt = artigo.get("categoria") or "geral"
            rel_txt = f"Rel. {float(artigo.get('relevancia') or 0.0):.1f}"
            fav_txt = "⭐ " if int(artigo.get("favorito") or 0) == 1 else ""
            oa_txt = "🔓 Acesso Aberto" if artigo.get("acesso_aberto") == "Sim" else "🔒 Restrito"
            texto_item = f"{fav_txt}[{cat_txt} • {ano_txt} • {rel_txt}] {artigo['titulo']}\n{oa_txt} — {artigo['periodico']}"
            item = QListWidgetItem(texto_item)
            item.setData(Qt.UserRole, artigo)
            self.lista_artigos.addItem(item)

        if self.lista_artigos.count() > 0:
            self.lista_artigos.setCurrentRow(0)
        else:
            self.btn_abrir_link.setEnabled(False)
            self.btn_favorito.setEnabled(False)
            self.btn_favorito.setText("⭐ Favoritar")
            self.browser_detalhe.setHtml(
                "<p style='color:#64748b; padding:16px;'>"
                "Nenhum artigo encontrado para os filtros selecionados.<br><br>"
                "Clique em <b>Atualizar da API</b> com conexão à internet para baixar novos metadados do OpenAlex."
                "</p>"
            )

    def _ao_selecionar_artigo(self, item_atual: Optional[QListWidgetItem], _anterior=None):
        """Exibe os metadados completos e o resumo do artigo selecionado."""
        if not item_atual:
            self.btn_abrir_link.setEnabled(False)
            self.btn_favorito.setEnabled(False)
            return

        artigo = item_atual.data(Qt.UserRole)
        if not artigo:
            return

        link = artigo.get("link") or ""
        self.btn_abrir_link.setEnabled(bool(link))
        self.btn_favorito.setEnabled(True)
        eh_favorito = int(artigo.get("favorito") or 0) == 1
        self.btn_favorito.setText("☆ Desfavoritar" if eh_favorito else "⭐ Favoritar")

        titulo = html.escape(str(artigo.get("titulo") or ""))
        autores = html.escape(str(artigo.get("autores") or "Não informados"))
        ano = html.escape(str(artigo.get("ano") or "Não informado"))
        periodico = html.escape(str(artigo.get("periodico") or "Não informado"))
        categoria = html.escape(str(artigo.get("categoria") or "Não informada"))
        doi = html.escape(str(artigo.get("doi") or "Não informado"))
        acesso_aberto = html.escape(str(artigo.get("acesso_aberto") or "Não"))
        resumo = html.escape(str(artigo.get("resumo") or "Resumo não disponível na base OpenAlex."))
        link_esc = html.escape(link)

        html_detalhe = f"""
        <div style="font-family: 'Segoe UI', Arial, sans-serif; padding: 12px; line-height: 1.5; color: #1e293b;">
            <span style="background:#e0f2fe; color:#0369a1; padding:3px 8px; border-radius:4px; font-size:11px; font-weight:bold;">
                {categoria.upper()}
            </span>
            <h2 style="color:#0a2540; margin-top:10px; margin-bottom:8px;">{titulo}</h2>
            <p style="margin:4px 0;"><b>Autores:</b> {autores}</p>
            <p style="margin:4px 0;"><b>Ano:</b> {ano} &nbsp;|&nbsp; <b>Periódico:</b> {periodico}</p>
            <p style="margin:4px 0;"><b>Acesso Aberto:</b> {acesso_aberto} &nbsp;|&nbsp; <b>DOI:</b> {doi}</p>
            <p style="margin:4px 0;"><b>Link:</b> {f'<a href="{link_esc}">{link_esc}</a>' if link_esc else 'Indisponível'}</p>
            <hr style="border:none; border-top:1px solid #cbd5e1; margin:12px 0;">
            <h3 style="color:#0077b6; margin-bottom:6px;">Resumo</h3>
            <p style="text-align:justify; color:#334155;">{resumo}</p>
        </div>
        """
        self.browser_detalhe.setHtml(html_detalhe)

    def _abrir_link_selecionado(self):
        """Abre o link do artigo selecionado no navegador padrão do sistema."""
        item = self.lista_artigos.currentItem()
        if not item:
            return
        artigo = item.data(Qt.UserRole) or {}
        link = artigo.get("link") or ""
        if link:
            QDesktopServices.openUrl(QUrl(link))

    def _alternar_favorito_selecionado(self):
        """Marca ou desmarca o artigo selecionado como favorito no banco."""
        item = self.lista_artigos.currentItem()
        if not item:
            QMessageBox.warning(self, "Aviso", "Selecione um artigo na lista.")
            return

        artigo = item.data(Qt.UserRole) or {}
        artigo_id = artigo.get("id")
        if artigo_id is None:
            return

        try:
            sucesso, _, msg = alternar_favorito_artigo(artigo_id)
            if sucesso:
                self.lbl_status.setText(f"⭐ {msg}")
                self.atualizar_lista()
                # Restaura a seleção no mesmo artigo se ele ainda estiver visível na lista
                for i in range(self.lista_artigos.count()):
                    it = self.lista_artigos.item(i)
                    if (it.data(Qt.UserRole) or {}).get("id") == artigo_id:
                        self.lista_artigos.setCurrentRow(i)
                        break
            else:
                QMessageBox.warning(self, "Aviso", msg)
        except Exception as exc:
            QMessageBox.critical(self, "Erro", f"Não foi possível atualizar o favorito:\n{exc}")

    def _iniciar_atualizacao_api(self):
        """Dispara a busca na API OpenAlex em uma QThread para não travar a tela."""
        if self.worker and self.worker.isRunning():
            return

        self.btn_atualizar_api.setEnabled(False)
        self.lbl_status.setText("⏳ Consultando API pública do OpenAlex... aguarde.")

        self.worker = WorkerAtualizarOpenAlex(self)
        self.worker.concluido.connect(self._ao_concluir_api)
        self.worker.falha.connect(self._ao_falhar_api)
        self.worker.start()

    def _ao_concluir_api(self, inseridos: int, ignorados: int, descartados: int, erros: List[str]):
        """Atualiza a interface quando a busca em segundo plano termina."""
        self.btn_atualizar_api.setEnabled(True)
        self.recarregar_anos()
        self.atualizar_lista()

        if erros and inseridos == 0:
            self.lbl_status.setText("⚠️ Não foi possível atualizar da API. Exibindo cache offline.")
            QMessageBox.warning(
                self,
                "Aviso de Conexão / API",
                "Não foi possível obter novos artigos no momento:\n\n" + "\n".join(erros[:3]),
            )
        else:
            self.lbl_status.setText(
                f"✅ Atualização concluída: {inseridos} novos artigos salvos "
                f"({ignorados} já existentes, {descartados} fora do tema descartados)."
            )
            if erros:
                QMessageBox.information(
                    self,
                    "Atualização Parcial",
                    f"{inseridos} artigos foram salvos no cache, mas ocorreram avisos:\n" + "\n".join(erros[:3]),
                )

    def _ao_falhar_api(self, mensagem_erro: str):
        """Trata falhas inesperadas da thread de busca."""
        self.btn_atualizar_api.setEnabled(True)
        self.lbl_status.setText("⚠️ Erro na atualização. Exibindo cache local.")
        QMessageBox.critical(self, "Erro na API", f"Ocorreu um erro ao buscar artigos:\n{mensagem_erro}")

    def _remover_artigo_selecionado(self):
        """Remove o artigo selecionado do cache (exclusivo para usuários institucionais)."""
        if not self.usuario_atual:
            return

        item = self.lista_artigos.currentItem()
        if not item:
            QMessageBox.warning(self, "Aviso", "Selecione um artigo na lista para remover.")
            return

        artigo = item.data(Qt.UserRole) or {}
        resposta = QMessageBox.question(
            self,
            "Confirmar Remoção",
            f"Remover do cache local o artigo:\n\n{artigo.get('titulo', '')}?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if resposta == QMessageBox.Yes:
            sucesso, msg = remover_artigo(artigo["id"], self.usuario_atual["usuario"])
            if sucesso:
                QMessageBox.information(self, "Removido", msg)
                self.recarregar_anos()
                self.atualizar_lista()
            else:
                QMessageBox.critical(self, "Erro", msg)
