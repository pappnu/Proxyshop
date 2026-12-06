from asyncio import ensure_future
from logging import getLogger
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from src._config import AppConfig, ConfigHandler
from src._loader import PluginLibrary, TemplateLibrary
from src._state import PATH
from src.cards import parse_card_info
from src.gui.qml.models.file_dialog_model import FileDialogModel, FileMode
from src.gui.qml.models.message_dialog_content_model import MessageDialogContentModel
from src.layouts import BaseLayout
from src.render.render_queue import RenderQueue
from src.render.setup import RenderOperation
from src.templates.art_fill import ArtFillTemplate

_logger = getLogger(__name__)


class FillingModel(QObject):
    def __init__(
        self,
        /,
        parent: QObject | None = None,
        *,
        file_dialog_model: FileDialogModel,
        message_dialog_model: MessageDialogContentModel,
        render_queue: RenderQueue,
        plugin_library: PluginLibrary,
        app_config: AppConfig,
        paths: type[PATH],
        objectName: str | None = None,
    ) -> None:
        super().__init__(parent, objectName=objectName)
        self._file_dialog_model = file_dialog_model
        self._message_dialog_model = message_dialog_model
        self._render_queue = render_queue
        self._app_config = app_config
        self._paths = paths
        self._template_paths: list[Path] = []
        self._template_names: list[str] = []
        self._selected_template_index = -1
        self._reference_layer_name = ""

        plugin_library.template_library_changed.add_listener(
            self._on_template_library_changed
        )
        self._update_template_files(plugin_library.template_library)

    _template_files_changed = Signal()

    @Property(list, notify=_template_files_changed)
    def template_files(self) -> list[str]:
        return self._template_names

    _selected_template_index_changed = Signal()

    @Property(int, notify=_selected_template_index_changed)
    def selected_template_index(self) -> int:  # pyright: ignore[reportRedeclaration]
        return self._selected_template_index

    @selected_template_index.setter
    def selected_template_index(self, value: int) -> None:
        if value != self._selected_template_index:
            self._selected_template_index = value
            self._selected_template_index_changed.emit()

    _reference_layer_name_changed = Signal()

    @Property(str, notify=_reference_layer_name_changed)
    def reference_layer_name(self) -> str:  # pyright: ignore[reportRedeclaration]
        return self._reference_layer_name

    @reference_layer_name.setter
    def reference_layer_name(self, value: str) -> None:
        if value != self._reference_layer_name:
            self._reference_layer_name = value
            self._reference_layer_name_changed.emit()

    @Slot()
    def create_filling_document(self) -> None:
        async def action() -> None:
            selected_files = await self._file_dialog_model.select_files(
                title="Select an image",
                file_mode=FileMode.OpenFile,
                filters=(
                    FileDialogModel.IMAGES_FILTER,
                    FileDialogModel.ALL_FILTER,
                ),
                dialog_id="filling_document_image",
            )
            if not selected_files:
                return

            template_path = self._template_paths[self._selected_template_index]
            image_path = Path(selected_files[0].toLocalFile())
            reference_layer_name = self._reference_layer_name.strip()
            try:
                config = ConfigHandler(
                    base_schema_path=self._paths.SRC_DATA_CONFIG_BASE,
                    schema_path=self._paths.SRC_DATA_CONFIG / "ArtFillTemplate.toml",
                    ini_path=self._paths.SRC_DATA_CONFIG_INI / "ArtFillTemplate.ini",
                )
                # AppConfig treats a supplied handler as the complete base config.
                for (
                    section,
                    settings,
                ) in self._app_config.base_config.setting_values.items():
                    for key, value in settings.items():
                        if not config.set_value(section, key, value):
                            raise ValueError(
                                f'Failed to copy setting "{section}.{key}" '
                                "to the ArtFillTemplate config."
                            )
                if not config.set_value(
                    "ART.FILL", "Reference.Layer", reference_layer_name
                ):
                    raise ValueError(
                        "Failed to configure reference layer name for art fill template creation."
                    )

                # Use these in-memory values without saving per-operation settings.
                config.has_config = True

                layout = BaseLayout(parse_card_info(image_path), self._app_config)
                layout.template_file = template_path

                operation = RenderOperation(
                    ArtFillTemplate,
                    layout,
                    config,
                    file_dialog=self._file_dialog_model,
                    message_dialog=self._message_dialog_model,
                )
                self._render_queue.enqueue(operation)
                _logger.info(
                    f"Queued filling document creation for <i>{image_path.name}</i>"
                )
            except Exception:
                _logger.exception(
                    f"Failed to queue a filling document render for <i>{image_path.name}</i>."
                )

        ensure_future(action())

    def _on_template_library_changed(self, template_library: TemplateLibrary) -> None:
        self._update_template_files(template_library)

    def _update_template_files(self, template_library: TemplateLibrary) -> None:
        selected_path = (
            self._template_paths[self._selected_template_index]
            if -1 < self._selected_template_index < len(self._template_paths)
            else None
        )
        template_files = template_library.get_installed_psd_files()
        self._template_paths = [template["path"] for template in template_files]
        self._template_names = [
            f"{template['path'].name} ({template['plugin_name']})"
            if template["plugin_name"]
            else template["path"].name
            for template in template_files
        ]
        if selected_path in self._template_paths:
            self._selected_template_index = self._template_paths.index(selected_path)
        else:
            self._selected_template_index = 0 if self._template_paths else -1
        self._template_files_changed.emit()
        self._selected_template_index_changed.emit()
