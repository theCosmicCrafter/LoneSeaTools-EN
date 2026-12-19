import os
import torch
import numpy as np
from PIL import Image
import folder_paths
import math

class ChildrenStickerRound:
    """
    孤海定制-儿童贴拼版-圆
    """
    
    def __init__(self):
        pass
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "size": ("STRING", {"default": "2_5cm_63_sheets", "multiline": False}),
                "retain_transparent_channel": ("BOOLEAN", {"default": True}),
                "filename": ("STRING", {"default": "Child Sticker Collage", "multiline": False}),
                "save_path": ("STRING", {"default": "Child Sticker", "multiline": False}),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "process"
    CATEGORY = "💧 Goohai Toolbox/Layout"
    
    def process(self, image, size, keep_alpha_channel, filename, save_path):
        # Take only the first image
        if image.dim() == 4:
            image = image[0]
        
        # Convert Tensor to PIL image
        i = 255. * image.cpu().numpy()
        img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))
        
        # Define layout parameters
        layouts = {
            "2_5cm_63_sheets": {
                "image_size": 2.5,
                "canvas_size": (21, 29.7),
                "rows": 9,
                "cols": 7,
                "h_spacing": 0.1,
                "v_spacing": 0.4
            },
            "3_0cm_42_sheets": {
                "image_size": 3.0,
                "canvas_size": (21, 29.7),
                "rows": 7,
                "cols": 6,
                "h_spacing": 0.2,
                "v_spacing": 0.35
            },
            "3_5cm_35_sheets": {
                "image_size": 3.5,
                "canvas_size": (21, 29.7),
                "rows": 7,
                "cols": 5,
                "h_spacing": 0.3,
                "v_spacing": 0.25
            },
            "4_0cm_24_sheets": {
                "image_size": 4.0,
                "canvas_size": (21, 29.7),
                "rows": 6,
                "cols": 4,
                "h_spacing": 0.4,
                "v_spacing": 0.20
            },
            "5_0cm_15_sheets": {
                "image_size": 5.0,
                "canvas_size": (21, 29.7),
                "rows": 5,
                "cols": 3,
                "h_spacing": 0.5,
                "v_spacing": 0.20
            },
            "2_5cm_10_sheets": {
                "image_size": 2.5,
                "canvas_size": (21, 14.8),
                "rows": 2,
                "cols": 5,
                "h_spacing": 0.6,
                "v_spacing": 1.60
            }
        }
        
        # Check if input size is valid
        if size not in layouts:
            raise ValueError(f"Unsupported size: {size}. Please use one of the following: {list(layouts.keys())}")
        
        layout = layouts[size]
        
        # Convert centimeters to pixels (300 DPI) - use round for precise integer rounding
        cm_to_px = lambda cm: int(round(cm * 300 / 2.54))
        
        # Calculate image and canvas dimensions - strictly ensure correct size
        img_size_px = cm_to_px(layout["image_size"])
        canvas_width_px = cm_to_px(layout["canvas_size"][0])
        canvas_height_px = cm_to_px(layout["canvas_size"][1])
        h_spacing_px = cm_to_px(layout["h_spacing"])
        v_spacing_px = cm_to_px(layout["v_spacing"])
        
        # Verify A4 size (21x29.7cm@300dpi should be 2480×3508)
        if layout["canvas_size"] == (21, 29.7):
            assert canvas_width_px == 2480, f"Width should be 2480px, actual is {canvas_width_px}px"
            assert canvas_height_px == 3508, f"Height should be 3508px, actual is {canvas_height_px}px"
        
        # Resize image - use exact dimensions
        img = img.resize((img_size_px, img_size_px), Image.LANCZOS)
        
        # Create canvas - use precisely calculated dimensions
        if keep_alpha_channel:
            canvas_output = Image.new("RGBA", (canvas_width_px, canvas_height_px), (0, 0, 0, 0))
        else:
            canvas_output = Image.new("RGB", (canvas_width_px, canvas_height_px), (255, 255, 255))
        
        # Create canvas for saving (always RGBA transparent background)
        canvas_save = Image.new("RGBA", (canvas_width_px, canvas_height_px), (0, 0, 0, 0))
        
        # Calculate the total arrangement area width and height
        total_width = layout["cols"] * img_size_px + (layout["cols"] - 1) * h_spacing_px
        total_height = layout["rows"] * img_size_px + (layout["rows"] - 1) * v_spacing_px
        
        # Calculate the starting position (centered)
        start_x = max(0, (canvas_width_px - total_width) // 2)
        start_y = max(0, (canvas_height_px - total_height) // 2)
        
        # Arrange images to output canvas
        for row in range(layout["rows"]):
            for col in range(layout["cols"]):
                x = start_x + col * (img_size_px + h_spacing_px)
                y = start_y + row * (img_size_px + v_spacing_px)
                canvas_output.paste(img, (x, y), img if img.mode == 'RGBA' else None)
        
        # Arrange images to save canvas
        for row in range(layout["rows"]):
            for col in range(layout["cols"]):
                x = start_x + col * (img_size_px + h_spacing_px)
                y = start_y + row * (img_size_px + v_spacing_px)
                canvas_save.paste(img, (x, y), img if img.mode == 'RGBA' else None)
        
        # Convert back to Tensor - ensure dimensions match
        canvas_array = np.array(canvas_output).astype(np.float32) / 255.0
        canvas_tensor = torch.from_numpy(canvas_array).unsqueeze(0)
        
        # Process save path
        if not os.path.isabs(save_path):
            output_dir = folder_paths.get_output_directory()
            save_path = os.path.join(output_dir, save_path)
        
        # Ensure directory exists
        os.makedirs(save_path, exist_ok=True)
        
        # Process filename
        base_name, ext = os.path.splitext(filename)
        if not ext:
            ext = ".png"
        
        # Find available filename
        counter = 1
        final_filename = f"{base_name}{ext}"
        while os.path.exists(os.path.join(save_path, final_filename)):
            final_filename = f"{base_name}{counter:02d}{ext}"
            counter += 1
        
        # Completely lossless save (no compression parameters)
        canvas_save.save(
            os.path.join(save_path, final_filename), 
            "PNG", 
            dpi=(300, 300)
        )
        
        return (canvas_tensor,)

# Node registration
NODE_CLASS_MAPPINGS = {
    "儿童贴拼版-圆": ChildrenStickerRound
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "儿童贴拼版-圆": "Goohai Custom - Kids Collage - Round"
}
