from collections.abc import Callable, Sequence
from functools import cached_property
from itertools import pairwise

from photoshop.api._artlayer import ArtLayer
from photoshop.api._layerSet import LayerSet
from photoshop.api.enumerations import ElementPlacement

from src.enums.layers import LAYERS
from src.helpers.bounds import (
    get_bounds_no_effects,
    get_group_dimensions,
    get_layer_dimensions,
    get_layer_height,
)
from src.helpers.colors import get_pinline_gradient
from src.helpers.effects import set_fill_opacity
from src.helpers.layers import duplicate_group, getLayer, getLayerSet
from src.helpers.position import align, spread_layers_over_reference
from src.helpers.shapes import create_shape_layer
from src.helpers.text import scale_text_layers_to_height
from src.layouts import StationLayout
from src.schema.colors import ColorObject, GradientConfig, borderless_name_box_color_map
from src.templates._core import BaseTemplate
from src.templates._vector import VectorTemplate
from src.text_layers import FormattedTextField


class StationMod(BaseTemplate):
    """
    A template modifier for Station cards introduced in Edge of Eternities.

    Adds:
        * Station requirement, ability and P/T texts and shapes.
    """

    # region Checks

    @cached_property
    def is_station(self) -> bool:
        """Checks if this card uses Station layout"""
        return isinstance(self.layout, StationLayout)

    @cached_property
    def is_centered(self) -> bool:
        if self.is_station:
            return False
        return super().is_centered

    # endregion Checks

    # region Options

    @cached_property
    def rules_text_gap(self) -> int | float:
        return 64

    # endregion Options

    # region Groups

    @cached_property
    def station_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.STATION)

    @cached_property
    def station_level_base_group(self) -> LayerSet | None:
        return getLayerSet(LAYERS.LEVEL, self.station_group)

    @cached_property
    def station_level_groups(self) -> list[LayerSet]:
        groups: list[LayerSet] = []
        if self.station_level_base_group:
            if isinstance(self.layout, StationLayout):
                for i in range(len(self.layout.stations) - 1):
                    groups.append(
                        duplicate_group(
                            self.station_level_base_group,
                            f"{self.station_level_base_group.name} {i}",
                        )
                    )
            groups.append(self.station_level_base_group)
        return groups

    @cached_property
    def station_requirement_groups(self) -> list[LayerSet]:
        groups: list[LayerSet] = []
        for level_group in self.station_level_groups:
            if group := getLayerSet(LAYERS.REQUIREMENT, level_group):
                groups.append(group)
        return groups

    @cached_property
    def station_pt_groups(self) -> list[LayerSet]:
        groups: list[LayerSet] = []
        for level_group in self.station_level_groups:
            if group := getLayerSet(LAYERS.PT_BOX, level_group):
                groups.append(group)
        return groups

    # endregion Groups

    # region Text layers

    @cached_property
    def station_requirement_text_layers(self) -> list[ArtLayer]:
        layers: list[ArtLayer] = []
        for requirement_group in self.station_requirement_groups:
            if layer := getLayer(LAYERS.TEXT, requirement_group):
                layers.append(layer)
        return layers

    @cached_property
    def station_level_text_layers(self) -> list[ArtLayer]:
        layers: list[ArtLayer] = []
        if isinstance(self.layout, StationLayout):
            for details, level_group in zip(
                self.layout.stations, self.station_level_groups
            ):
                if layer := getLayer(
                    LAYERS.RULES_TEXT_CREATURE
                    if "pt" in details
                    else LAYERS.RULES_TEXT,
                    level_group,
                ):
                    layers.append(layer)
        return layers

    @cached_property
    def station_pt_text_layers(self) -> list[ArtLayer]:
        layers: list[ArtLayer] = []
        for pt_group in self.station_pt_groups:
            if layer := getLayer(LAYERS.TEXT, pt_group):
                layers.append(layer)
        return layers

    # endregion Text layers

    # region Mixin methods

    @cached_property
    def text_layer_methods(self) -> list[Callable[[], None]]:
        """Add Station text layers."""
        funcs = super().text_layer_methods
        if self.is_station:
            funcs.append(self.text_layers_station)
        return funcs

    @cached_property
    def frame_layer_methods(self) -> list[Callable[[], None]]:
        """Add Station frame layers."""
        funcs = super().frame_layer_methods
        if self.is_station:
            funcs.append(self.frame_layers_station)
        return funcs

    @cached_property
    def post_text_methods(self) -> list[Callable[[], None]]:
        """Position Station abilities."""
        funcs = super().post_text_methods
        if self.is_station:
            funcs.append(self.layer_positioning_station)
        return funcs

    # endregion Mixin methods

    # region Text layer methods

    def text_layers_station(self) -> None:
        """Add and modify text layers relating to Station cards."""
        if isinstance(self.layout, StationLayout):
            for details, ability, requirement, pt in zip(
                self.layout.stations,
                self.station_level_text_layers,
                self.station_requirement_text_layers,
                self.station_pt_text_layers,
            ):
                self.text.append(
                    FormattedTextField(layer=ability, contents=details["ability"])
                )
                requirement.textItem.contents = details["requirement"]
                if "pt" in details:
                    pt.textItem.contents = (
                        f"{details['pt']['power']}/{details['pt']['toughness']}"
                    )

    # endregion Text layer methods

    # region Frame layer methods

    def frame_layers_station(self) -> None:
        """Enable frame layers required by Station cards."""
        if self.station_group:
            self.station_group.visible = True

        if isinstance(self.layout, StationLayout):
            for details, group in zip(self.layout.stations, self.station_pt_groups):
                if "pt" in details:
                    group.visible = True

    # endregion Frame layer methods

    # region Positioning methods

    def align_center_ys(self, group: LayerSet, ref: ArtLayer) -> None:
        dims = get_group_dimensions(group)
        dims_ref = get_layer_dimensions(ref)
        group.translate(0, dims_ref["center_y"] - dims["center_y"])

    def layer_positioning_station(self) -> None:
        """Positions and sizes Station ability layers."""
        if (
            isinstance(self.layout, StationLayout)
            and self.textbox_reference
            and self.text_layer_rules
        ):
            spacing = self.app.scale_by_dpi(self.rules_text_gap)
            spaces = len(self.layout.stations) + 1
            ref_height = self.textbox_reference.dims["height"]
            spacing_total = spaces * spacing + spacing
            total_height = ref_height - spacing_total

            ability_layers = [self.text_layer_rules, *self.station_level_text_layers]

            min_layer_height = get_layer_height(self.station_requirement_groups[0])

            # Resize text items till they fit in the available space
            scale_text_layers_to_height(
                text_layers=ability_layers,
                ref_height=total_height,
                min_height=min_layer_height,
            )

            # Get the exact gap between each layer left over
            layer_heights = sum(
                [max(get_layer_height(lyr), min_layer_height) for lyr in ability_layers]
            )
            gap = (ref_height - layer_heights) * (spacing / spacing_total)
            inside_gap = (ref_height - layer_heights) * (spacing / spacing_total)

            # Space lines evenly apart
            spread_layers_over_reference(
                layers=ability_layers,
                ref=self.textbox_reference,
                gap=gap,
                inside_gap=inside_gap,
                min_height=min_layer_height,
            )

            # Shift requirement and pt elements
            for details, level_text, requirement, pt in zip(
                self.layout.stations,
                self.station_level_text_layers,
                self.station_requirement_groups,
                self.station_pt_groups,
            ):
                self.align_center_ys(requirement, level_text)
                if "pt" in details:
                    self.align_center_ys(pt, level_text)

    # endregion Positioning methods


class StationVectorMod(VectorTemplate, StationMod):
    """
    A vector template modifier for Station cards introduced in Edge of Eternities.

    Adds on top of StationMod:
        * Coloring of station requirement and PT pinlines.
        * Generation of colored textbox backgrounds for the Station levels.
    """

    @cached_property
    def station_textbox_color_opacity_bounds(self) -> tuple[float, float]:
        return (70, 100)

    @cached_property
    def station_badge_pinline_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        return self.pt_colors

    @cached_property
    def station_textbox_color_map(self) -> dict[str, ColorObject]:
        return {
            **borderless_name_box_color_map,
            "Gold": "#856c0b",
            "Artifact": "#475253",
        }

    @cached_property
    def station_textbox_colors(
        self,
    ) -> ColorObject | Sequence[ColorObject] | Sequence[GradientConfig]:
        return get_pinline_gradient(
            self.identity
            if 1 < len(self.identity) < self.color_limit
            else self.pinlines,
            color_map=self.station_textbox_color_map,
        )

    def get_station_pt_pinlines_layer(
        self, layer: LayerSet
    ) -> ArtLayer | LayerSet | None:
        """Getter for the pinlines of a Station PT group."""
        return getLayer(LAYERS.PINLINES, layer)

    def get_station_requirement_pinlines_layer(
        self, layer: LayerSet
    ) -> ArtLayer | LayerSet | None:
        """Getter for the pinlines of a Station requirement group."""
        return self.get_station_pt_pinlines_layer(layer)

    def generate_station_textbox_layers(
        self,
        textbox_reference: ArtLayer | LayerSet,
        text_layers: Sequence[ArtLayer | LayerSet],
    ) -> list[ArtLayer]:
        """Create textbox shapes evenly spaced around each text layer."""
        if not text_layers:
            return []

        left, top, right, bottom = get_bounds_no_effects(textbox_reference)
        bounds = [layer.bounds for layer in text_layers]
        vertical_edges = [top]
        vertical_edges.extend(
            (upper[3] + lower[1]) / 2 for upper, lower in pairwise(bounds)
        )
        vertical_edges.append(bottom)

        shapes: list[ArtLayer] = []
        for index, _ in enumerate(text_layers):
            shape = create_shape_layer(
                (
                    {"x": left, "y": vertical_edges[index]},
                    {"x": right, "y": vertical_edges[index]},
                    {"x": right, "y": vertical_edges[index + 1]},
                    {"x": left, "y": vertical_edges[index + 1]},
                ),
                name=f"Station {index}",
                relative_layer=textbox_reference,
                placement=ElementPlacement.PlaceBefore,
            )
            shapes.append(shape)

        return shapes

    def layer_positioning_station(self) -> None:
        super().layer_positioning_station()

        if (
            self.textbox_shape
            and self.text_layer_rules
            and (
                textboxes := self.generate_station_textbox_layers(
                    self.textbox_shape,
                    [self.text_layer_rules, *self.station_level_text_layers],
                )
            )
        ):
            multiplier = (
                self.station_textbox_color_opacity_bounds[1]
                - self.station_textbox_color_opacity_bounds[0]
            ) / max(1, len(textboxes) - 2)
            for index, textbox in enumerate(textboxes[1:]):
                if color_layer := self.generate_layer(
                    group=textbox,
                    colors=self.station_textbox_colors,
                ):
                    set_fill_opacity(
                        self.station_textbox_color_opacity_bounds[0]
                        + index * multiplier,
                        color_layer,
                    )

            self.textbox_shape.visible = False

            station_rules_text_layers = [
                self.text_layer_rules,
                *self.station_level_text_layers,
            ]
            for text_layer, textbox in zip(
                station_rules_text_layers,
                textboxes,
            ):
                align("center_y", text_layer, textbox)

            for requirement_group, pt_group, textbox in zip(
                self.station_requirement_groups, self.station_pt_groups, textboxes[1:]
            ):
                align("center_y", requirement_group, textbox)
                if pt_group.visible:
                    align("center_y", pt_group, textbox)

        for layer in self.station_pt_groups:
            if target := self.get_station_pt_pinlines_layer(layer):
                self.generate_layer(target, self.station_badge_pinline_colors)
        for layer in self.station_requirement_groups:
            if target := self.get_station_requirement_pinlines_layer(layer):
                self.generate_layer(target, self.station_badge_pinline_colors)
