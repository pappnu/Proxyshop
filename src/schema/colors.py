"""
* Schema: Colors and Gradients
"""

from collections.abc import Sequence
from functools import cache
from typing import Annotated, Any, TypedDict, TypeGuard

from photoshop.api import CMYKColor, HSBColor, LabColor, RGBColor, SolidColor
from pydantic import BaseModel, GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import core_schema

"""
* General Color Objects
"""


class _SolidColorAnnotation:
    @classmethod
    @cache
    def get_validation_func(cls):
        """Lazy loads outside function that validates value."""
        from src.helpers.colors import get_color

        return get_color

    @classmethod
    def __get_pydantic_core_schema__(
        cls, _source_type: Any, _handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        """Provides a Pydantic core schema for a SolidColor object."""

        def validate_from_lazy(value: ColorObject) -> SolidColor:
            """Generates a SolidColor object from a provided list or str value."""
            _func = cls.get_validation_func()
            return _func(value)

        def serialize_value(
            obj: SolidColor,
        ) -> tuple[float, float, float] | tuple[float, float, float, float]:
            """Serializes the SolidColor object to a list."""
            if obj.model == RGBColor:
                return (obj.rgb.red, obj.rgb.green, obj.rgb.blue)
            elif obj.model == CMYKColor:
                return (
                    obj.cmyk.cyan,
                    obj.cmyk.magenta,
                    obj.cmyk.yellow,
                    obj.cmyk.black,
                )
            elif obj.model == LabColor:
                return (obj.lab.L, obj.lab.A, obj.lab.B)
            elif obj.model == HSBColor:
                return (obj.hsb.hue, obj.hsb.saturation, obj.hsb.brightness)
            raise ValueError(
                f"Got SolidColor which has an unsupported color model '{obj.model}'"
            )

        from_list_schema = core_schema.chain_schema(
            [
                core_schema.list_schema(),
                core_schema.str_schema(),
                core_schema.no_info_plain_validator_function(validate_from_lazy),
            ]
        )

        return core_schema.json_or_python_schema(
            json_schema=from_list_schema,
            python_schema=core_schema.union_schema(
                [core_schema.is_instance_schema(SolidColor), from_list_schema]
            ),
            serialization=core_schema.plain_serializer_function_ser_schema(
                serialize_value
            ),
        )

    @classmethod
    def __get_pydantic_json_schema__(
        cls, _core_schema: core_schema.CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        return handler(core_schema.list_schema())


# Generic color object types
SolidColorType = Annotated[SolidColor, _SolidColorAnnotation]
ColorObject = (
    tuple[float, float, float]
    | tuple[float, float, float, float]
    | str
    | SolidColorType
)


class GradientColor(BaseModel):
    """Defines a color within a gradient."""

    color: ColorObject = (0, 0, 0)
    location: int = 0
    midpoint: int = 50


class GradientConfig(TypedDict):
    color: ColorObject
    location: int | float
    midpoint: int | float


def _is_num_tuple_of_length(
    val: ColorObject | Sequence[ColorObject] | Sequence[GradientConfig], length: int
) -> bool:
    return (
        isinstance(val, tuple)
        and len(val) == length
        and all(isinstance(item, float | int) for item in val)
    )


def is_rgb_tuple(
    val: ColorObject | Sequence[ColorObject] | Sequence[GradientConfig],
) -> TypeGuard[tuple[float, float, float]]:
    return _is_num_tuple_of_length(val, 3)


def is_cmyk_tuple(
    val: ColorObject | Sequence[ColorObject] | Sequence[GradientConfig],
) -> TypeGuard[tuple[float, float, float, float]]:
    return _is_num_tuple_of_length(val, 4)


def is_rgb_or_cmyk_tuple(
    val: ColorObject | Sequence[ColorObject] | Sequence[GradientConfig],
) -> TypeGuard[tuple[float, float, float] | tuple[float, float, float, float]]:
    return is_rgb_tuple(val) or is_cmyk_tuple(val)


"""
* General Color Maps
"""


mana_colors: dict[str, ColorObject] = {
    "2": (204, 194, 193),  # same as C
    "C": (204, 194, 193),
    "W": (255, 251, 214),
    "U": (170, 224, 250),
    "B": (204, 194, 193),
    "R": (249, 169, 143),
    "G": (154, 211, 175),
}


mana_colors_inner: dict[str, ColorObject] = {
    "2": (0, 0, 0),
    "C": (0, 0, 0),
    "W": (0, 0, 0),
    "U": (0, 0, 0),
    "B": (0, 0, 0),
    "R": (0, 0, 0),
    "G": (0, 0, 0),
}


class SymbolColorMap(BaseModel):
    """Color map schema."""

    primary: ColorObject = (0, 0, 0)
    secondary: ColorObject = (255, 255, 255)
    colorless: ColorObject = (204, 194, 193)
    colors: dict[str, ColorObject] = mana_colors.copy()
    hybrid: dict[str, ColorObject] = {**mana_colors, "B": (159, 146, 143)}
    colors_inner: dict[str, ColorObject] = mana_colors_inner.copy()
    hybrid_inner: dict[str, ColorObject] = mana_colors_inner.copy()


"""
* Layer Color Maps
"""


watermark_color_map: dict[str, tuple[float, float, float]] = {
    # Default watermark colors
    "W": (183, 157, 88),
    "U": (140, 172, 197),
    "B": (94, 94, 94),
    "R": (198, 109, 57),
    "G": (89, 140, 82),
    "Gold": (202, 179, 77),
    "Land": (94, 84, 72),
    "Artifact": (100, 125, 134),
    "Colorless": (100, 125, 134),
}

basic_watermark_color_map: dict[str, tuple[float, float, float]] = {
    # Basic land watermark colors
    "W": (248, 249, 243),
    "U": (0, 115, 178),
    "B": (6, 0, 0),
    "R": (212, 39, 44),
    "G": (1, 131, 69),
    "Land": (165, 150, 132),
    "Snow": (255, 255, 255),
}

pinlines_color_map: dict[str, ColorObject] = {
    "W": "#f6f7f1",
    "U": "#0083c1",
    "B": "#2c2821",
    "R": "#ed421f",
    "G": "#058140",
    "Gold": "#efd16b",
    "Land": "#a59684",
    "Artifact": "#e3e4e6",
    "Colorless": "#e3e4e6",
    "Vehicle": "#e3e4e6",
}
"""Default pinline colors"""

borderless_pinlines_color_map: dict[str, ColorObject] = {
    "W": "#f6f6ef",
    "U": "#0077b3",
    "B": "#3a3832",
    "R": "#d6523d",
    "G": "#0d7446",
    "Gold": "#ecd26f",
    "Land": "#a59385",
    "Artifact": "#899ba6",
    "Colorless": "#c0bebc",
    "Vehicle": "#8c5a3e",
}
"""Default pinline colors for borderless cards"""

borderless_crown_color_map: dict[str, ColorObject] = {
    "W": "#f8f4f0",
    "U": "#006dae",
    "B": "#393431",
    "R": "#de3c23",
    "G": "#006d42",
    "Gold": "#efd16b",
    "Land": "#a59684",
    "Artifact": "#b5c5cd",
    "Colorless": "#d6d6dc",
    "Vehicle": "#b5c5cd",
}
"""Default colors for borderless crown"""

borderless_name_box_color_map: dict[str, ColorObject] = {
    "W": "#878377",
    "U": "#0070ba",
    "B": "#282523",
    "R": "#a62112",
    "G": "#09523c",
    "Gold": "#947732",
    "Land": "#8f8c88",
    "Artifact": "#365d6b",
    "Colorless": "#82807d",
    "Vehicle": "#365d6b",
}
"""Default colors for borderless name box"""

borderless_pt_box_color_map: dict[str, ColorObject] = {
    "W": "#7e7364",
    "U": "#1f5578",
    "B": "#3c352e",
    "R": "#9a292b",
    "G": "#174f2f",
    "Gold": "#876a40",
    "Land": "#8f8c88",
    "Artifact": "#35636e",
    "Colorless": "#797979",
    "Vehicle": "#5b3222",
}
"""Default colors for borderless PT box"""

borderless_pt_box_pinlines_color_map: dict[str, ColorObject] = {
    **borderless_pinlines_color_map,
    "Vehicle": "#8c5a3e",
}
"""Default colors for borderless PT box pinlines"""

indicator_color_map: dict[str, ColorObject] = {
    # Default color indicator colors
    "W": (248, 244, 240),
    "U": (0, 109, 174),
    "B": (57, 52, 49),
    "R": (222, 60, 35),
    "G": (0, 109, 66),
    "Artifact": (181, 197, 205),
    "Colorless": (214, 214, 220),
    "Land": (165, 150, 132),
}

crown_color_map: dict[str, ColorObject] = {
    # Legendary crown colors
    "W": (248, 244, 240),
    "U": (0, 109, 174),
    "B": (57, 52, 49),
    "R": (222, 60, 35),
    "G": (0, 109, 66),
    "Gold": (239, 209, 107),
    "Land": (165, 150, 132),
    "Artifact": (181, 197, 205),
    "Colorless": (214, 214, 220),
}

saga_banner_color_map: dict[str, ColorObject] = {
    # Saga banner colors
    "W": "#eee3c4",
    "U": "#2759af",
    "B": "#383330",
    "R": "#d7392c",
    "G": "#254c2e",
    "Gold": "#ccad63",
    "Artifact": "#c8c9e3",
    "Land": "#80685f",
}

saga_stripe_color_map: dict[str, ColorObject] = {
    # Saga stripe colors
    "W": "#e4d19a",
    "U": "#21448c",
    "B": "#160e0c",
    "R": "#d03027",
    "G": "#14412e",
    "Gold": "#8a7535",
    "Artifact": "#9bafd0",
    "Land": "#383330",
    "Dual": (42, 42, 42),
}
