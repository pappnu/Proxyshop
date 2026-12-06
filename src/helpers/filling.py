from os import PathLike
from pathlib import Path

from photoshop.api._document import Document
from photoshop.api.enumerations import DocumentFill, SaveOptions
from PIL import Image

from src import APP
from src.helpers.bounds import get_layer_dimensions
from src.helpers.document import import_art
from src.helpers.layers import duplicate_layer, getLayer
from src.helpers.position import align, reset_transforms
from src.utils.adobe import PhotoshopHandler

# region Document Filling


def create_filling_document(
    document_path: str | PathLike[str],
    reference_layer_name: str,
    image_path: Path,
    app: PhotoshopHandler | None = None,
) -> Document:
    """Create a document with the image framed to a copied reference layer."""
    with Image.open(image_path) as image:
        original_image_width, original_image_height = image.size

    app = app or APP.instance
    source_document = app.load(document_path)
    try:
        reference_layer = getLayer(reference_layer_name, source_document)
        if reference_layer is None:
            raise ValueError(
                f'Reference layer "{reference_layer_name}" was not found in "{document_path}".'
            )

        filling_document = app.documents.add(
            width=source_document.width,
            height=source_document.height,
            resolution=source_document.resolution,
            name=f"Filling - {image_path.stem}",
            initialFill=DocumentFill.Transparent,
        )
        copied_reference = duplicate_layer(
            reference_layer, relative_to=filling_document
        )
    finally:
        source_document.close(SaveOptions.DoNotSaveChanges)

    app.activeDocument = filling_document
    copied_reference.visible = False
    artwork_layer = filling_document.artLayers.add()
    artwork_layer = import_art(artwork_layer, image_path, docref=filling_document)

    reference_dimensions = get_layer_dimensions(copied_reference)

    frame_scale = max(
        reference_dimensions["width"] / original_image_width,
        reference_dimensions["height"] / original_image_height,
    )

    filling_document.resizeImage(
        round(filling_document.width / frame_scale),
        round(filling_document.height / frame_scale),
    )

    reset_transforms(artwork_layer)
    align(("center_x", "center_y"), artwork_layer, copied_reference)

    return filling_document


# endregion Document Filling
