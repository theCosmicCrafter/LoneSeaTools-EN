import os
import torch
import numpy as np
from PIL import Image, ImageOps
import folder_paths

class GoohaiBatchImageLoader:
    """Smart image batch loader: EXIF orientation fix, format filter, image count"""

    def __init__(self):
        self.counter = 0
        self.last_mode = None
        self.increment_count = 0
        self.reset_increment_flag = False

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "folder_path": ("STRING", {
                    "default": "",
                    "folder_media": "",
                    "display_name": "Image directory"
                }),
                "start_index": ("INT", {
                    "default": 0,
                    "min": 0,
                    "display_name": "Start index"
                }),
                "load_mode": (["single", "incremental"], {"default": "incremental"}),
                "keep_alpha": ("BOOLEAN", {
                    "default": False,
                    "display_name": "RGBA mode"
                }),
                "include_subfolders": ("BOOLEAN", {
                    "default": True,
                    "display_name": "Scan subdirectories"
                }),
                "show_extension": ("BOOLEAN", {
                    "default": False,
                    "display_name": "Filename with extension"
                }),
                "custom_extension": ("STRING", {
                    "default": "",
                    "display_name": "Force extension"
                }),
                "reset_increment": ("BOOLEAN", {
                    "default": False,
                    "display_name": "Reset increment counter"
                }),
                # Added: random seed (triggers refresh only)
                "seed": ("INT", {
                    "default": 0,
                    "min": 0,
                    "max": 0xffffffffffffffff,
                    "display_name": "Random seed"
                }),
                # Added: image format filter
                "image_filter": (["all", "JPG", "PNG", "BMP", "GIF", "TIFF", "Webp", "JPG+PNG"], {
                    "default": "all",
                    "display_name": "Image filter"
                }),
            }
        }

    # Change: added a "total images" int output
    RETURN_TYPES = ("IMAGE", "STRING", "STRING", "STRING", "STRING", "INT", "INT")
    RETURN_NAMES = ("image", "filename", "image_path", "extension", "path+filename", "index", "total_images")
    FUNCTION = "load_image"
    CATEGORY = "💧Goohai Toolbox/Image"

    def load_image(self, folder_path, start_index, load_mode, keep_alpha, include_subfolders, show_extension, custom_extension, reset_increment, seed, image_filter):
        # Random seed only triggers refresh, not computation
        # Actual logic starts

        # Handle mode switch and cache reset
        if self.last_mode != load_mode or (reset_increment and not self.reset_increment_flag):
            self.increment_count = 0
            self.counter = max(start_index, 0) if load_mode == "incremental" else 0
            self.last_mode = load_mode
            self.reset_increment_flag = True if reset_increment else False

        # Resolve the valid extension set from the image filter
        valid_exts = self.get_valid_exts(image_filter)

        # Build image list (filtered extensions)
        image_list = self.walk_dir(folder_path, include_subfolders, valid_exts)
        if not image_list:
            raise ValueError("No image files matching the filter were found in the directory")
        total = len(image_list)

        # Special reset-increment logic
        if reset_increment and load_mode == "incremental":
            self.increment_count = 0
            actual_index = start_index % total
            seq = actual_index + 1
        else:
            # Normal increment logic
            if load_mode == "incremental":
                self.increment_count += 1
                actual_index = (start_index + self.increment_count - 1) % total
                seq = self.increment_count % total or total
            else:  # single mode
                actual_index = start_index % total
                seq = actual_index + 1

        selected_path = image_list[actual_index]

        # Image processing (with EXIF orientation fix)
        img_obj = Image.open(selected_path)
        # Auto-rotate via EXIF orientation
        img_obj = ImageOps.exif_transpose(img_obj)
        # Convert to the requested channel mode
        img_obj = img_obj.convert("RGBA" if keep_alpha else "RGB")
        img_tensor = torch.from_numpy(np.array(img_obj).astype(np.float32) / 255.0)[None,]

        # Path handling
        base_path = os.path.normpath(folder_path)
        rel_path = os.path.relpath(selected_path, base_path).replace("\\", "/")

        # Filename handling
        filename_with_ext = os.path.basename(selected_path)
        filename = filename_with_ext if show_extension else os.path.splitext(filename_with_ext)[0]

        # Extension handling
        orig_ext = os.path.splitext(filename_with_ext)[1][1:]
        final_ext = custom_extension.strip() or orig_ext

        # Reset the flag after a forced increment reset
        if reset_increment:
            self.reset_increment_flag = False

        # Return results incl. the new "total images"
        return (img_tensor, filename, os.path.dirname(selected_path), final_ext, rel_path, seq, total)

    def walk_dir(self, path, include_subdirs, valid_ext_set):
        """Walk directory, filtering files by the given extension set"""
        file_list = []
        if os.path.isdir(path):
            walk_method = os.walk(path) if include_subdirs else [next(os.walk(path))]
            for root, _, files in walk_method:
                file_list.extend(
                    os.path.join(root, f)
                    for f in files
                    if os.path.splitext(f)[-1].lower() in valid_ext_set
                )
        return sorted(file_list)

    def get_valid_exts(self, filter_opt):
        """Return the valid extension set for the chosen image filter"""
        all_supported_exts = {'.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp', '.tiff', '.tif'}

        if filter_opt == "all":
            return all_supported_exts
        elif filter_opt == "JPG":
            return {'.jpg', '.jpeg'}
        elif filter_opt == "PNG":
            return {'.png'}
        elif filter_opt == "BMP":
            return {'.bmp'}
        elif filter_opt == "GIF":
            return {'.gif'}
        elif filter_opt == "TIFF":
            return {'.tiff', '.tif'}
        elif filter_opt == "Webp":
            return {'.webp'}
        elif filter_opt == "JPG+PNG":
            return {'.jpg', '.jpeg', '.png'}
        else:
            # Default: all supported formats
            return all_supported_exts

NODE_CLASS_MAPPINGS = {"GuHai_ImageLoaderPro": GoohaiBatchImageLoader}
NODE_DISPLAY_NAME_MAPPINGS = {"GuHai_ImageLoaderPro": "Goohai - Load Image Batch"}
