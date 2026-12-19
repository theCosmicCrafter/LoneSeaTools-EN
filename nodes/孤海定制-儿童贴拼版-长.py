import torch
import numpy as np
from PIL import Image
import math
import nodes
import os

# Unit conversion function
def cm_to_pixels(cm, dpi=300):
    return int(cm * dpi / 2.54 + 0.5)

# Layout helper function
def create_collage(canvas_width_px, canvas_height_px, rows, cols, 
                   total_width_cm, total_height_cm, image, target_width_cm):
    # Calculate the target width (pixels)
    target_width_px = cm_to_pixels(target_width_cm)
    
    # Scale image proportionally
    w, h = image.size
    aspect_ratio = h / w
    target_height_px = int(target_width_px * aspect_ratio)
    resized_img = image.resize((target_width_px, target_height_px), Image.LANCZOS)
    
    # Calculate the total size of the grid (pixels)
    grid_width_px = cm_to_pixels(total_width_cm)
    grid_height_px = cm_to_pixels(total_height_cm)
    
    # Calculate available space (subtract space occupied by images)
    available_width = grid_width_px - cols * target_width_px
    available_height = grid_height_px - rows * target_height_px
    
    # Calculate spacing
    spacing_x = available_width // (cols - 1) if cols > 1 else 0
    spacing_y = available_height // (rows - 1) if rows > 1 else 0
    
    # Create grid image
    grid = Image.new("RGBA", (grid_width_px, grid_height_px), (0, 0, 0, 0))
    
    # Paste all images
    for row in range(rows):
        for col in range(cols):
            x = col * (target_width_px + spacing_x)
            y = row * (target_height_px + spacing_y)
            grid.paste(resized_img, (x, y), resized_img)
    
    # Center grid
    result = Image.new("RGBA", (canvas_width_px, canvas_height_px), (0, 0, 0, 0))
    x_offset = (canvas_width_px - grid.width) // 2
    y_offset = (canvas_height_px - grid.height) // 2
    result.paste(grid, (x_offset, y_offset))
    
    return result

class ChildrenCollageNode:
    def __init__(self):
        pass
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "layout": ("STRING", {"multiline": False, "default": "small_size_78_stickers"}),
                "retain_transparent_channel": ("BOOLEAN", {"default": True}),
                "filename": ("STRING", {"multiline": False, "default": "Child Sticker Collage"}),
                "save_path": ("STRING", {"multiline": False, "default": "output/Layout"}),
            }
        }
    
    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "layout_images"
    CATEGORY = "💧 Goohai Toolbox/Layout"
    
    def layout_images(self, image, layout, keep_alpha_channel, filename, save_path):
        # Take only the first image in the batch
        img_tensor = image[0]
        img_pil = Image.fromarray(np.clip(255. * img_tensor.cpu().numpy(), 0, 255).astype(np.uint8))
        
        # Handle different layouts based on layout name
        result = None
        # Record canvas size (cm) for DPI settings
        canvas_width_cm = 21.0
        canvas_height_cm = 29.7
        
        if layout == "small_size_78_stickers":
            canvas_width_px = cm_to_pixels(21)
            canvas_height_px = cm_to_pixels(29.7)
            result = create_collage(canvas_width_px, canvas_height_px, 
                                    13, 6, 18, 23, img_pil, 2.8)
            
        elif layout == "medium_size_60_sheets":
            canvas_width_px = cm_to_pixels(21)
            canvas_height_px = cm_to_pixels(29.7)
            result = create_collage(canvas_width_px, canvas_height_px, 
                                    12, 5, 18, 23, img_pil, 3.4)
            
        elif layout == "large_size_44_stickers":
            canvas_width_px = cm_to_pixels(21)
            canvas_height_px = cm_to_pixels(29.7)
            result = create_collage(canvas_width_px, canvas_height_px, 
                                    11, 4, 18, 26, img_pil, 4.3)
            
        elif layout == "extra_large_30_sheets":
            canvas_width_px = cm_to_pixels(21)
            canvas_height_px = cm_to_pixels(29.7)
            result = create_collage(canvas_width_px, canvas_height_px, 
                                    10, 3, 17.5, 27.4, img_pil, 5.5)
            
        elif layout == "extra_large_20_sheets":
            canvas_width_px = cm_to_pixels(29.7)
            canvas_height_px = cm_to_pixels(21)
            canvas_width_cm = 29.7
            canvas_height_cm = 21.0
            result = create_collage(canvas_width_px, canvas_height_px, 
                                    5, 4, 27, 18, img_pil, 6.5)
            
        elif layout == "small_pack_small_36_sheets":
            canvas_width_px = cm_to_pixels(21)
            canvas_height_px = cm_to_pixels(14.8)
            canvas_height_cm = 14.8
            result = create_collage(canvas_width_px, canvas_height_px, 
                                    6, 6, 18, 10, img_pil, 2.8)
            
        elif layout == "small_pack_medium_30_sheets":
            canvas_width_px = cm_to_pixels(21)
            canvas_height_px = cm_to_pixels(14.8)
            canvas_height_cm = 14.8
            result = create_collage(canvas_width_px, canvas_height_px, 
                                    6, 5, 18, 11, img_pil, 3.4)
            
        elif layout == "small_pack_large_20_sheets":
            canvas_width_px = cm_to_pixels(21)
            canvas_height_px = cm_to_pixels(14.8)
            canvas_height_cm = 14.8
            result = create_collage(canvas_width_px, canvas_height_px, 
                                    5, 4, 18, 11, img_pil, 4.3)
            
        elif layout == "combo_large_24_medium_30":
            canvas_width_px = cm_to_pixels(21)
            canvas_height_px = cm_to_pixels(29.7)
            
            # Upper part - Large size
            big_width_px = cm_to_pixels(4.3)
            big_img = img_pil.copy()
            big_img = big_img.resize((big_width_px, int(img_pil.height * big_width_px / img_pil.width)), Image.LANCZOS)
            
            # Upper part grid (6 rows 4 columns)
            top_grid = Image.new("RGBA", (cm_to_pixels(18), cm_to_pixels(14.5)), (0, 0, 0, 0))
            top_grid_rows, top_grid_cols = 6, 4
            top_target_width_px = cm_to_pixels(4.3)
            top_target_height_px = int(img_pil.height * top_target_width_px / img_pil.width)
            top_spacing_x = (top_grid.width - top_grid_cols * top_target_width_px) // (top_grid_cols - 1)
            top_spacing_y = (top_grid.height - top_grid_rows * top_target_height_px) // (top_grid_rows - 1)
            
            for row in range(top_grid_rows):
                for col in range(top_grid_cols):
                    x = col * (top_target_width_px + top_spacing_x)
                    y = row * (top_target_height_px + top_spacing_y)
                    big_img_copy = big_img.copy()
                    big_img_copy = big_img_copy.resize((top_target_width_px, top_target_height_px), Image.LANCZOS)
                    top_grid.paste(big_img_copy, (x, y), big_img_copy)
            
            # Lower part - Medium size
            mid_width_px = cm_to_pixels(3.4)
            mid_img = img_pil.copy()
            mid_img = mid_img.resize((mid_width_px, int(img_pil.height * mid_width_px / img_pil.width)), Image.LANCZOS)
            
            # Lower part grid (6 rows 5 columns)
            bottom_grid = Image.new("RGBA", (cm_to_pixels(18), cm_to_pixels(12)), (0, 0, 0, 0))
            bottom_grid_rows, bottom_grid_cols = 6, 5
            bottom_target_width_px = cm_to_pixels(3.4)
            bottom_target_height_px = int(img_pil.height * bottom_target_width_px / img_pil.width)
            bottom_spacing_x = (bottom_grid.width - bottom_grid_cols * bottom_target_width_px) // (bottom_grid_cols - 1)
            bottom_spacing_y = (bottom_grid.height - bottom_grid_rows * bottom_target_height_px) // (bottom_grid_rows - 1)
            
            for row in range(bottom_grid_rows):
                for col in range(bottom_grid_cols):
                    x = col * (bottom_target_width_px + bottom_spacing_x)
                    y = row * (bottom_target_height_px + bottom_spacing_y)
                    mid_img_copy = mid_img.copy()
                    mid_img_copy = mid_img_copy.resize((bottom_target_width_px, bottom_target_height_px), Image.LANCZOS)
                    bottom_grid.paste(mid_img_copy, (x, y), mid_img_copy)
            
            # Merge two parts
            composite_grid = Image.new("RGBA", (canvas_width_px, canvas_height_px), (0, 0, 0, 0))
            space_px = cm_to_pixels(0.7)
            
            # Calculate vertically centered position
            total_height = top_grid.height + bottom_grid.height + space_px
            start_y = (composite_grid.height - total_height) // 2
            
            # Paste horizontally centered
            composite_grid.paste(
                top_grid, 
                ((composite_grid.width - top_grid.width) // 2, start_y)
            )
            composite_grid.paste(
                bottom_grid, 
                ((composite_grid.width - bottom_grid.width) // 2, 
                 start_y + top_grid.height + space_px)
            )
            
            result = composite_grid
            
        elif layout == "combo_large_16_medium_20_small_24":
            canvas_width_px = cm_to_pixels(21)
            canvas_height_px = cm_to_pixels(29.7)
            
            # Upper part - Small size
            small_width_px = cm_to_pixels(2.8)
            small_img = img_pil.copy()
            small_img = small_img.resize((small_width_px, int(img_pil.height * small_width_px / img_pil.width)), Image.LANCZOS)
            
            # Upper part grid (4 rows 6 columns)
            top_grid = Image.new("RGBA", (cm_to_pixels(18.5), cm_to_pixels(6.5)), (0, 0, 0, 0))
            top_grid_rows, top_grid_cols = 4, 6
            top_target_width_px = cm_to_pixels(2.8)
            top_target_height_px = int(img_pil.height * top_target_width_px / img_pil.width)
            top_spacing_x = (top_grid.width - top_grid_cols * top_target_width_px) // (top_grid_cols - 1)
            top_spacing_y = (top_grid.height - top_grid_rows * top_target_height_px) // (top_grid_rows - 1)
            
            for row in range(top_grid_rows):
                for col in range(top_grid_cols):
                    x = col * (top_target_width_px + top_spacing_x)
                    y = row * (top_target_height_px + top_spacing_y)
                    small_img_copy = small_img.copy()
                    small_img_copy = small_img_copy.resize((top_target_width_px, top_target_height_px), Image.LANCZOS)
                    top_grid.paste(small_img_copy, (x, y), small_img_copy)
            
            # Middle part - Medium size
            mid_width_px = cm_to_pixels(3.4)
            mid_img = img_pil.copy()
            mid_img = mid_img.resize((mid_width_px, int(img_pil.height * mid_width_px / img_pil.width)), Image.LANCZOS)
            
            # Middle part grid (4 rows 5 columns)
            mid_grid = Image.new("RGBA", (cm_to_pixels(18.5), cm_to_pixels(7.6)), (0, 0, 0, 0))
            mid_grid_rows, mid_grid_cols = 4, 5
            mid_target_width_px = cm_to_pixels(3.4)
            mid_target_height_px = int(img_pil.height * mid_target_width_px / img_pil.width)
            mid_spacing_x = (mid_grid.width - mid_grid_cols * mid_target_width_px) // (mid_grid_cols - 1)
            mid_spacing_y = (mid_grid.height - mid_grid_rows * mid_target_height_px) // (mid_grid_rows - 1)
            
            for row in range(mid_grid_rows):
                for col in range(mid_grid_cols):
                    x = col * (mid_target_width_px + mid_spacing_x)
                    y = row * (mid_target_height_px + mid_spacing_y)
                    mid_img_copy = mid_img.copy()
                    mid_img_copy = mid_img_copy.resize((mid_target_width_px, mid_target_height_px), Image.LANCZOS)
                    mid_grid.paste(mid_img_copy, (x, y), mid_img_copy)
            
            # Lower part - Large size
            big_width_px = cm_to_pixels(4.3)
            big_img = img_pil.copy()
            big_img = big_img.resize((big_width_px, int(img_pil.height * big_width_px / img_pil.width)), Image.LANCZOS)
            
            # Lower part grid (4 rows 4 columns)
            bottom_grid = Image.new("RGBA", (cm_to_pixels(18.5), cm_to_pixels(9.2)), (0, 0, 0, 0))
            bottom_grid_rows, bottom_grid_cols = 4, 4
            bottom_target_width_px = cm_to_pixels(4.3)
            bottom_target_height_px = int(img_pil.height * bottom_target_width_px / img_pil.width)
            bottom_spacing_x = (bottom_grid.width - bottom_grid_cols * bottom_target_width_px) // (bottom_grid_cols - 1)
            bottom_spacing_y = (bottom_grid.height - bottom_grid_rows * bottom_target_height_px) // (bottom_grid_rows - 1)
            
            for row in range(bottom_grid_rows):
                for col in range(bottom_grid_cols):
                    x = col * (bottom_target_width_px + bottom_spacing_x)
                    y = row * (bottom_target_height_px + bottom_spacing_y)
                    big_img_copy = big_img.copy()
                    big_img_copy = big_img_copy.resize((bottom_target_width_px, bottom_target_height_px), Image.LANCZOS)
                    bottom_grid.paste(big_img_copy, (x, y), big_img_copy)
            
            # Merge three parts
            composite_grid = Image.new("RGBA", (canvas_width_px, canvas_height_px), (0, 0, 0, 0))
            space_px = cm_to_pixels(0.6)
            
            # Calculate vertically centered position
            total_height = top_grid.height + mid_grid.height + bottom_grid.height + 2 * space_px
            start_y = (composite_grid.height - total_height) // 2
            
            # Paste horizontally centered
            composite_grid.paste(
                top_grid, 
                ((composite_grid.width - top_grid.width) // 2, start_y)
            )
            composite_grid.paste(
                mid_grid, 
                ((composite_grid.width - mid_grid.width) // 2, 
                 start_y + top_grid.height + space_px)
            )
            composite_grid.paste(
                bottom_grid, 
                ((composite_grid.width - bottom_grid.width) // 2, 
                 start_y + top_grid.height + space_px + mid_grid.height + space_px)
            )
            
            result = composite_grid
            
        else:
            # Default blank image
            canvas_width_px = cm_to_pixels(21)
            canvas_height_px = cm_to_pixels(29.7)
            result = Image.new("RGBA", (canvas_width_px, canvas_height_px), (0, 0, 0, 0))
        
        # Auto-save image (always save as RGBA PNG, DPI=300)
        if save_path.strip() != "":
            # Convert path separators based on OS
            save_path = save_path.replace("/", os.path.sep).replace("\\", os.path.sep)
            
            # Create directory (if not exists)
            os.makedirs(save_path, exist_ok=True)
            
            # Process filename (ensure it ends with .png)
            base_filename = filename.strip()
            if not base_filename:
                base_filename = "Child Sticker Collage"
            
            # Remove possible extension
            if base_filename.lower().endswith('.png'):
                base_filename = base_filename[:-4]
            
            # Generate non-duplicate filenames
            serial_number = 1
            while True:
                if serial_number == 1:
                    full_path = os.path.join(save_path, f"{base_filename}.png")
                else:
                    full_path = os.path.join(save_path, f"{base_filename}{serial_number:02d}.png")
                
                if not os.path.exists(full_path):
                    break
                serial_number += 1
            
            # Save image (always RGBA mode, DPI=300)
            # Calculate DPI metadata (based on canvas size)
            x_dpi = int(300)
            y_dpi = int(300)
            
            # Save image and set DPI
            result.save(full_path, "PNG", dpi=(x_dpi, y_dpi))
        
        # Process alpha channel (only affects output, not saving)
        if not keep_alpha_channel:
            background = Image.new("RGB", result.size, (255, 255, 255))
            background.paste(result, mask=result.split()[3])  # Use alpha channel as mask
            result = background
        
        # Convert to ComfyUI image format
        result = np.array(result).astype(np.float32) / 255.0
        result = torch.from_numpy(result)[None,]
        return (result,)

# Node registration
NODE_CLASS_MAPPINGS = {
    "孤海定制-儿童贴拼版-长": ChildrenCollageNode
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海定制-儿童贴拼版-长": "Goohai Custom - Kids Collage - Long"
}
