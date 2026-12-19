class GoohaiKontextRatio:
    def __init__(self):
        pass

    @classmethod
    def INPUT_TYPES(cls):
        size_options = {
            "Original ratio": (0, 0),
            "1:1 (1024x1024)": (1024, 1024),
            "1:2 (720x1456)": (720, 1456),
            "2:3 (832x1248)": (832, 1248),
            "3:4 (880x1184)": (880, 1184),
            "3:5 (800x1328)": (800, 1328),
            "9:16 (752x1392)": (752, 1392),
            "9:21 (672x1568)": (672, 1568),
            "2:1 (1456x720)": (1456, 720),
            "3:2 (1248x832)": (1248, 832),
            "4:3 (1184x880)": (1184, 880),
            "5:3 (1328x800)": (1328, 800),
            "16:9 (1392x752)": (1392, 752),
            "21:9 (1568x672)": (1568, 672)
        }
        
        return {
            "required": {
                "width": ("INT", {
                    "default": 1024, 
                    "min": 10,
                    "max": 10240,
                    "step": 1
                }),
                "height": ("INT", {
                    "default": 1024, 
                    "min": 10,
                    "max": 10240,
                    "step": 1
                }),
                "size": (list(size_options.keys()), {"default": "1:1 (1024x1024)"}),
            },
        }
    
    RETURN_TYPES = ("INT", "INT")
    RETURN_NAMES = ("width", "height")
    FUNCTION = "calculate_size"
    CATEGORY = "💧Goohai Toolbox/Image"

    def calculate_size(self, width, height, size):
        size_map = {
            "Original ratio": (width, height),
            "1:1 (1024x1024)": (1024, 1024),
            "1:2 (720x1456)": (720, 1456),
            "2:3 (832x1248)": (832, 1248),
            "3:4 (880x1184)": (880, 1184),
            "3:5 (800x1328)": (800, 1328),
            "9:16 (752x1392)": (752, 1392),
            "9:21 (672x1568)": (672, 1568),
            "2:1 (1456x720)": (1456, 720),
            "3:2 (1248x832)": (1248, 832),
            "4:3 (1184x880)": (1184, 880),
            "5:3 (1328x800)": (1328, 800),
            "16:9 (1392x752)": (1392, 752),
            "21:9 (1568x672)": (1568, 672)
        }
        
        # Get the selected size
        return size_map[size]

# Node registration
NODE_CLASS_MAPPINGS = {
    "孤海_kontext生图比例": GoohaiKontextRatio
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海_kontext生图比例": "Goohai - Kontext Gen Ratio"
}