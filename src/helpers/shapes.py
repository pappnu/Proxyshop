from collections.abc import Iterable, Sequence

from photoshop.api import ActionDescriptor, ActionReference
from photoshop.api._artlayer import ArtLayer
from photoshop.api._layerSet import LayerSet
from photoshop.api.enumerations import DialogModes, ElementPlacement

from src import APP
from src.helpers.colors import get_color, rgb_black
from src.schema.colors import ColorObject
from src.utils.uxp.path import PathPointConf, create_path
from src.utils.uxp.shape import ShapeOperation, merge_shapes


def create_shape_layer(
    points: Iterable[PathPointConf],
    name: str = "",
    relative_layer: ArtLayer | LayerSet | None = None,
    placement: ElementPlacement = ElementPlacement.PlaceAfter,
    hide: bool = False,
    color: ColorObject | None = None,
) -> ArtLayer:
    solid_color = get_color(color) if color else rgb_black()
    docref = APP.instance.activeDocument

    create_path(points)

    # Convert path to a layer
    ref1 = ActionReference()
    desc1 = ActionDescriptor()
    desc2 = ActionDescriptor()
    desc3 = ActionDescriptor()
    desc4 = ActionDescriptor()
    ref1.putClass(APP.instance.sID("contentLayer"))
    desc1.putReference(APP.instance.sID("target"), ref1)
    desc4.putDouble(APP.instance.sID("red"), solid_color.rgb.red)
    desc4.putDouble(APP.instance.sID("green"), solid_color.rgb.green)
    desc4.putDouble(APP.instance.sID("blue"), solid_color.rgb.blue)
    desc3.putObject(APP.instance.sID("color"), APP.instance.sID("RGBColor"), desc4)
    desc2.putObject(
        APP.instance.sID("type"), APP.instance.sID("solidColorLayer"), desc3
    )
    desc1.putObject(APP.instance.sID("using"), APP.instance.sID("contentLayer"), desc2)
    APP.instance.executeAction(
        APP.instance.sID("make"), desc1, DialogModes.DisplayNoDialogs
    )

    layer = docref.activeLayer
    if not isinstance(layer, ArtLayer):
        raise TypeError(
            "Failed to create shape layer. Active layer is unexpectedly not an ArtLayer."
        )
    if name:
        layer.name = name
    if hide:
        layer.visible = False
    if relative_layer:
        layer.move(relative_layer, placement)

    return layer


def unite_and_exclude_shapes(
    unite_shapes: Sequence[ArtLayer],
    subtract_shapes: Sequence[ArtLayer],
    duplicate: bool = True,
    name: str = "",
    relative_layer: ArtLayer | LayerSet | None = None,
    placement: ElementPlacement = ElementPlacement.PlaceAfter,
    hide: bool = False,
) -> ArtLayer:
    """Unites `unite_shapes` and subtracts `subtract_shapes`.
    If `duplicate` is true the duplicates of the shapes are merged and not the original shapes."""
    if not unite_shapes:
        raise ValueError("At least one unite shape is required.")

    working_unite_shapes = (
        [shape.duplicate(relative_layer, placement) for shape in unite_shapes]
        if duplicate
        else unite_shapes
    )
    working_exclude_shapes = (
        [shape.duplicate(relative_layer, placement) for shape in subtract_shapes]
        if duplicate
        else subtract_shapes
    )

    united_shape = (
        merge_shapes(*working_unite_shapes, operation=ShapeOperation.Unite)
        if len(working_unite_shapes) > 1
        else working_unite_shapes[0]
    )

    if working_exclude_shapes:
        excluded_shape = (
            merge_shapes(*working_exclude_shapes, operation=ShapeOperation.Unite)
            if len(working_exclude_shapes) > 1
            else working_exclude_shapes[0]
        )
        excluded_shape.move(united_shape, ElementPlacement.PlaceBefore)
        result = merge_shapes(
            united_shape,
            excluded_shape,
            operation=ShapeOperation.SubtractFront,
        )
    else:
        result = united_shape

    if name:
        result.name = name
    if relative_layer:
        result.move(relative_layer, placement)
    if hide:
        result.visible = False

    return result
