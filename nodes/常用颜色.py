
color_preset = {
    "white":     "#FFFFFF",
    "blue":       "#0d89d0",
    "red":     "#9b0302",
    "black":     "#000000",
    "gray":       "#808080",
    "lake_blue":     "#769ba2",
    "graduation_blue": "#62c2fc",
    "dark_blue":     "#01648d",
    "hippocampus_blue":       "#095498",
    "water_blue":     "#c2e8f3",
    "judicial_blue":     "#428eda",
    "tianzhenlan":     "#7389ae",
    "pink_blue":     "#9ecad7",
    "light_blue":     "#81cffd",
    "zuma_green":       "#37a3bf",
    "fruit_green":     "#7fa08f",
    "olive_green":     "#9c9a71",
    "pine_green":     "#1c6959",
    "matcha_green":     "#a1ba90",
    "registration_red":  "#760404",
    "bean_paste_red":     "#86404a",
    "pomegranate_red":     "#e60213",
    "true_red":     "#be0201",
    "pink":     "#fbc6d6",
    "light_pink":     "#f6d7dd",
    "light_purple":     "#d2c2e9",
    "goose_yellow":   "#ecd56b",
    "milk_tea":     "#c7ae90",
    "honeydew_orange":     "#ce9b6c",
    "champagne_color":       "#b19e97",
    "medium_gray":     "#505050",
    "light_gray":     "#cfd0d2",
    "dark_gray":       "#747277",
    "sunset_yellow":     "#F4A460",
    "midnight_black":  "#2e2e30",
}


custom_id = "Custom"


class common_color_lonely_sea:
    """
    常用颜色🔵孤海
    Select from preset colors or customize via color picker,
    Output hex color string (e.g., #FFFFFF).
    """

    @classmethod
    def INPUT_TYPES(cls):
        # Dropdown menu: preset color names + "Custom"
        color_options_list = list(color_preset.keys()) + [custom_id]

        return {
            "required": {
                "select_color": (color_options_list, {"default": color_options_list[0]}),
            },
            "optional": {
                "custom_color": ("GHCOLOR", {"default": "#242730"}),
            },
        }

    # Node output type
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("T",)
    FUNCTION = "Get color"
    CATEGORY = "💧 Goohai Toolbox/Color"
    OUTPUT_NODE = False

    def get_color(self, select_color, custom_color="#213D50"):
        if select_color == custom_id:
            # Use color picker value
            color_result = self.normalize_color(custom_color)
        else:
            # Get value from preset dictionary
            color_result = color_preset.get(select_color, "#000000")

        return (color_result,)

    @staticmethod
    def normalize_color(color_value):
        """Ensure Color Value is #RRGGBB Format"""
        color_value = color_value.strip()
        if not color_value.startswith("#"):
            color_value = "#" + color_value
        # Process short format #RGB -> #RRGGBB
        if len(color_value) == 4:
            color_value = "#" + color_value[1]*2 + color_value[2]*2 + color_value[3]*2
        return color_value.upper()


# ============================================
# Node registration mapping
# ============================================
NODE_CLASS_MAPPINGS = {
    "常用颜色🔵孤海": common_color_lonely_sea,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "常用颜色🔵孤海": "Common colors 🔵 Goohai",
}
