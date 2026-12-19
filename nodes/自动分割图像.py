import os
import re
import numpy as np
from PIL import Image
import torch
import folder_paths

def auto_crop_image(image):
    img = image.convert("RGB")
    img_array = np.array(img)
    
    # Detect background color (take colors from four corners)
    corners = [
        img_array[0, 0], 
        img_array[0, -1], 
        img_array[-1, 0], 
        img_array[-1, -1]
    ]
    bg_color = np.median(corners, axis=0)
    
    # Define color difference threshold
    threshold = 30
    
    # Upper boundary
    top = 0
    for row in img_array:
        if np.any(np.abs(row - bg_color) > threshold):
            break
        top += 1
    
    # Lower boundary
    bottom = img_array.shape[0] - 1
    for row in reversed(img_array):
        if np.any(np.abs(row - bg_color) > threshold):
            break
        bottom -= 1
    
    # Left boundary
    left = 0
    for col in img_array.transpose(1, 0, 2):
        if np.any(np.abs(col - bg_color) > threshold):
            break
        left += 1
    
    # Right boundary
    right = img_array.shape[1] - 1
    for col in reversed(img_array.transpose(1, 0, 2)):
        if np.any(np.abs(col - bg_color) > threshold):
            break
        right -= 1
    
    return img.crop((left, top, right+1, bottom+1))

class GuHaiAutoImageSplit:
    CATEGORY = "💧 Goohai Toolbox/Image"
    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("Segment image",)
    FUNCTION = "split_image"

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "save_directory": ("STRING", {"default": "output"}),
                "horizontal_count": ("INT", {"default": 4, "min": 1}),
                "vertical_count": ("INT", {"default": 2, "min": 1}),
                "remove_canvas_edges": ("BOOLEAN", {"default": True}),
                "remove_stroke": ("INT", {"default": 0, "min": 0}),
                "filename_prefix": ("STRING", {"default": "Goohai Image Segmentation_"}),
                "save_format": (["PNG", "JPG"], {"default": "PNG"}),
            }
        }

    def split_image(self, image, save_dir, horizontal_count, vertical_count, remove_canvas_edge, remove_stroke, filename_prefix, save_format):
        # Process empty filename prefix
        if not filename_prefix.strip():
            filename_prefix = "Goohai Image Segmentation_"
        
        # Tensor to PIL image
        img_tensor = image[0].cpu().numpy()
        img_array = np.clip(img_tensor * 255.0, 0, 255).astype(np.uint8)
        img = Image.fromarray(img_array)
        
        # Process image based on switch
        if remove_canvas_edge:
            processed_img = auto_crop_image(img)
        else:
            processed_img = img  # Use original image directly
        
        img_width, img_height = processed_img.size
        
        # Calculate chunk size
        tile_width = img_width // horizontal_count
        tile_height = img_height // vertical_count
        
        # Create save directory
        full_path = os.path.join(folder_paths.get_output_directory(), save_dir)
        os.makedirs(full_path, exist_ok=True)
        
        # Process save format
        format_map = {
            "JPG": ("JPEG", "jpg"),
            "PNG": ("PNG", "png")
        }
        save_format, ext = format_map[save_format]
        save_args = {"format": save_format}
        if save_format == "JPEG":
            save_args["quality"] = 95
        
        # Get max number of existing files
        max_counter = 0
        pattern = re.compile(rf"^{re.escape(filename_prefix)}(\d{{2,}})\.{ext}$", re.IGNORECASE)
        for filename in os.listdir(full_path):
            match = pattern.match(filename)
            if match:
                current_num = int(match.group(1))
                if current_num > max_counter:
                    max_counter = current_num
        
        # Split and save image
        output_images = []
        counter = max_counter + 1
        for y in range(vertical_count):
            for x in range(horizontal_count):
                # Calculate original chunk position
                left = x * tile_width
                upper = y * tile_height
                right = left + tile_width
                lower = upper + tile_height
                
                # Crop original chunks
                tile = processed_img.crop((left, upper, right, lower))
                
                # Apply stroke removal
                if remove_stroke > 0:
                    w, h = tile.size
                    # Ensure cropped dimensions are valid
                    trim_size = min(remove_stroke, w//2-1, h//2-1)
                    if trim_size > 0:
                        tile = tile.crop((
                            trim_size,
                            trim_size,
                            w - trim_size,
                            h - trim_size
                        ))
                
                # Convert mode compatible with JPG
                if save_format == "JPEG" and tile.mode in ("RGBA", "LA"):
                    tile = tile.convert("RGB")
                
                # Generate filename
                filename = f"{filename_prefix}{counter:02d}.{ext}"
                save_path = os.path.join(full_path, filename)
                tile.save(save_path, **save_args)
                
                # Convert back to tensor format
                tile_np = np.array(tile).astype(np.float32) / 255.0
                tile_tensor = torch.from_numpy(tile_np).unsqueeze(0)
                output_images.append(tile_tensor)
                counter += 1
        
        return (torch.cat(output_images, dim=0),)

# Node registration
NODE_CLASS_MAPPINGS = {
    "GuHaiAutoImageSplit": GuHaiAutoImageSplit
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GuHaiAutoImageSplit": "Goohai Auto Image Segmentation"
}
