from collections.abc import Sequence
from math import fabs
from typing import Unpack

from photoshop.api._artlayer import ArtLayer
from photoshop.api._document import Document
from photoshop.api._layerSet import LayerSet
from photoshop.api._selection import Selection
from photoshop.api.enumerations import ElementPlacement

from src import APP
from src.helpers.bounds import get_layer_height
from src.helpers.position import check_reference_overlap, spread_layers_over_reference
from src.helpers.shapes import create_shape_layer, unite_and_exclude_shapes
from src.helpers.text import (
    get_font_size,
    get_text_click_point,
    set_text_size_and_leading,
)
from src.utils.adobe import ReferenceLayer
from src.utils.uxp.shape import ShapeOperation, merge_shapes
from src.utils.uxp.text import (
    CreateTextLayerWithPathOptions,
    create_text_layer_with_path,
)


def clear_reference_vertical_multi(
    text_layers: list[ArtLayer],
    ref: ReferenceLayer,
    loyalty_ref: ReferenceLayer,
    space: float,
    uniform_gap: bool = False,
    font_size: float | None = None,
    step: float = 0.2,
    docsel: Selection | None = None,
    bottom_ref: ReferenceLayer | None = None,
) -> None:
    """Shift or resize multiple text layers to prevent vertical collision with a reference area.

    Note:
        Used on Planeswalker cards to allow multiple text abilities to clear the loyalty box.

    Args:
        text_layers: Ability text layers to nudge or resize.
        ref: Reference area ability text layers must fit inside.
        loyalty_ref: Reference area that covers the loyalty box.
        space: Minimum space between planeswalker abilities.
        uniform_gap: Whether the gap between abilities should be the same between each ability.
        font_size: The current font size of the text layers, if known. Otherwise, calculate automatically.
        step: The amount of font size and leading to step down each iteration.
        docsel: Selection object, pull from document if not provided (improves performance).
        bottom_ref: Reference layer used to check text overflow at bottom.
    """
    # Return if adjustments weren't provided
    if not loyalty_ref:
        return

    # Establish fresh data
    if font_size is None:
        font_size = get_font_size(text_layers[0])
    layers = text_layers.copy()
    movable = len(layers) - 1

    # Calculate inside gap
    total_space = ref.dims["height"] - sum(
        [get_layer_height(layer) for layer in text_layers]
    )
    if not uniform_gap:
        inside_gap = (
            (total_space - space) - (ref.bounds[3] - layers[-1].bounds[1])
        ) / movable
    else:
        inside_gap = total_space / (len(layers) + 1)
    leftover = (inside_gap - space) * movable

    # Does the bottom layer overlap with the loyalty box?
    delta = check_reference_overlap(layer=layers[-1], ref=loyalty_ref, docsel=docsel)
    if delta >= 0:
        return

    outer_gap = space if not uniform_gap else 0

    if APP.instance.supports_uxp_scripts and bottom_ref:
        keep_adjusting: bool = True
        ref_right = ref.bounds[2]
        bottom_ref_bounds = bottom_ref.bounds
        bottom_layer = text_layers[-1]
        bottom_layer_top = bottom_layer.bounds[1]
        bottom_layer_contents = bottom_layer.textItem.contents
        x, _ = get_text_click_point(bottom_layer)
        min_inside_gap = outer_gap

        while keep_adjusting:
            # Avoid overlapping the loyalty box using a shaped text layer
            bottom_layer = text_layers[-1]
            # TODO Get the "actual" transform x and y, which are visible in Photoshop UI,
            # in order to precisely align the shaped text layer with the others. The current
            # implementation uses text click point which seems to precisely match the x value
            # but not the y value. Bounds and boundsNoEffects don't give the transform values
            # and as such can't be used here.
            base_shape = create_shape_layer(
                (
                    {"x": x, "y": bottom_layer_top},
                    {"x": ref_right, "y": bottom_layer_top},
                    {"x": ref_right, "y": bottom_ref_bounds[3] + 500},
                    {"x": x, "y": bottom_ref_bounds[3] + 500},
                ),
                relative_layer=bottom_layer,
                placement=ElementPlacement.PlaceBefore,
            )
            loyalty_box_cutout = loyalty_ref.duplicate(
                base_shape, ElementPlacement.PlaceBefore
            )
            merged_shape = merge_shapes(
                loyalty_box_cutout, base_shape, operation=ShapeOperation.SubtractFront
            )
            shaped_text = create_text_layer_with_path(
                reference_path=merged_shape,
                reference_text=bottom_layer,
                size=font_size,
                leading=font_size,
            )
            shaped_text.textItem.contents = bottom_layer_contents
            bottom_layer.visible = False
            text_layers[-1] = shaped_text

            inside_gap = spread_layers_over_reference(
                layers=text_layers,
                ref=ref,
                gap=outer_gap,
                outside_matching=True,
            )

            if keep_adjusting := inside_gap < min_inside_gap or (
                text_layers[-1].bounds[3] >= bottom_ref_bounds[1]
            ):
                font_size -= step
                for lyr in text_layers:
                    set_text_size_and_leading(
                        layer=lyr, size=font_size, leading=font_size
                    )

                spread_layers_over_reference(
                    layers=text_layers,
                    ref=ref,
                    gap=outer_gap,
                    outside_matching=True,
                )
            else:
                # Ensure uniform gaps between pinlines and all text layers
                spread_layers_over_reference(
                    layers=text_layers,
                    ref=ref,
                    outside_matching=True,
                )
    else:
        # Calculate the total distance needing to be covered
        total_move = 0
        layers.pop(0)
        for n, lyr in enumerate(layers):
            total_move += fabs(delta) * ((len(layers) - n) / len(layers))

        # Text layers can just be shifted upwards
        if total_move < leftover:
            layers.reverse()
            for n, lyr in enumerate(layers):
                move_y = delta * ((len(layers) - n) / len(layers))
                lyr.translate(0, move_y)
            return

        # Layer gap would be too small, need to resize text then shift upward
        font_size -= step
        for lyr in text_layers:
            set_text_size_and_leading(layer=lyr, size=font_size, leading=font_size)

        # Space apart planeswalker text evenly
        spread_layers_over_reference(
            layers=text_layers,
            ref=ref,
            gap=outer_gap,
            outside_matching=False,
        )

        # Check for another iteration
        clear_reference_vertical_multi(
            text_layers=text_layers,
            ref=ref,
            loyalty_ref=loyalty_ref,
            space=space,
            uniform_gap=uniform_gap,
            font_size=font_size,
            docsel=docsel,
        )


def create_shaped_text(
    reference_text: ArtLayer,
    unite_shapes: Sequence[ArtLayer],
    subtract_shapes: Sequence[ArtLayer] = (),
    duplicate_shapes: bool = True,
    relative_layer: ArtLayer | LayerSet | None = None,
    placement: ElementPlacement = ElementPlacement.PlaceAfter,
    document: Document | None = None,
    **kwargs: Unpack[CreateTextLayerWithPathOptions],
) -> ArtLayer:
    """Creates text shaped to the union of `unite_shapes` minus `subtract_shapes`."""
    shapes_to_unite = unite_shapes
    extra_shape: ArtLayer | None = None

    # Ensure that the shape extends past the document bottom so that
    # text overflow can be detected by inspecting the text's bounds.
    # Otherwise text that doesn't fit inside the shape becomes invisible.
    if document is not None and unite_shapes:
        unite_bounds = [shape.bounds for shape in unite_shapes]
        left = min(bounds[0] for bounds in unite_bounds)
        right = max(bounds[2] for bounds in unite_bounds)
        bottom = max(bounds[3] for bounds in unite_bounds)
        document_bottom = document.height + 100
        extra_shape = create_shape_layer(
            (
                {"x": left, "y": bottom},
                {"x": right, "y": bottom},
                {"x": right, "y": document_bottom},
                {"x": left, "y": document_bottom},
            ),
            relative_layer=relative_layer,
            placement=placement,
        )
        shapes_to_unite = [*unite_shapes, extra_shape]

    reference_path = unite_and_exclude_shapes(
        shapes_to_unite,
        subtract_shapes,
        duplicate=duplicate_shapes,
        relative_layer=relative_layer,
        placement=placement,
    )
    if duplicate_shapes and extra_shape is not None:
        extra_shape.remove()

    shaped_text = create_text_layer_with_path(
        reference_path=reference_path,
        reference_text=reference_text,
        **kwargs,
    )
    if relative_layer:
        shaped_text.move(relative_layer, placement)
    reference_path.remove()
    return shaped_text
