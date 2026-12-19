import os
import numpy as np
import torch
from PIL import Image, ImageOps
from nodes import SaveImage

class ChildPhotoLayoutNode:
    def __init__(self):
        self.dpi = 300
        self.output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'output')
        os.makedirs(self.output_dir, exist_ok=True)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "layout": ("STRING", {"default": ""}),
                "preserve_alpha": ("BOOLEAN", {"default": True}),
                "filename": ("STRING", {"default": "child_photo_layout"}),
                "save_path": ("STRING", {"default": ""}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "layout_images"
    CATEGORY = "💧 Goohai Toolbox/Layout"

    def cm_to_px(self, cm):
        return int(cm * self.dpi / 2.54 + 0.5)

    def layout_images(self, image, layout, preserve_alpha, filename, save_path):
        # Process only the first image
        img_tensor = image[0].unsqueeze(0)
        img_np = img_tensor.numpy()[0] * 255.0
        img_pil = Image.fromarray(img_np.astype(np.uint8), 'RGBA')
        
        # Default canvas settings
        canvas_width_px = self.cm_to_px(21.0)
        canvas_height_px = self.cm_to_px(29.7)
        bg_color = (0, 0, 0, 0)  # Transparent background
        
        # Process different layouts
        if layout == "1_inch_42_sheets":
            # 1-inch 42-sheet layout
            photo_height_cm = 3.5
            rows, cols = 7, 6
            h_spacing_cm, v_spacing_cm = 0.28, 0.28
            canvas = self.process_layout(img_pil, photo_height_cm, rows, cols, 
                                        h_spacing_cm, v_spacing_cm, 
                                        canvas_width_px, canvas_height_px, bg_color)
        elif layout == "1_inch_49_sheets":
            # 1-inch 49-sheet layout
            photo_height_cm = 3.5
            rows, cols = 7, 7
            h_spacing_cm, v_spacing_cm = 0.25, 0.25
            canvas = self.process_layout(img_pil, photo_height_cm, rows, cols, 
                                        h_spacing_cm, v_spacing_cm, 
                                        canvas_width_px, canvas_height_px, bg_color)
        elif layout == "2_inch_25_sheets":
            # 2-inch 25-sheet layout
            photo_height_cm = 5.0
            rows, cols = 5, 5
            h_spacing_cm, v_spacing_cm = 0.20, 0.28
            canvas = self.process_layout(img_pil, photo_height_cm, rows, cols, 
                                        h_spacing_cm, v_spacing_cm, 
                                        canvas_width_px, canvas_height_px, bg_color)
        elif layout == "3_inch_9_sheets":
            # 3-inch 9-sheet layout
            photo_height_cm = 8.5
            rows, cols = 3, 3
            h_spacing_cm, v_spacing_cm = 0.40, 0.50
            canvas = self.process_layout(img_pil, photo_height_cm, rows, cols, 
                                        h_spacing_cm, v_spacing_cm, 
                                        canvas_width_px, canvas_height_px, bg_color)
        elif layout == "1_inch_18_sheets_2_inch_15_sheets":
            # Layout blending
            canvas = Image.new("RGBA", (canvas_width_px, canvas_height_px), bg_color)
            
            # Upper part: 1-inch 18 sheets
            top_photo_height_cm = 3.5
            top_rows, top_cols = 3, 6
            top_v_spacing_cm = 0.36
            top_section_height = self.cm_to_px(top_photo_height_cm) * top_rows + self.cm_to_px(top_v_spacing_cm) * (top_rows - 1)
            
            top_canvas = self.process_layout(img_pil, top_photo_height_cm, top_rows, top_cols,
                                             0, top_v_spacing_cm,
                                             canvas_width_px, top_section_height, bg_color,
                                             total_width_cm=18)
            
            # Lower part: 2-inch 15 sheets
            bottom_photo_height_cm = 5.0
            bottom_rows, bottom_cols = 3, 5
            bottom_v_spacing_cm = 0.36
            bottom_section_height = self.cm_to_px(bottom_photo_height_cm) * bottom_rows + self.cm_to_px(bottom_v_spacing_cm) * (bottom_rows - 1)
            
            bottom_canvas = self.process_layout(img_pil, bottom_photo_height_cm, bottom_rows, bottom_cols,
                                               0, bottom_v_spacing_cm,
                                               canvas_width_px, bottom_section_height, bg_color,
                                               total_width_cm=18)
            
            # Merge two parts (add 0.36cm vertical spacing)
            vertical_spacing_px = self.cm_to_px(0.36)
            total_height = top_section_height + bottom_section_height + vertical_spacing_px
            top_offset = (canvas_height_px - total_height) // 2
            canvas.paste(top_canvas, (0, top_offset))
            canvas.paste(bottom_canvas, (0, top_offset + top_section_height + vertical_spacing_px))
        elif layout == "small_pack_1_inch_14_sheets":
            # Small portion 1-inch 14 photos
            canvas_width_px = self.cm_to_px(21.0)
            canvas_height_px = self.cm_to_px(14.8)
            photo_height_cm = 3.5
            rows, cols = 2, 7
            h_spacing_cm, v_spacing_cm = 0.22, 1.0
            canvas = self.process_layout(img_pil, photo_height_cm, rows, cols, 
                                        h_spacing_cm, v_spacing_cm, 
                                        canvas_width_px, canvas_height_px, bg_color)
        elif layout == "small_pack_1_inch_21_sheets":
            # Small portion 1-inch 21 photos
            canvas_width_px = self.cm_to_px(21.0)
            canvas_height_px = self.cm_to_px(14.8)
            photo_height_cm = 3.5
            rows, cols = 3, 7
            h_spacing_cm, v_spacing_cm = 0.22, 0.25
            canvas = self.process_layout(img_pil, photo_height_cm, rows, cols, 
                                        h_spacing_cm, v_spacing_cm, 
                                        canvas_width_px, canvas_height_px, bg_color)
        elif layout == "small_pack_2_inch_10_sheets":
            # Small portion 2-inch 10 photos
            canvas_width_px = self.cm_to_px(21.0)
            canvas_height_px = self.cm_to_px(14.8)
            photo_height_cm = 5.0
            rows, cols = 2, 5
            h_spacing_cm, v_spacing_cm = 0.30, 0.80
            canvas = self.process_layout(img_pil, photo_height_cm, rows, cols, 
                                        h_spacing_cm, v_spacing_cm, 
                                        canvas_width_px, canvas_height_px, bg_color)
        elif layout == "small_pack_1_inch_7_sheets_2_inch_5_sheets":
            # Small portion mixed layout
            canvas_width_px = self.cm_to_px(21.0)
            canvas_height_px = self.cm_to_px(14.8)
            section_spacing_px = self.cm_to_px(1.25)
            canvas = Image.new("RGBA", (canvas_width_px, canvas_height_px), bg_color)
            
            # Upper part: 1-inch 7 sheets
            top_photo_height_cm = 3.5
            top_rows, top_cols = 1, 7
            top_section_height = self.cm_to_px(top_photo_height_cm)
            
            top_canvas = self.process_layout(img_pil, top_photo_height_cm, top_rows, top_cols,
                                             0, 0,
                                             canvas_width_px, top_section_height, bg_color,
                                             total_width_cm=18.5)
            
            # Lower part: 2-inch 5 sheets
            bottom_photo_height_cm = 5.0
            bottom_rows, bottom_cols = 1, 5
            bottom_section_height = self.cm_to_px(bottom_photo_height_cm)
            
            bottom_canvas = self.process_layout(img_pil, bottom_photo_height_cm, bottom_rows, bottom_cols,
                                               0, 0,
                                               canvas_width_px, bottom_section_height, bg_color,
                                               total_width_cm=18.5)
            
            # Merge two parts
            content_height = top_section_height + bottom_section_height + section_spacing_px
            top_offset = (canvas_height_px - content_height) // 2
            canvas.paste(top_canvas, (0, top_offset))
            canvas.paste(bottom_canvas, (0, top_offset + top_section_height + section_spacing_px))
        else:
            raise ValueError(f"Unknown layout: {layout}")
        
        # Auto-save image (always save as transparent PNG with .png suffix)
        if not filename.lower().endswith('.png'):
            filename += '.png'
        save_fullpath = os.path.join(save_path, filename) if save_path else os.path.join(self.output_dir, filename)
        save_dir = os.path.dirname(save_fullpath)
        os.makedirs(save_dir, exist_ok=True)
        canvas.save(save_fullpath, dpi=(self.dpi, self.dpi), format="PNG")
        
        # Process output image based on switch
        if not preserve_alpha:
            # Create white background RGB image
            white_bg = Image.new("RGB", canvas.size, (255, 255, 255))
            white_bg.paste(canvas, (0, 0), canvas.split()[3])  # Use alpha channel as mask
            canvas = white_bg
        
        # Convert to ComfyUI image format
        out_img = np.array(canvas).astype(np.float32) / 255.0
        out_img = torch.from_numpy(out_img).unsqueeze(0)
        
        return (out_img,)
    
    def process_layout(self, img_pil, photo_height_cm, rows, cols, h_spacing_cm, v_spacing_cm,
                      canvas_width, canvas_height, bg_color, total_width_cm=None):
        # Create canvas
        canvas = Image.new("RGBA", (canvas_width, canvas_height), bg_color)
        
        # Calculate the photo size (pixels)
        photo_height_px = self.cm_to_px(photo_height_cm)
        w_percent = photo_height_px / img_pil.height
        photo_width_px = int(img_pil.width * w_percent)
        
        # Scale photo proportionally
        resized_photo = img_pil.resize((photo_width_px, photo_height_px), Image.LANCZOS)
        
        # Calculate spacing (pixels)
        h_spacing_px = self.cm_to_px(h_spacing_cm) if total_width_cm is None else 0
        v_spacing_px = self.cm_to_px(v_spacing_cm)
        
        # Calculate the horizontal spacing (special handling for mixed layout)
        if total_width_cm is not None:
            total_width_px = self.cm_to_px(total_width_cm)
            available_width = total_width_px
            cell_width = photo_width_px
            spacing_count = cols - 1
            h_spacing_px = max(0, (available_width - cols * cell_width) // spacing_count) if spacing_count > 0 else 0
        
        # Calculate the total size of the grid
        grid_width = cols * photo_width_px + (cols - 1) * h_spacing_px
        grid_height = rows * photo_height_px + (rows - 1) * v_spacing_px
        
        # Calculate the starting position (centered)
        start_x = (canvas_width - grid_width) // 2
        start_y = (canvas_height - grid_height) // 2
        
        # Arrange photos
        for row in range(rows):
            for col in range(cols):
                x = start_x + col * (photo_width_px + h_spacing_px)
                y = start_y + row * (photo_height_px + v_spacing_px)
                canvas.paste(resized_photo, (x, y), resized_photo)
        
        return canvas

# Node registration
NODE_CLASS_MAPPINGS = {
    "ChildPhotoLayoutNode": ChildPhotoLayoutNode
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ChildPhotoLayoutNode": "Goohai Custom - Kids Collage - Square"
}
