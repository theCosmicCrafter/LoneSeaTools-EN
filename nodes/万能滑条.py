"""
GoohaiTools — Goohai Universal Slider
"""


class AnyType(str):
    def __ne__(self, __value: object) -> bool:
        return False


any_type = AnyType("*")


class GoohaiUniversalSlider:

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "value": ("FLOAT", {
                    "default": 0.75,
                    "min": -999999,
                    "max": 999999,
                    "step": 0.01,
                    "display": "slider",
                }),
            },
            "hidden": {
                "output_type": (["float", "int"], {"default": "float"}),
            },
        }

    RETURN_TYPES = (any_type,)
    RETURN_NAMES = ("*",)
    FUNCTION     = "execute"
    CATEGORY     = "💧Goohai Toolbox/Value"

    def execute(self, value, output_type="float"):
        processed_value = round(value, 10)
        if output_type == "int":
            return (int(round(processed_value)),)
        else:
            return (float(processed_value),)

    @classmethod
    def IS_CHANGED(cls, value, output_type="float"):
        processed_value = round(float(value), 10)
        if output_type == "int":
            return int(round(processed_value))
        return processed_value


# ── Node registration ─────────────────────────────────
NODE_CLASS_MAPPINGS = {
    "GoohaiUniversalSlider": GoohaiUniversalSlider,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GoohaiUniversalSlider": "Goohai Universal Slider",
}
