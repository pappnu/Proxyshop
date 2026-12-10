"""
* Prepare Templates
"""

from collections.abc import Callable, Sequence
from functools import cached_property

from photoshop.api._artlayer import ArtLayer
from photoshop.api._layerSet import LayerSet

import src.helpers as psd
import src.text_layers as text_classes
from src.enums.layers import LAYERS
from src.layouts import PrepareLayout
from src.schema.colors import ColorObject, GradientConfig
from src.templates._core import NormalTemplate
from src.templates._vector import VectorTemplate


class PrepareMod(NormalTemplate):
    """A modifier class which adds functionality required by Prepare cards,
    introduced in Secrets of Strixhaven.

    Adds:
        * Spell side text layers (Mana cost, name, typeline, and oracle text) and textbox reference.
    """

    @cached_property
    def is_prepare(self) -> bool:
        return isinstance(self.layout, PrepareLayout)

    # region Text Layers

    @cached_property
    def text_layer_methods(self) -> list[Callable[[], None]]:
        """Add Prepare text layers step."""
        funcs = super().text_layer_methods
        if isinstance(self.layout, PrepareLayout):
            funcs.append(self.text_layers_prepare)
        return funcs

    @cached_property
    def text_layer_name_prepare(self) -> ArtLayer | None:
        """Name for the prepare side."""
        return psd.getLayer(LAYERS.NAME_PREPARE, self.text_group)

    @cached_property
    def text_layer_mana_prepare(self) -> ArtLayer | None:
        """Mana cost for the prepare side."""
        return psd.getLayer(LAYERS.MANA_COST_PREPARE, self.text_group)

    @cached_property
    def text_layer_type_prepare(self) -> ArtLayer | None:
        """Type line for the prepare side."""
        return psd.getLayer(LAYERS.TYPE_LINE_PREPARE, self.text_group)

    @cached_property
    def text_layer_rules_prepare(self) -> ArtLayer | None:
        """Rules text for the prepare side."""
        return psd.getLayer(LAYERS.RULES_TEXT_PREPARE, self.text_group)

    @cached_property
    def divider_layer_prepare(self) -> ArtLayer | None:
        """Flavor divider for the prepare side."""
        return psd.getLayer(LAYERS.DIVIDER_PREPARE, self.text_group)

    # region Text Layers

    # region References

    @cached_property
    def textbox_reference_prepare(self) -> ArtLayer | None:
        return psd.get_reference_layer(
            LAYERS.TEXTBOX_REFERENCE_PREPARE, self.text_group
        )

    # endregion References

    # region Methods

    def text_layers_prepare(self) -> None:
        if isinstance(self.layout, PrepareLayout):
            # Add prepare text layers
            if self.text_layer_mana_prepare:
                self.text.append(
                    text_classes.FormattedTextField(
                        layer=self.text_layer_mana_prepare,
                        contents=self.layout.mana_prepare,
                    )
                )
            if self.text_layer_name_prepare:
                self.text.append(
                    text_classes.ScaledTextField(
                        layer=self.text_layer_name_prepare,
                        contents=self.layout.name_prepare,
                        reference=self.text_layer_mana_prepare,
                    )
                )
            if self.text_layer_rules_prepare:
                self.text.append(
                    text_classes.FormattedTextArea(
                        layer=self.text_layer_rules_prepare,
                        contents=self.layout.oracle_text_prepare,
                        flavor=self.layout.flavor_text_prepare,
                        centered=False,
                        reference=self.textbox_reference_prepare,
                        pt_reference=self.pt_reference if self.is_creature else None,
                    )
                )
            if self.text_layer_type_prepare:
                self.text.append(
                    text_classes.TextField(
                        layer=self.text_layer_type_prepare,
                        contents=self.layout.type_line_prepare,
                    )
                )

    # endregion Methods


class PrepareVectorMod(PrepareMod, VectorTemplate):
    """Adds Prepare frame layers and colors to vector templates."""

    @cached_property
    def prepare_name_color_map(self) -> dict[str, ColorObject]:
        """Maps color values to the Prepare name box."""
        return {
            "W": "#b3ac9c",
            "U": "#2b7ea7",
            "B": "#686766",
            "R": "#9f533b",
            "G": "#44603f",
            "Colorless": "#8d8686",
            "Gold": "#a69150",
            "Land": "#b1a6a9",
        }

    @cached_property
    def prepare_typeline_color_map(self) -> dict[str, ColorObject]:
        """Maps color values to the Prepare typeline box."""
        return {
            "W": "#817867",
            "U": "#035e7f",
            "B": "#2c2928",
            "R": "#7c3321",
            "G": "#0b351e",
            "Colorless": "#585556",
            "Gold": "#755a28",
            "Land": "#9a8982",
        }

    @cached_property
    def prepare_typeline_accent_color_map(
        self,
    ) -> dict[str, ColorObject]:
        """Maps color values to the Prepare typeline accent box."""
        return {
            "W": "#5a5247",
            "U": "#024360",
            "B": "#141113",
            "R": "#512216",
            "G": "#022210",
            "Colorless": "#484345",
            "Gold": "#4b3e25",
            "Land": "#736259",
        }

    @cached_property
    def frame_layer_methods(self) -> list[Callable[[], None]]:
        """Add Prepare frame layers step."""
        funcs = super().frame_layer_methods
        if self.is_prepare:
            funcs.append(self.enable_prepare_layers)
        return funcs

    @cached_property
    def textbox_group(self) -> LayerSet | None:
        """Use the right side of the Prepare frame as the main textbox group."""
        if self.is_prepare:
            return psd.getLayerSet(LAYERS.RIGHT, self.prepare_group)
        return super().textbox_group

    @cached_property
    def prepare_group(self) -> LayerSet | None:
        """Prepare card frame group."""
        return psd.getLayerSet(LAYERS.PREPARE)

    @cached_property
    def prepare_pinlines_group(self) -> LayerSet | None:
        """Pinlines group on the Prepare frame."""
        return psd.getLayerSet(LAYERS.PINLINES, self.prepare_group)

    @cached_property
    def prepare_textbox_group(self) -> LayerSet | None:
        """Left side of the Prepare frame, containing Prepare text."""
        return psd.getLayerSet(LAYERS.LEFT, self.prepare_group)

    @cached_property
    def prepare_name_group(self) -> LayerSet | None:
        """Plate to color for the Prepare name."""
        return psd.getLayerSet(LAYERS.NAME, self.prepare_group)

    @cached_property
    def prepare_typeline_group(self) -> LayerSet | None:
        """Plate to color for the Prepare typeline."""
        return psd.getLayerSet(LAYERS.TYPE_LINE, self.prepare_group)

    @cached_property
    def prepare_textbox_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        """Colors to use for Prepare textbox textures."""
        if isinstance(self.layout, PrepareLayout):
            return self.layout.color_identity_prepare
        return ""

    @cached_property
    def prepare_name_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        """Colors to use for the Prepare name box."""
        if isinstance(self.layout, PrepareLayout):
            return self.prepare_name_color_map.get(
                self.layout.color_identity_prepare, (0, 0, 0)
            )
        return (0, 0, 0)

    @cached_property
    def prepare_typeline_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        """Colors to use for the Prepare typeline box."""
        if isinstance(self.layout, PrepareLayout):
            return self.prepare_typeline_color_map.get(
                self.layout.color_identity_prepare, (0, 0, 0)
            )
        return (0, 0, 0)

    @cached_property
    def prepare_typeline_accent_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        """Colors to use for the Prepare typeline accent box."""
        if isinstance(self.layout, PrepareLayout):
            return self.prepare_typeline_accent_color_map.get(
                self.layout.color_identity_prepare, (0, 0, 0)
            )
        return (0, 0, 0)

    @cached_property
    def prepare_textbox_masks(self) -> list[ArtLayer]:
        """Masks to use for Prepare textbox texture blending."""
        return []

    def enable_prepare_layers(self) -> None:
        """Add and modify layers required for Prepare cards."""
        if self.prepare_pinlines_group:
            self.generate_layer(
                group=self.prepare_pinlines_group, colors=self.pinlines_colors
            )

        if self.prepare_textbox_group:
            self.generate_layer(
                group=self.prepare_textbox_group,
                colors=self.prepare_textbox_colors,
                masks=self.prepare_textbox_masks,
            )

        if self.prepare_name_group:
            self.generate_layer(
                group=self.prepare_name_group, colors=self.prepare_name_colors
            )

        if self.prepare_typeline_group:
            self.generate_layer(
                group=self.prepare_typeline_group,
                colors=self.prepare_typeline_colors,
            )
