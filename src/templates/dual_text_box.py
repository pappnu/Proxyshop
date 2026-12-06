from collections.abc import Callable, Sequence
from functools import cached_property
from pathlib import Path
from typing import override

from photoshop.api._artlayer import ArtLayer
from photoshop.api._layerSet import LayerSet
from photoshop.api.enumerations import ElementPlacement

from src.enums.layers import LAYERS
from src.helpers.colors import rgb_black
from src.helpers.gradients import create_gradient_config_for_layer
from src.helpers.layers import get_reference_layer, getLayer, getLayerSet
from src.helpers.masks import apply_mask_to_layer_fx, create_mask_from_shapes
from src.helpers.position import ActionDirection, mirror_layer
from src.helpers.text_alignment import create_shaped_text
from src.layouts import AdventureLayout, PrepareLayout
from src.schema.colors import ColorObject, GradientConfig
from src.templates._vector import MaskAction
from src.templates.adventure import AdventureVectorMod
from src.templates.prepare import PrepareVectorMod
from src.utils.adobe import ReferenceLayer


class DualTextBoxMod(PrepareVectorMod, AdventureVectorMod):
    """Reuses the same shapes between Adventure and Prepare layouts by
    mirroring the shapes when rendering Prepare cards."""

    @cached_property
    def has_dual_text_box(self) -> bool:
        return self.is_adventure or self.is_prepare

    @cached_property
    def mirror_anchor(self) -> tuple[float, float]:
        return (self.doc_width / 2, self.doc_height / 2)

    @cached_property
    def secondary_colors(self) -> list[str] | None:
        if isinstance(self.layout, AdventureLayout):
            return self.layout.color_identity_adventure
        if isinstance(self.layout, PrepareLayout):
            return self.layout.colors_prepare

    @cached_property
    def secondary_twins_color_limit(self) -> int:
        """Color-count threshold above which secondary twins use a solid color."""
        return self.config.get_int_setting("COLORS", "Secondary.Color.Limit", 1) + 1

    # @cached_property
    # def secondary_twins_use_solid_color_for_hybrid_costs(self) -> bool:
    #     """Wether to use a solid twins color for cards with hybrid mana cost."""
    #     return self.config.get_bool_setting("COLORS", "Secondary.Hybrid.Color", True)

    @cached_property
    def secondary_twins_color_identity(self) -> str:
        if isinstance(self.layout, AdventureLayout):
            return self.layout.adventure_colors
        if isinstance(self.layout, PrepareLayout):
            return self.layout.color_identity_prepare
        return ""

    @cached_property
    def secondary_text_unsymmetric_group(self) -> LayerSet | None:
        return getLayerSet(
            LAYERS.LEFT if self.is_adventure else LAYERS.RIGHT,
            self.adventure_text_group,
        )

    @cached_property
    def secondary_pinlines_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.SECONDARY_PINLINES)

    @cached_property
    def secondary_pinlines_shape_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.SHAPE, self.secondary_pinlines_group)

    @cached_property
    def pinlines_secondary_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.SECONDARY, (self.pinlines_group, LAYERS.SHAPE))

    @cached_property
    def secondary_twins_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.SECONDARY_TWINS)

    @cached_property
    def secondary_textbox_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.SECONDARY_TEXTBOX)

    @cached_property
    def secondary_name_box_shape(self) -> ArtLayer | None:
        return getLayer(LAYERS.NAME, (self.secondary_twins_group, LAYERS.SHAPE))

    @cached_property
    def secondary_type_box_shape(self) -> ArtLayer | None:
        return getLayer(LAYERS.TYPE_LINE, (self.secondary_twins_group, LAYERS.SHAPE))

    @cached_property
    def secondary_textbox_shape(self) -> ArtLayer | None:
        return getLayer(LAYERS.SECONDARY, (self.secondary_textbox_group, LAYERS.SHAPE))

    @cached_property
    def enabled_shapes(self) -> list[ArtLayer | LayerSet | None]:
        shapes = super().enabled_shapes
        if self.is_adventure or self.is_prepare:
            return [
                *shapes,
                self.secondary_pinlines_group,
                self.pinlines_secondary_group,
                self.secondary_twins_group,
                self.secondary_textbox_group,
                self.adventure_text_group,
            ]
        return shapes

    @cached_property
    def secondary_pinlines_mask(self) -> ArtLayer | None:
        if self.mask_group:
            mask_layer = self.mask_group.artLayers.add()
            return create_mask_from_shapes(
                [
                    layer
                    for layer in (
                        self.secondary_name_box_shape,
                        self.secondary_type_box_shape,
                        self.secondary_textbox_shape,
                    )
                    if layer
                ],
                target=mask_layer,
            )
        return None

    @cached_property
    def enabled_masks(
        self,
    ) -> list[
        MaskAction
        | tuple[ArtLayer | LayerSet, ArtLayer | LayerSet]
        | ArtLayer
        | LayerSet
        | None
    ]:
        masks = super().enabled_masks
        if (
            self.has_dual_text_box
            and self.secondary_pinlines_group
            and self.secondary_pinlines_mask
        ):
            action: MaskAction = {
                "layer": self.secondary_pinlines_group,
                "mask": self.secondary_pinlines_mask,
                "funcs": (apply_mask_to_layer_fx,),
            }
            masks.append(action)
        return masks

    @cached_property
    def divider_layer(self) -> ArtLayer | LayerSet | None:
        if self.has_dual_text_box:
            return getLayer(LAYERS.DIVIDER, self.adventure_text_group)
        return super().divider_layer

    @cached_property
    def textbox_reference(self) -> ReferenceLayer | None:
        if self.has_dual_text_box:
            return get_reference_layer(
                LAYERS.TEXTBOX_REFERENCE, self.adventure_references_group
            )
        return super().textbox_reference

    @cached_property
    def text_layer_rules(self) -> ArtLayer | None:
        if self.has_dual_text_box:
            text_layer = getLayer(LAYERS.RULES_TEXT, self.adventure_text_group)
            if text_layer and self.textbox_reference:
                shaped_text = create_shaped_text(
                    text_layer,
                    (self.textbox_reference,),
                    (self.pt_reference,)
                    if self.is_adventure and self.pt_reference
                    else (),
                    duplicate_shapes=True,
                    relative_layer=text_layer,
                    placement=ElementPlacement.PlaceAfter,
                    document=self.docref,
                )
                text_layer.visible = False
                return shaped_text
            return text_layer
        return super().text_layer_rules

    @override
    def load_artwork(
        self,
        art_file: str | Path | None = None,
        art_layer: ArtLayer | None = None,
        art_reference: ReferenceLayer | None = None,
    ) -> None:
        super().load_artwork(art_file, art_layer, art_reference)

        # Mirror secondary textbox to the other side for Prepare cards
        if self.is_prepare:
            for layer in (
                self.secondary_pinlines_group,
                self.pinlines_secondary_group,
                self.secondary_twins_group,
                self.secondary_textbox_group,
            ):
                if layer:
                    mirror_layer(layer, ActionDirection.HORIZONTAL, self.mirror_anchor)

    def enable_secondary_layers(self) -> None:
        if self.secondary_pinlines_group:
            self.generate_layer(
                group=self.secondary_pinlines_group,
                colors=self.adventure_pinlines_colors,
            )
        if self.secondary_name_box_shape:
            self.generate_layer(
                group=self.secondary_name_box_shape, colors=self.adventure_name_colors
            )
        if self.secondary_type_box_shape:
            self.generate_layer(
                group=self.secondary_type_box_shape,
                colors=self.adventure_typeline_colors,
            )

    @cached_property
    def frame_layer_methods(self) -> list[Callable[[], None]]:
        funcs = super().frame_layer_methods
        if self.has_dual_text_box:
            funcs.append(self.enable_secondary_layers)
        return funcs

    # region Adventure

    @cached_property
    def adventure_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.SECONDARY)

    @cached_property
    def adventure_text_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.SECONDARY_TEXT)

    @cached_property
    def adventure_references_group(self) -> LayerSet | None:
        return getLayerSet(
            f"{LAYERS.REFERENCES} - {LAYERS.ADVENTURE if self.is_adventure else LAYERS.PREPARE}",
            self.adventure_text_group,
        )

    @cached_property
    def text_layer_name_adventure(self) -> ArtLayer | None:
        return getLayer(LAYERS.NAME, self.secondary_text_unsymmetric_group)

    @cached_property
    def text_layer_mana_adventure(self) -> ArtLayer | None:
        return getLayer(LAYERS.MANA_COST, self.secondary_text_unsymmetric_group)

    @cached_property
    def text_layer_type_adventure(self) -> ArtLayer | None:
        return getLayer(LAYERS.TYPE_LINE, self.secondary_text_unsymmetric_group)

    @cached_property
    def text_layer_rules_adventure(self) -> ArtLayer | None:
        text_layer = getLayer(LAYERS.RULES_TEXT_SECONDARY, self.adventure_text_group)
        if text_layer and self.textbox_reference_adventure:
            shaped_text = create_shaped_text(
                text_layer,
                (self.textbox_reference_adventure,),
                (self.pt_reference,)
                if not self.is_adventure and self.pt_reference
                else (),
                duplicate_shapes=True,
                relative_layer=text_layer,
                placement=ElementPlacement.PlaceAfter,
                document=self.docref,
            )
            text_layer.visible = False
            return shaped_text
        return text_layer

    @cached_property
    def divider_layer_adventure(self) -> ArtLayer | None:
        return getLayer(LAYERS.DIVIDER_SECONDARY, self.adventure_text_group)

    @cached_property
    def textbox_reference_adventure(self) -> ReferenceLayer | None:
        return get_reference_layer(
            LAYERS.TEXTBOX_REFERENCE_SECONDARY, self.adventure_references_group
        )

    @cached_property
    def adventure_name_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.NAME_SECONDARY, self.adventure_group)

    @cached_property
    def adventure_typeline_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.TYPE_LINE_SECONDARY, self.adventure_group)

    @cached_property
    def adventure_typeline_accent_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.TYPE_LINE_ACCENT_SECONDARY, self.adventure_group)

    @cached_property
    def adventure_name_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        if self.secondary_colors and self.secondary_pinlines_shape_group:
            if len(self.secondary_colors) < self.secondary_twins_color_limit:
                return create_gradient_config_for_layer(
                    self.secondary_pinlines_shape_group,
                    self.doc_width,
                    self.adventure_name_color_map,
                    self.secondary_colors,
                )
            return self.adventure_name_color_map.get(
                self.secondary_twins_color_identity, (0, 0, 0)
            )
        return super().adventure_name_colors

    @cached_property
    def adventure_typeline_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        if self.secondary_colors and self.secondary_pinlines_shape_group:
            if len(self.secondary_colors) < self.secondary_twins_color_limit:
                return create_gradient_config_for_layer(
                    self.secondary_pinlines_shape_group,
                    self.doc_width,
                    self.adventure_typeline_color_map,
                    self.secondary_colors,
                )
            return self.adventure_typeline_color_map.get(
                self.secondary_twins_color_identity, (0, 0, 0)
            )
        return super().adventure_typeline_colors

    @cached_property
    def adventure_pinlines_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        if self.secondary_colors and self.secondary_pinlines_shape_group:
            return create_gradient_config_for_layer(
                self.secondary_pinlines_shape_group,
                self.doc_width,
                self.pinlines_color_map,
                self.secondary_colors,
            )
        return self.pinlines_colors

    @cached_property
    def adventure_textbox_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        return rgb_black()

    # endregion Adventure

    # region Prepare

    @cached_property
    def text_layer_name_prepare(self) -> ArtLayer | None:
        return self.text_layer_name_adventure

    @cached_property
    def text_layer_mana_prepare(self) -> ArtLayer | None:
        return self.text_layer_mana_adventure

    @cached_property
    def text_layer_type_prepare(self) -> ArtLayer | None:
        return self.text_layer_type_adventure

    @cached_property
    def text_layer_rules_prepare(self) -> ArtLayer | None:
        return self.text_layer_rules_adventure

    @cached_property
    def divider_layer_prepare(self) -> ArtLayer | None:
        return self.divider_layer_adventure

    @cached_property
    def textbox_reference_prepare(self) -> ArtLayer | None:
        return self.textbox_reference_adventure

    @cached_property
    def prepare_group(self) -> LayerSet | None:
        return self.adventure_group

    @cached_property
    def prepare_pinlines_group(self) -> LayerSet | None:
        return self.adventure_pinlines_group

    @cached_property
    def prepare_textbox_group(self) -> LayerSet | None:
        return self.adventure_textbox_group

    @cached_property
    def prepare_name_group(self) -> LayerSet | None:
        return self.adventure_name_group

    @cached_property
    def prepare_typeline_group(self) -> LayerSet | None:
        return self.adventure_typeline_group

    @cached_property
    def prepare_name_color_map(
        self,
    ) -> dict[str, ColorObject]:
        return self.adventure_name_color_map

    @cached_property
    def prepare_typeline_color_map(
        self,
    ) -> dict[str, ColorObject]:
        return self.adventure_typeline_color_map

    @cached_property
    def prepare_typeline_accent_color_map(
        self,
    ) -> dict[str, ColorObject]:
        return self.adventure_typeline_accent_color_map

    @cached_property
    def prepare_textbox_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        return self.adventure_textbox_colors

    @cached_property
    def prepare_name_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        return self.adventure_name_colors

    @cached_property
    def prepare_typeline_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        return self.adventure_typeline_colors

    @cached_property
    def prepare_typeline_accent_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        return self.adventure_typeline_accent_colors

    @cached_property
    def prepare_textbox_masks(self) -> list[ArtLayer]:
        return self.adventure_textbox_masks

    # endregion Prepare
