import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
import torch

class guhai_add_watermark:
    def __init__(self):
        # Modify to fonts folder in parent directory
        current_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.dirname(current_dir)
        self.font_dir = os.path.join(parent_dir, "fonts")
        # Ensure font folder exists
        if not os.path.exists(self.font_dir):
            os.makedirs(self.font_dir)
        
    @classmethod
    def INPUT_TYPES(cls):
        # Get available font list - also modified to use the fonts folder in the parent directory
        current_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.dirname(current_dir)
        font_dir = os.path.join(parent_dir, "fonts")
        font_files = []
        if os.path.exists(font_dir):
            font_files = [f for f in os.listdir(font_dir) if f.endswith(('.ttf', '.otf', '.ttc'))]
        
        return {
            "required": {
                "image": ("IMAGE",),
                "watermark_text": ("STRING", {"default": "Watermark"}),
                "font": (font_files,),
                "watermark_size_percentage": ("INT", {"default": 5, "min": 0, "max": 100, "step": 1}),
                "watermark_opacity": ("INT", {"default": 50, "min": 0, "max": 100, "step": 1}),
                "horizontal_position": (["center", "left_aligned", "right_aligned"],),
                "vertical_position": (["center", "top_aligned", "bottom_aligned"],),
                "x_offset_percentage": ("INT", {"default": 0, "min": 0, "max": 50, "step": 1}),
                "y_offset_percentage": ("INT", {"default": 0, "min": 0, "max": 50, "step": 1}),
                "text_color": ("GHCOLOR", {"default": "#FFFFFF"}),
                "watermark_tiling": ("BOOLEAN", {"default": False}),
                "watermark_angle": ("INT", {"default": 0, "min": -90, "max": 90, "step": 1}),
                "watermark_spacing": ("INT", {"default": 10, "min": 0, "max": 50, "step": 1}),
                "output_alpha_channel": ("BOOLEAN", {"default": False}),
            },
            "optional": {
                "watermark_image": ("IMAGE",),
            }
        }
    
    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "Add Watermark"
    CATEGORY = "💧 Goohai Toolbox/Image"
    
    def add_watermark(self, image, watermark_content, font, watermark_size_pct, watermark_opacity,
                  horizontal_position, vertical_pos, x_offset_pct, y_offset_pct,
                  text_color, watermark_tile, watermark_angle, watermark_spacing, output_alpha_channel,
                  watermark_img=None):
        # Convert PyTorch tensor to PIL image
        img = self.tensor_to_pil(image)
        
        # Ensure image has an Alpha channel for transparency handling
        if img.mode in ('RGB', 'L'):
            img = img.convert('RGBA')
        
        # Process watermark
        if watermark_img is not None:
            # Use image watermark
            watermark = self.tensor_to_pil(watermark_img)
            result = self.apply_image_watermark(img, watermark, watermark_size_pct, 
                                        watermark_opacity, horizontal_position, 
                                        vertical_pos, x_offset_pct, 
                                        y_offset_pct, watermark_angle)
        else:
            # Use text watermark
            result = self.apply_text_watermark(img, watermark_content, font, watermark_size_pct, 
                                       watermark_opacity, horizontal_position, 
                                       vertical_pos, x_offset_pct, 
                                       y_offset_pct, text_color, watermark_tile, 
                                       watermark_angle, watermark_spacing)
        
        # Process output channel
        if not output_alpha_channel and result.mode == 'RGBA':
            result = result.convert('RGB')
        
        # Convert PIL image back to PyTorch tensor
        return (self.pil_to_tensor(result),)
    
    def apply_image_watermark(self, original_image, watermark_image, size_pct, opacity, 
                     horizontal_position, vertical_pos, x_offset, y_offset, angle):
        # Adjust watermark size - modify to percentage based on watermark image itself
        watermark_width, watermark_height = watermark_image.size
        ratio = size_pct / 100.0
        new_watermark_size = (int(watermark_width * ratio), int(watermark_height * ratio))
        watermark = watermark_image.resize(new_watermark_size, Image.Resampling.LANCZOS)
        
        # Ensure watermark has an Alpha channel
        if watermark.mode != 'RGBA':
            watermark = watermark.convert('RGBA')
        
        # Adjust watermark transparency
        alpha = watermark.split()[3]
        alpha = ImageEnhance.Brightness(alpha).enhance(opacity / 100)
        watermark.putalpha(alpha)
        
        # Rotate watermark
        if angle != 0:
            watermark = watermark.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
        
        # Calculate the watermark position
        watermark_width, watermark_height = watermark.size
        original_width, original_height = original_image.size
        x, y = self.calculate_position(original_width, original_height, watermark_width, watermark_height,
                            horizontal_position, vertical_pos, x_offset, y_offset)
        
        # Create temporary image to apply watermark
        temp_layer = Image.new('RGBA', original_image.size, (0, 0, 0, 0))
        temp_layer.paste(watermark, (x, y), watermark)
        
        # Merge watermark and original image
        return Image.alpha_composite(original_image, temp_layer)
    
    def apply_text_watermark(self, original_image, text, font_name, size_pct, opacity, 
                    horizontal_position, vertical_pos, x_offset, y_offset, color, 
                    tile, angle, spacing):
        # Text watermark keeps original logic - percentage of base image height
        original_width, original_height = original_image.size
        text_size = int(original_height * (size_pct / 100))
        
        # load_font (use modified parent directory path)
        font_path = os.path.join(self.font_dir, font_name)
        try:
            font = ImageFont.truetype(font_path, text_size)
        except:
            # Use default font when loading fails
            font = ImageFont.load_default()
        
        # Get text size and offset
        text_width, text_height, offset_y = self.get_text_size(text, font)
        
        # Create a text layer large enough (add some safety margin)
        safe_margin = int(text_size * 0.1)  # 10% safe margin
        text_layer = Image.new('RGBA', 
                             (text_width + 2 * safe_margin, 
                              text_height + 2 * safe_margin), 
                             (0, 0, 0, 0))
        draw = ImageDraw.Draw(text_layer)
        
        # parse_color
        color_with_alpha = self.hex_to_rgba(color, opacity)
        
        # Draw text (adjust position to avoid truncation)
        draw.text((safe_margin, safe_margin - offset_y), text, font=font, fill=color_with_alpha)
        
        # Rotate text
        if angle != 0:
            text_layer = text_layer.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
            text_width, text_height = text_layer.size
        
        # Create temporary image to apply watermark
        temp_layer = Image.new('RGBA', original_image.size, (0, 0, 0, 0))
        
        if tile:
            # Tiled watermark
            spacing_px = int(original_height * (spacing / 100))
            # Calculate how many watermarks can be placed in each row and column
            col_count = (original_width // (text_width + spacing_px)) + 2
            num_rows = (original_height // (text_height + spacing_px)) + 2
            
            for i in range(col_count):
                for j in range(num_rows):
                    x = i * (text_width + spacing_px) - text_width
                    y = j * (text_height + spacing_px) - text_height
                    temp_layer.paste(text_layer, (x, y), text_layer)
        else:
            # Single watermark
            x, y = self.calculate_position(original_width, original_height, text_width, text_height,
                                horizontal_position, vertical_pos, x_offset, y_offset)
            temp_layer.paste(text_layer, (x, y), text_layer)
        
        # Merge watermark and original image
        return Image.alpha_composite(original_image, temp_layer)
    
    def calculate_position(self, original_width, original_height, watermark_width, watermark_height,
                horizontal_position, vertical_pos, x_offset, y_offset):
        # Calculate X offset pixels
        x_offset_px = int(original_width * (x_offset / 100))
        
        # Calculate the horizontal position
        if horizontal_position == "left_aligned":
            x = x_offset_px
        elif horizontal_position == "right_aligned":
            x = original_width - watermark_width - x_offset_px
        else:  # Centered
            x = (original_width - watermark_width) // 2 + x_offset_px
        
        # Calculate Y offset pixels
        y_offset_px = int(original_height * (y_offset / 100))
        
        # Calculate vertical position
        if vertical_pos == "top_aligned":
            y = y_offset_px
        elif vertical_pos == "bottom_aligned":
            y = original_height - watermark_height - y_offset_px
        else:  # Centered
            y = (original_height - watermark_height) // 2 + y_offset_px
        
        return x, y
    
    def get_text_size(self, text, font):
        # Improved text size calculation method, considering baseline offset
        temp_image = Image.new('RGBA', (1000, 1000), (0, 0, 0, 0))  # Use a larger temporary image
        draw = ImageDraw.Draw(temp_image)
        
        # Get text bounding box
        bbox = draw.textbbox((0, 0), text, font=font)
        left, top, right, bottom = bbox
        
        # Calculate the actual width and height of the text
        text_width = right - left
        text_height = bottom - top
        
        # Calculate the baseline offset (distance from the actual top of the text to the drawing point)
        offset_y = top
        
        return text_width, text_height, offset_y
    
    def hex_to_rgba(self, hex_color, opacity):
        # Remove # symbol
        hex_color = hex_color.lstrip('#')
        # Parse RGB values
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        # Calculate transparency
        a = int(255 * (opacity / 100))
        return (r, g, b, a)
    
    def tensor_to_pil(self, tensor):
        # Convert ComfyUI tensor format to PIL image
        if len(tensor.shape) == 4:
            tensor = tensor[0]  # Take the first image
        img = tensor.cpu().numpy()
        img = np.clip(img * 255.0, 0, 255).astype(np.uint8)
        img = Image.fromarray(img)
        return img
    
    def pil_to_tensor(self, img):
        # Convert PIL image to ComfyUI tensor format
        img_np = np.array(img).astype(np.float32) / 255.0
        if len(img_np.shape) == 3:
            img_np = img_np[None, ...]
        return torch.from_numpy(img_np)

# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "孤海-图像添加水印": guhai_add_watermark
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海-图像添加水印": "Goohai - add watermark to image"
}
