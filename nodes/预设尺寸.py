import comfy
import math

class LoneSeaPresetSize:
    @classmethod
    def INPUT_TYPES(cls):
        preset_list = [
            "1-inch (2.5x3.5cm)",
            "large_1_inch_3_3x4_8cm",
            "small_2_inch_3_5x4_5cm",
            "2_inch_3_5x4_9cm",
            "large_2_inch_3_5x5_3cm",
            "3_inch_5_5x8_5cm",
            "5_inch_8_9x12_7cm",
            "6_inch_10_1x15_2cm",
            "id_card_social_security_2_6x3_2cm",
            "driver_s_license_2_2x3_2cm",
            "japanese_signature_4_5x4_5cm",
            "us_visa_5_1x5_1cm",
            "custom_size"
        ]
        
        return {
            "required": {
                "preset_size": (preset_list, {"default": "1-inch (2.5x3.5cm)"}),
                "dpi": ("INT", {"default": 300, "min": 72, "max": 5000, "step": 1}),
                "custom_width": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 10000.0, "step": 0.1}),
                "custom_height": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 10000.0, "step": 0.1}),
                "unit": (["px", "cm", "inch"], {"default": "px"}),
            }
        }

    RETURN_TYPES = ("INT", "INT", "INT",)
    RETURN_NAMES = ("width", "height", "resolution",)
    FUNCTION = "calculate_size"
    CATEGORY = "💧 Goohai Toolbox/Image"

    def calculate_size(self, preset_size, dpi, custom_width_cn, custom_height_cn, unit):
        size_map = {
            "1-inch (2.5x3.5cm)": (2.5, 3.5),
            "large_1_inch_3_3x4_8cm": (3.3, 4.8),
            "small_2_inch_3_5x4_5cm": (3.5, 4.5),
            "2_inch_3_5x4_9cm": (3.5, 4.9),
            "large_2_inch_3_5x5_3cm": (3.5, 5.3),
            "3_inch_5_5x8_5cm": (5.5,8.5),
            "5_inch_8_9x12_7cm": (8.9,12.7),
            "6_inch_10_1x15_2cm": (10.1,15.2),
            "id_card_social_security_2_6x3_2cm": (2.6, 3.2),
            "driver_s_license_2_2x3_2cm": (2.2, 3.2),
            "japanese_signature_4_5x4_5cm": (4.5, 4.5),
            "us_visa_5_1x5_1cm": (5.1, 5.1)
        }

        if preset_size == "custom_size":
            if unit == "px":
                width = round(custom_width_cn)
                height = round(custom_height_cn)
            elif unit == "cm":
                width = round(custom_width_cn * dpi / 2.54)
                height = round(custom_height_cn * dpi / 2.54)
            elif unit == "inch":
                width = round(custom_width_cn * dpi)
                height = round(custom_height_cn * dpi)
            return (width, height, dpi,)
        else:
            cm_w, cm_h = size_map[preset_size]
            width = round(cm_w * dpi / 2.54)
            height = round(cm_h * dpi / 2.54)
            return (width, height, dpi,)

NODE_CLASS_MAPPINGS = {
    "LoneSeaPresetSize": LoneSeaPresetSize
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "LoneSeaPresetSize": "Goohai Preset Sizes"
}