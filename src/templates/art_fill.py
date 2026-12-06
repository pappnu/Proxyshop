from collections.abc import Callable
from functools import cached_property

from photoshop.api._document import Document

from src.helpers.filling import create_filling_document
from src.templates._core import CoreTemplate


class ArtFillTemplate(CoreTemplate):
    @cached_property
    def reference_layer_name(self) -> str:
        return self.config.get_setting(
            section="ART.FILL", key="Reference.Layer", default="Art Frame"
        )

    @cached_property
    def docref(self) -> Document:
        return create_filling_document(
            self.layout.template_file,
            self.reference_layer_name,
            self.layout.art_file,
            app=self.app,
        )

    @cached_property
    def is_document_reusable(self) -> bool:
        return False

    @cached_property
    def hooks(self) -> list[Callable[[], None]]:
        hooks = super().hooks

        # Ensure that docref is accessed before manual pause step
        def hook() -> None:
            _ = self.docref

        hooks.append(hook)
        return hooks
