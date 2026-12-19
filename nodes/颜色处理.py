import colorsys
import re
import numpy as np
import torch
from PIL import Image, ImageDraw
import comfy.utils

class ColorConverterGuhai:
    """Color Conversion Node - Goohai"""
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "color_value": ("STRING", {
                    "default": "#FFFFFF",
                    "multiline": False
                }),
                "after_conversion": (["#HEX", "HEX", "RGB", "HSL"], {
                    "default": "#HEX"
                }),
            }
        }
    
    RETURN_TYPES = ("STRING", "GHCOLOR")
    RETURN_NAMES = ("string", "Color Control")
    FUNCTION = "convert_color"
    CATEGORY = "💧 Goohai Toolbox/Color"
    OUTPUT_NODE = False

    def normalize_symbols(self, text):
        """Convert full-width symbols to half-width symbols"""
        text = text.replace('，', ',')
        text = text.replace('（', '(')
        text = text.replace('）', ')')
        text = text.replace('　', ' ')
        return text

    def parse_color(self, color_str):
        """Parse Color Values from Multiple Formats"""
        color_str = str(color_str).strip().lower()
        color_str = self.normalize_symbols(color_str)
        color_str = re.sub(r'\s+', '', color_str)
        
        hex_match = re.match(r'^#?([0-9a-f]{3}|[0-9a-f]{6})$', color_str)
        if hex_match:
            hex_code = hex_match.group(1)
            if len(hex_code) == 3:
                hex_code = ''.join([c*2 for c in hex_code])
            return self.hex_to_rgb(hex_code)
        
        rgb_pattern = r'^[\(（]?\s*(\d{1,3})\s*[，,]\s*(\d{1,3})\s*[，,]\s*(\d{1,3})\s*[\)）]?$'
        rgb_match = re.match(rgb_pattern, color_str)
        if rgb_match:
            r, g, b = map(int, rgb_match.groups())
            if 0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255:
                return (r/255, g/255, b/255)
        
        hsl_pattern = r'^[\(（]?\s*(\d{1,3})\s*[，,]\s*(\d{1,3})%\s*[，,]\s*(\d{1,3})%\s*[\)）]?$'
        hsl_match = re.match(hsl_pattern, color_str)
        if hsl_match:
            h, s, l_val = map(float, hsl_match.groups())
            h = h / 360.0
            s = s / 100.0
            l_val = l_val / 100.0
            return self.hsl_to_rgb_normalized(h, s, l_val)
        
        try:
            if re.match(r'^[01]\.\d+\s*[，,]\s*[01]\.\d+\s*[，,]\s*[01]\.\d+$', color_str):
                parts = re.split(r'[，,]\s*', color_str)
                if len(parts) == 3:
                    r, g, b = map(float, parts)
                    if 0 <= r <= 1 and 0 <= g <= 1 and 0 <= b <= 1:
                        return (r, g, b)
        except:
            pass
        
        return (1.0, 1.0, 1.0)
    
    def hex_to_rgb(self, hex_code):
        """Hex to RGB (0-1 range)"""
        hex_code = hex_code.lstrip('#')
        if len(hex_code) == 3:
            hex_code = ''.join([c*2 for c in hex_code])
        r = int(hex_code[0:2], 16) / 255.0
        g = int(hex_code[2:4], 16) / 255.0
        b = int(hex_code[4:6], 16) / 255.0
        return (r, g, b)
    
    def rgb_to_hex(self, r, g, b, with_hash=True):
        """RGB(0-1 range) to Hexadecimal"""
        r_int = int(min(max(r * 255, 0), 255))
        g_int = int(min(max(g * 255, 0), 255))
        b_int = int(min(max(b * 255, 0), 255))
        hex_code = f"{r_int:02x}{g_int:02x}{b_int:02x}"
        return f"#{hex_code}" if with_hash else hex_code
    
    def rgb_to_hsl_normalized(self, r, g, b):
        """RGB(0-1 range) to HSL(0-360, 0-100%, 0-100%)"""
        h, l_val, s = colorsys.rgb_to_hls(r, g, b)
        h = (h * 360) % 360
        s = s * 100
        l_val = l_val * 100
        return h, s, l_val
    
    def hsl_to_rgb_normalized(self, h, s, l_val):
        """HSL(0-1 range) to RGB(0-1 range)"""
        r, g, b = colorsys.hls_to_rgb(h, l_val, s)
        return (r, g, b)
    
    def convert_color(self, color_value, converted):
        """Convert Color Format"""
        rgb_normalized = self.parse_color(color_value)
        
        if converted == "#HEX":
            result_str = self.rgb_to_hex(*rgb_normalized, with_hash=True)
        elif converted == "HEX":
            result_str = self.rgb_to_hex(*rgb_normalized, with_hash=False)
        elif converted == "RGB":
            r = int(rgb_normalized[0] * 255)
            g = int(rgb_normalized[1] * 255)
            b = int(rgb_normalized[2] * 255)
            result_str = f"{r},{g},{b}"
        elif converted == "HSL":
            h, s, l_val = self.rgb_to_hsl_normalized(*rgb_normalized)
            result_str = f"{int(round(h))},{int(round(s))}%,{int(round(l_val))}%"
        else:
            result_str = "#ffffff"
        
        color_control = self.rgb_to_hex(*rgb_normalized, with_hash=True)
        
        return (result_str, color_control)


class color_picker_guhai:
    """
    Color picker node, supports multiple color format outputs
    """
    
    def __init__(self):
        self.color_cache = None
        self.string_cache = None
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "color": ("GHCOLOR", {"default": "#213d50"}),
                "mode": (["HEX", "RGB", "HSL"], {"default": "HEX"}),
            },
        }
    
    RETURN_TYPES = ("GHCOLOR", "STRING")
    RETURN_NAMES = ("Color Control", "string")
    FUNCTION = "Get color"
    CATEGORY = "💧 Goohai Toolbox/Color"
    
    def hex_to_rgb(self, hex_color):
        """Convert hex color to RGB"""
        hex_color = hex_color.lstrip('#')
        if len(hex_color) == 3:
            hex_color = ''.join([c*2 for c in hex_color])
        
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        
        return r, g, b
    
    def rgb_to_hsl(self, r, g, b):
        """Convert RGB color to HSL"""
        r_norm = r / 255.0
        g_norm = g / 255.0
        b_norm = b / 255.0
        
        h, l, s = colorsys.rgb_to_hls(r_norm, g_norm, b_norm)
        
        h = round(h * 360)
        s = round(s * 100)
        l = round(l * 100)
        
        return h, s, l
    
    def get_color(self, color, mode):
        """
        Output corresponding color value and string based on input color and mode
        """
        color = color.strip().lower()
        
        if not re.match(r'^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$', color):
            color = "#213d50"
        
        if mode == "HEX":
            color_string = color.upper()
        
        elif mode == "RGB":
            r, g, b = self.hex_to_rgb(color)
            color_string = f"{r}, {g}, {b}"
        
        elif mode == "HSL":
            r, g, b = self.hex_to_rgb(color)
            h, s, l = self.rgb_to_hsl(r, g, b)
            color_string = f"{h}, {s}%, {l}%"
        
        else:
            color_string = color.upper()
        
        self.color_cache = color
        self.string_cache = color_string
        
        return (color, color_string)
    
    @classmethod
    def VALIDATE_INPUTS(cls, color, mode):
        """
        validate_input_value
        """
        if not color:
            return True
            
        color = color.strip().lower()
        
        if re.match(r'^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$', color):
            return True
        
        return "Invalid color format, please use hexadecimal format (e.g.: #FF0000 or #F00)"


class guhai_color_picker:
    """
    孤海-取色器节点 - 输出颜色模式和颜色值
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "mode": (["solid", "top_bottom_gradient", "center_gradient"], {"default": "solid"}),
                "dominant_color": ("GHCOLOR", {"default": "#213d50"}),
                "secondary_color": ("GHCOLOR", {"default": "#402633"})
            }
        }
    
    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("mode", "dominant_color", "secondary_color")
    FUNCTION = "Pick color"
    CATEGORY = "💧 Goohai Toolbox/Color"
    
    def color_pick(self, mode, main_color, secondary_color):
        main_color = guhai_color_picker.normalized_color(main_color)
        secondary_color = guhai_color_picker.normalized_color(secondary_color)
        
        return (mode, main_color, secondary_color)
    
    @staticmethod
    def normalized_color(color):
        """Ensure Color Format is #RRGGBB"""
        if isinstance(color, tuple):
            return f"#{color[0]:02x}{color[1]:02x}{color[2]:02x}"
        
        color = str(color).lower().strip()
        
        if not color.startswith("#"):
            color = f"#{color}"
        
        if len(color) == 4:
            return f"#{color[1]*2}{color[2]*2}{color[3]*2}"
        
        return color[:7]


class guhai_custom_color:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "width": ("INT", {"default": 512, "min": 1, "max": 8192}),
                "height": ("INT", {"default": 512, "min": 1, "max": 8192}),
                "mode": (["solid", "top_bottom_gradient", "center_gradient"], {"default": "solid"}),
                "color_1": ("GHCOLOR", {"default": "#364254"}),
                "color_2": ("GHCOLOR", {"default": "#4C3843"}),
                "scale": ("INT", {"default": 100, "min": 0, "max": 300, "step": 1}),
                "grain": ("INT", {"default": 0, "min": 0, "max": 100, "step": 1}),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "Generate Color"
    CATEGORY = "💧 Goohai Toolbox/Color"

    def generate_color(self, width, height, mode, color1, color2, scale, grain):
        def hex_to_rgb(hex_color):
            return tuple(int(hex_color.lstrip('#')[i:i+2], 16) for i in (0, 2, 4))

        color1 = hex_to_rgb(color1)
        color2 = hex_to_rgb(color2)

        image = Image.new("RGB", (width, height))
        draw = ImageDraw.Draw(image)

        scale_factor = scale / 100.0

        if mode == "solid":
            draw.rectangle([(0,0), (width, height)], fill=color1)
        elif mode == "top_bottom_gradient":
            for y in range(height):
                ratio = y / height
                adjusted_ratio = (ratio * scale_factor) if scale_factor != 0 else ratio
                r = int(color1[0] + (color2[0] - color1[0]) * adjusted_ratio)
                g = int(color1[1] + (color2[1] - color1[1]) * adjusted_ratio)
                b = int(color1[2] + (color2[2] - color1[2]) * adjusted_ratio)
                draw.line([(0, y), (width, y)], fill=(r, g, b))
        elif mode == "center_gradient":
            center_x = width // 2
            center_y = height // 2
            max_radius = ((width**2 + height**2)**0.5) / 2
            current_radius = max_radius * scale_factor

            for y in range(height):
                for x in range(width):
                    distance = ((x - center_x)**2 + (y - center_y)**2)**0.5
                    ratio = min(distance / current_radius, 1.0) if current_radius != 0 else 1.0
                    r = int(color2[0] + (color1[0] - color2[0]) * ratio)
                    g = int(color2[1] + (color1[1] - color2[1]) * ratio)
                    b = int(color2[2] + (color1[2] - color2[2]) * ratio)
                    draw.point((x, y), fill=(r, g, b))

        image_np = np.array(image).astype(np.float32) / 255.0

        if grain > 0:
            strength = grain / 100.0 * 0.15
            noise = np.random.normal(scale=strength, size=(height, width, 1))
            noise_rgb = np.repeat(noise, 3, axis=2)
            image_np = np.clip(image_np + noise_rgb, 0, 1)

        image_tensor = torch.from_numpy(image_np)[None,]

        return (image_tensor,)


NODE_CLASS_MAPPINGS = {
    "ColorConverterGuhai": ColorConverterGuhai,
    "取色器_孤海": color_picker_guhai,
    "孤海-取色器": guhai_color_picker,
    "孤海-自定义颜色": guhai_custom_color
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ColorConverterGuhai": "Color Conversion Goohai",
    "取色器_孤海": "Goohai 🎨 Color Picker",
    "孤海-取色器": "Goohai Color Picker (Dual)",
    "孤海-自定义颜色": "Goohai - custom color"
}
