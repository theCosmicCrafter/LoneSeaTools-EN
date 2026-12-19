import torch
import math
import os
from PIL import Image, ImageDraw, ImageFont, ImageOps
import numpy as np
import comfy.utils

def cm_to_pixels(cm, dpi):
    return int(cm * dpi / 2.54)

class SingleImageLayoutNode:
    def __init__(self):
        pass
    
    @classmethod
    def get_font_list(cls):
        """Get all font files under fonts/"""
        current_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.dirname(current_dir)
        font_dir = os.path.join(parent_dir, "fonts")
        font_list = []
        if os.path.exists(font_dir):
            for file in os.listdir(font_dir):
                if file.lower().endswith((".ttf", ".otf", ".ttc")):
                    font_list.append(file)
        return font_list
    
    @classmethod
    def load_font(cls, font_name, font_size):
        """Load the given font"""
        if not font_name or font_name == "Default font":
            return ImageFont.load_default()
        
        try:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            parent_dir = os.path.dirname(current_dir)
            font_path = os.path.join(parent_dir, "fonts", font_name)

            return ImageFont.truetype(font_path, font_size)
        except:
            return ImageFont.load_default()
    
    @classmethod
    def add_border_to_image(cls, image, border_width):
        """Add a black border to the image"""
        if border_width <= 0:
            return image
        
        # Create the bordered copy
        bordered_img = ImageOps.expand(
            image, 
            border=border_width, 
            fill='black'
        )
        
        # Paste the original over the border layer, keeping its size
        result = Image.new('RGB', bordered_img.size, (0, 0, 0))
        result.paste(image, (border_width, border_width))
        return result

    @classmethod
    def INPUT_TYPES(cls):
        # Get available font list
        fonts = cls.get_font_list()
        fonts.insert(0, "Default font")  # add default option
        
        return {
            "required": {
                "image": ("IMAGE",),
                "paper_width": ("FLOAT", {"default": 8.9, "min": 1.0, "max": 100.0, "step": 0.1}),
                "paper_height": ("FLOAT", {"default": 12.7, "min": 1.0, "max": 100.0, "step": 0.1}),
                "dpi": ("INT", {"default": 350, "min": 72, "max": 1000, "step": 1}),
                "filename": ("STRING", {"default": "goohai_layout"}),
                "photo_spacing": ("FLOAT", {"default": 0.2, "min": 0.0, "max": 2.0, "step": 0.01}),
                "font": (fonts, {"default": fonts[0]}),
                "font_size": ("INT", {"default": 0, "min": 0, "max": 100, "step": 1}),
                "border": ("INT", {"default": 0, "min": 0, "max": 10, "step": 1}),
                "safe_margin": ("FLOAT", {"default": 0.2, "min": 0.0, "max": 5.0, "step": 0.1}),
                "auto_orientation": ("BOOLEAN", {"default": False})
            }
        }
    
    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("layout_image",)
    FUNCTION = "layout_image"
    CATEGORY = "💧Goohai Toolbox/Layout"

    def layout_image(self, image, paper_width, paper_height, dpi, filename, photo_spacing, font, font_size, border, safe_margin, auto_orientation):
        # Convert input image to PIL
        img = self.tensor_to_pil(image)
        img_w, img_h = img.size
        
        # Add border to photo (if needed)
        if border > 0:
            img = self.add_border_to_image(img, border)
        
        # Height of the filename area (if needed)
        filename_area = 0
        if font_size > 0:
            # Estimate text height (actual may be slightly less than font size)
            filename_area = font_size + cm_to_pixels(0.1, dpi)  # 0.1cm spacing
            
        # Compute best orientation (including filename area)
        if auto_orientation:
            landscape = self.calculate_best_layout(
                paper_width, paper_height, dpi, safe_margin, photo_spacing, 
                font_size, img_w, img_h, filename_area
            )
            if landscape:
                paper_width, paper_height = paper_height, paper_width
        
        # Create canvas
        canvas_width = cm_to_pixels(paper_width, dpi)
        canvas_height = cm_to_pixels(paper_height, dpi)
        margin_px = cm_to_pixels(safe_margin, dpi)
        spacing_px = cm_to_pixels(photo_spacing, dpi)
        
        # Usable space (fully containing the filename area)
        usable_width = canvas_width - 2 * margin_px
        usable_height = canvas_height - 2 * margin_px - filename_area
        
        # Row/column counts (must fit usable space)
        cols = max(1, math.floor((usable_width + spacing_px) / (img_w + spacing_px)))
        rows = max(1, math.floor((usable_height + spacing_px) / (img_h + spacing_px)))
        
        # Reduce row count if content overflows
        max_rows = max(1, math.floor((usable_height + spacing_px) / (img_h + spacing_px)))
        if rows > max_rows:
            rows = max_rows
        
        # Total photo area size
        total_img_width = cols * img_w + (cols - 1) * spacing_px
        total_img_height = rows * img_h + (rows - 1) * spacing_px
        
        # Total content area size (incl. filename)
        content_width = total_img_width
        content_height = total_img_height + filename_area
        
        # Content start position on canvas (fully centered)
        start_x = margin_px + (canvas_width - 2 * margin_px - content_width) // 2
        start_y = margin_px + (canvas_height - 2 * margin_px - content_height) // 2
        
        # Photo start position within the content area
        img_start_x = start_x + (content_width - total_img_width) // 2
        img_start_y = start_y
        
        # Create new canvas
        canvas = Image.new("RGB", (canvas_width, canvas_height), (255, 255, 255))
        
        # Place images (stay inside the safe area)
        for r in range(rows):
            for c in range(cols):
                x = img_start_x + c * (img_w + spacing_px)
                y = img_start_y + r * (img_h + spacing_px)
                
                # Verify inside the safe area
                if (x >= margin_px and y >= margin_px and 
                    x + img_w <= canvas_width - margin_px and 
                    y + img_h <= start_y + total_img_height):
                    canvas.paste(img, (int(x), int(y)))
        
        # Add filename (centered)
        if font_size > 0:
            # Load font
            font = self.load_font(font, font_size)
            
            if font:
                draw = ImageDraw.Draw(canvas)
                
                # Text position (centered below the photo area)
                try:
                    # New Pillow API
                    left, top, right, bottom = font.getbbox(filename)
                    text_width = right - left
                    text_height = bottom - top
                except:
                    try:
                        # Old API
                        bbox = draw.textbbox((0, 0), filename, font=font)
                        text_width = bbox[2] - bbox[0]
                        text_height = bbox[3] - bbox[1]
                    except:
                        # Conservative estimate
                        text_width = len(filename) * font_size
                        text_height = font_size
                
                # Keep filename position inside the safe area
                text_x = start_x + (content_width - text_width) // 2
                text_y = start_y + total_img_height + cm_to_pixels(0.1, dpi)
                
                if text_x >= margin_px and text_x + text_width <= canvas_width - margin_px:
                    # Draw text
                    draw.text((text_x, text_y), filename, font=font, fill=(0, 0, 0))
        
        return (self.pil_to_tensor(canvas),)
    
    def calculate_best_layout(self, width_cm, height_cm, dpi, margin_cm, spacing_cm, font_size, img_w, img_h, filename_area=0):
        # Layout count in original orientation
        count_normal = self.calculate_layout_count(
            width_cm, height_cm, dpi, margin_cm, spacing_cm, 
            font_size, img_w, img_h, filename_area
        )
        # Layout count in landscape orientation
        count_landscape = self.calculate_layout_count(
            height_cm, width_cm, dpi, margin_cm, spacing_cm, 
            font_size, img_w, img_h, filename_area
        )
        
        return count_landscape > count_normal
    
    def calculate_layout_count(self, width_cm, height_cm, dpi, margin_cm, spacing_cm, font_size, img_w, img_h, filename_area=0):
        # Compute canvas size
        canvas_width = cm_to_pixels(width_cm, dpi)
        canvas_height = cm_to_pixels(height_cm, dpi)
        margin_px = cm_to_pixels(margin_cm, dpi)
        spacing_px = cm_to_pixels(spacing_cm, dpi)
        
        # Height of the filename area (if needed)
        filename_area_height = filename_area if font_size > 0 else 0
        
        # Compute usable space
        usable_width = canvas_width - 2 * margin_px
        usable_height = canvas_height - 2 * margin_px - filename_area_height
        
        # Compute row/column counts
        cols = max(1, math.floor((usable_width + spacing_px) / (img_w + spacing_px)))
        rows = max(1, math.floor((usable_height + spacing_px) / (img_h + spacing_px)))
        
        # Reduce row count if content overflows
        max_rows = max(1, math.floor((usable_height + spacing_px) / (img_h + spacing_px)))
        if rows > max_rows:
            rows = max_rows
        
        return cols * rows
    
    def tensor_to_pil(self, tensor):
        # 4D tensor to 3D
        if len(tensor.shape) == 4:
            tensor = tensor[0]
        # Convert to 0-255 ints
        tensor = tensor * 255.0
        tensor = tensor.clamp(0, 255)
        # Convert to numpy array
        array = tensor.cpu().numpy().astype(np.uint8)
        # Create PIL image
        return Image.fromarray(array)
    
    def pil_to_tensor(self, image):
        # Convert to numpy array
        array = np.array(image).astype(np.float32) / 255.0
        # Convert to tensor
        tensor = torch.from_numpy(array).unsqueeze(0)
        return tensor

NODE_CLASS_MAPPINGS = {
    "SingleImageLayoutNode": SingleImageLayoutNode
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SingleImageLayoutNode": "Goohai - Single-Size Layout"
}