import torch
import math
from PIL import Image, ImageDraw
import numpy as np
import nodes

class GH_18x6_Layout:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "canvas_width_mm": ("FLOAT", {"default": 180.0, "min": 10.0, "max": 1000.0, "step": 0.1, "round": 0.01}),
                "canvas_height_mm": ("FLOAT", {"default": 60.0, "min": 10.0, "max": 1000.0, "step": 0.1, "round": 0.01}),
                "DPI": ("INT", {"default": 350, "min": 72, "max": 3000, "step": 1}),
                "border_x": ("INT", {"default": 20, "min": 0, "max": 1000, "step": 1}),
                "border_y": ("INT", {"default": 20, "min": 0, "max": 1000, "step": 1}),
            },
            "optional": {
                "logo": ("IMAGE",),
            }
        }
    
    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "layout_images"
    CATEGORY = "💧 Goohai Toolbox/Layout"
    
    def mm_to_pixels(self, mm, dpi):
        """Convert millimeters to pixels"""
        return int(mm * dpi / 25.4)
    
    def layout_images(self, image, canvas_width_mm, canvas_height_mm, DPI, border_x, border_y, logo=None):
        # Convert units to pixels
        canvas_width_px = self.mm_to_pixels(canvas_width_mm, DPI)
        canvas_height_px = self.mm_to_pixels(canvas_height_mm, DPI)
        safe_margin_px = self.mm_to_pixels(5, DPI)  # 5mm safe margin
        img_spacing_px = self.mm_to_pixels(2, DPI)  # 2mm image spacing
        border_length_px = self.mm_to_pixels(3, DPI)  # 3mm right-angle border length
        border_line_width = 1  # 1-pixel border
        
        # Create blank canvas
        canvas = Image.new('RGB', (canvas_width_px, canvas_height_px), color='white')
        
        # Get input image (take only the first one)
        if len(image.shape) == 4:  # Batch processing dimension
            input_img = image[0]
        else:
            input_img = image
            
        # Tensor to PIL image
        input_img_np = input_img.cpu().numpy()
        if input_img_np.shape[0] == 3:  # Channels first
            input_img_np = input_img_np.transpose(1, 2, 0)
        
        input_img_pil = Image.fromarray((input_img_np * 255).astype(np.uint8))
        img_width, img_height = input_img_pil.size
        
        # Process Logo
        logo_width_px = 0
        logo_height_px = 0
        logo_resized = None
        
        if logo is not None:
            # Get logo image
            if len(logo.shape) == 4:
                logo_img = logo[0]
            else:
                logo_img = logo
                
            # Convert Logo tensor to PIL image
            logo_img_np = logo_img.cpu().numpy()
            if logo_img_np.shape[0] == 3:
                logo_img_np = logo_img_np.transpose(1, 2, 0)
            
            logo_img_pil = Image.fromarray((logo_img_np * 255).astype(np.uint8))
            
            # Logo target size
            logo_width_px = self.mm_to_pixels(12, DPI)
            logo_height_px = self.mm_to_pixels(50, DPI)
            
            # Adjust Logo size
            logo_resized = logo_img_pil.resize((logo_width_px, logo_height_px), Image.LANCZOS)
        
        # Calculate available width
        available_width = canvas_width_px - 2 * safe_margin_px
        
        if logo_resized is not None:
            # Case with Logo
            # Calculate number of images that can be placed (deduct logo width and spacing between logo and image)
            available_width_only_image = available_width - logo_width_px - img_spacing_px
            max_images = 1
            if img_width + img_spacing_px <= available_width_only_image:
                max_images = int((available_width_only_image + img_spacing_px) / (img_width + img_spacing_px))
            
            # Calculate the total width
            total_width = logo_width_px + img_spacing_px + max_images * img_width + (max_images - 1) * img_spacing_px
            
            # Calculate the starting x position (horizontally centered)
            start_x = (canvas_width_px - total_width) // 2
            current_x = start_x
            
            # Draw Logo
            logo_y = (canvas_height_px - logo_height_px) // 2
            canvas.paste(logo_resized, (current_x, logo_y))
            current_x += logo_width_px + img_spacing_px
            
            # Draw multiple images
            for i in range(max_images):
                img_y = (canvas_height_px - img_height) // 2
                canvas.paste(input_img_pil, (current_x, img_y))
                current_x += img_width + img_spacing_px
        else:
            # When there is no Logo
            # Calculate number of images that can be placed
            max_images = 1
            if img_width + img_spacing_px <= available_width:
                max_images = int((available_width + img_spacing_px) / (img_width + img_spacing_px))
            
            # Calculate the total width
            total_width = max_images * img_width + (max_images - 1) * img_spacing_px
            
            # Calculate the starting x position (horizontally centered)
            start_x = (canvas_width_px - total_width) // 2
            current_x = start_x
            
            # Draw multiple images
            for i in range(max_images):
                img_y = (canvas_height_px - img_height) // 2
                canvas.paste(input_img_pil, (current_x, img_y))
                current_x += img_width + img_spacing_px
        
        # Add right-angled border
        draw = ImageDraw.Draw(canvas)
        
        # Top-left right angle
        draw.line([(border_x, border_y), (border_x + border_length_px, border_y)], fill="green", width=border_line_width)
        draw.line([(border_x, border_y), (border_x, border_y + border_length_px)], fill="green", width=border_line_width)
        
        # Top-right right angle
        draw.line([(canvas_width_px - border_x, border_y), (canvas_width_px - border_x - border_length_px, border_y)], fill="green", width=border_line_width)
        draw.line([(canvas_width_px - border_x, border_y), (canvas_width_px - border_x, border_y + border_length_px)], fill="green", width=border_line_width)
        
        # Bottom-left right angle
        draw.line([(border_x, canvas_height_px - border_y), (border_x + border_length_px, canvas_height_px - border_y)], fill="green", width=border_line_width)
        draw.line([(border_x, canvas_height_px - border_y), (border_x, canvas_height_px - border_y - border_length_px)], fill="green", width=border_line_width)
        
        # Bottom-right right angle
        draw.line([(canvas_width_px - border_x, canvas_height_px - border_y), (canvas_width_px - border_x - border_length_px, canvas_height_px - border_y)], fill="green", width=border_line_width)
        draw.line([(canvas_width_px - border_x, canvas_height_px - border_y), (canvas_width_px - border_x, canvas_height_px - border_y - border_length_px)], fill="green", width=border_line_width)
        
        # Convert PIL image back to tensor
        canvas_np = np.array(canvas).astype(np.float32) / 255.0
        canvas_tensor = torch.from_numpy(canvas_np)[None,]
        
        return (canvas_tensor,)

# Node mapping code
NODE_CLASS_MAPPINGS = {
    "GH_18x6_Layout": GH_18x6_Layout
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GH_18x6_Layout": "Goohai Custom - Xie Xuzhong Layout"
}
