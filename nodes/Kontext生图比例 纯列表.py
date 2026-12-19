import comfy.utils

class GoohaiKontextRatioNode:
    """
    Goohai - Kontext Gen Ratio | plain list node
    Provides preset ratio options, outputs the selected string
    """
    def __init__(self):
        pass

    @classmethod
    def INPUT_TYPES(cls):
        # Define all ratio options
        ratios = [
            "Original ratio",
            "1:1 (1024x1024)",
            "1:2 (720x1456)",
            "2:3 (832x1248)",
            "3:4 (880x1184)",
            "3:5 (800x1328)",
            "9:16 (752x1392)",
            "9:21 (672x1568)",
            "2:1 (1456x720)",
            "3:2 (1248x832)",
            "4:3 (1184x880)",
            "5:3 (1328x800)",
            "16:9 (1392x752)",
            "21:9 (1568x672)"
        ]
        # Build ratio select param, shown as "ratio"
        return {
            "required": {
                "ratio": (ratios, {"default": "Original ratio"})
            }
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("ratio",)  # output socket name "ratio"
    FUNCTION = "get_ratio"
    CATEGORY = "💧Goohai Toolbox/Image"

    def get_ratio(self, ratio):
        # Return the selected string as-is
        return (ratio,)

# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "孤海Kontext比例节点": GoohaiKontextRatioNode
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海Kontext比例节点": "Goohai - Kontext Gen Ratio | Plain List"
}