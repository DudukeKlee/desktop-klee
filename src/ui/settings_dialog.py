"""Settings dialog: edit AI and pet config from a simple form.

Opened from the pet's right-click menu. Saves to the writable settings.json
and reloads config so changes take effect without a restart.
"""
from __future__ import annotations
import copy

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QTabWidget, QWidget,
    QLineEdit, QTextEdit, QSpinBox, QPushButton, QLabel,
)
from PyQt6.QtCore import Qt, pyqtSignal

from ..utils.config import load_config, save_config


class SettingsDialog(QDialog):
    """Form-based editor for AI and pet settings."""

    settings_saved = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._config = copy.deepcopy(load_config())
        self.setWindowTitle("设置")
        self.setFixedSize(440, 420)
        self.setWindowFlags(
            self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint
        )
        self._build_ui()
        self._load_values()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        tabs = QTabWidget()
        tabs.addTab(self._build_ai_tab(), "AI 配置")
        tabs.addTab(self._build_pet_tab(), "宠物行为")
        layout.addWidget(tabs)

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self._save_btn = QPushButton("保存")
        self._save_btn.clicked.connect(self._save)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self._save_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

        self._status = QLabel("")
        self._status.setStyleSheet("color: #d6597a;")
        layout.addWidget(self._status)

    def _build_ai_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)

        self._base_url = QLineEdit()
        form.addRow("Base URL", self._base_url)

        self._api_key = QLineEdit()
        self._api_key.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("API Key", self._api_key)

        self._model = QLineEdit()
        form.addRow("模型", self._model)

        self._system_prompt = QTextEdit()
        self._system_prompt.setPlaceholderText("宠物的人格设定与回复规则…")
        form.addRow("人格设定", self._system_prompt)

        return w

    def _build_pet_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)

        self._pet_name = QLineEdit()
        form.addRow("宠物名字", self._pet_name)

        self._sprite_scale = QSpinBox()
        self._sprite_scale.setRange(1, 6)
        form.addRow("显示缩放", self._sprite_scale)

        self._walk_speed = QSpinBox()
        self._walk_speed.setRange(1, 20)
        form.addRow("移动速度", self._walk_speed)

        return w

    def _load_values(self):
        ai = self._config.get("ai", {})
        self._base_url.setText(ai.get("base_url", ""))
        self._api_key.setText(ai.get("api_key", ""))
        self._model.setText(ai.get("model", ""))
        self._system_prompt.setPlainText(ai.get("system_prompt", ""))

        pet = self._config.get("pet", {})
        self._pet_name.setText(pet.get("name", ""))
        self._sprite_scale.setValue(int(pet.get("sprite_scale", 1)))
        self._walk_speed.setValue(int(pet.get("walk_speed", 2)))

    def _save(self):
        self._config.setdefault("ai", {})
        self._config["ai"]["base_url"] = self._base_url.text().strip()
        self._config["ai"]["api_key"] = self._api_key.text().strip()
        self._config["ai"]["model"] = self._model.text().strip()
        self._config["ai"]["system_prompt"] = self._system_prompt.toPlainText().strip()

        self._config.setdefault("pet", {})
        self._config["pet"]["name"] = self._pet_name.text().strip() or "宠物"
        self._config["pet"]["sprite_scale"] = self._sprite_scale.value()
        self._config["pet"]["walk_speed"] = self._walk_speed.value()

        try:
            save_config(self._config)
        except OSError as e:
            self._status.setText(f"保存失败: {e}")
            return

        self.settings_saved.emit()
        self.accept()
