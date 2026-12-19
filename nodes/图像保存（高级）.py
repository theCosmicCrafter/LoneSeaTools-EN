import os
import re
import numpy as np
from PIL import Image
import folder_paths

class ImageSaveNode:
    def __init__(self):
        self.output_dir = folder_paths.get_output_directory()
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "output_path": ("STRING", {"default": ""}),
                "filename_prefix": ("STRING", {"default": "Image"}),
                "filename_separator": ("STRING", {"default": "_"}),
                "auto_index_position": (["prefix", "suffix"], {"default": "suffix"}),
                "index_digits": ("INT", {"default": 2, "min": 1, "max": 8}),
                "dpi": ("INT", {"default": 300, "min": 1, "max": 5000}),
                "quality": ("INT", {"default": 100, "min": 10, "max": 100}),
                "use_raw_filename": ("BOOLEAN", {"default": True}),
                "image_format": ("STRING", {"default": "png"}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "save_image"
    CATEGORY = "💧Goohai Toolbox/Image"

    def get_next_sequence(self, path, prefix, delimiter, num_digits, img_format):
        pattern = re.compile(
            rf"^{re.escape(prefix)}{re.escape(delimiter)}(\d+)\.{re.escape(img_format)}$",
            flags=re.IGNORECASE
        )
        existing_files = [f for f in os.listdir(path) if pattern.match(f)]
        max_num = max((int(pattern.match(f).group(1)) for f in existing_files), default=-1)
        return max_num + 1 if max_num != -1 else 1

    def save_image(self, image_input, output_path, filename_prefix, filename_separator, auto_index_position, index_digits, dpi, quality, use_raw_filename, image_format):
        # Validate image format
        allowed_formats = {'jpg', 'jpeg', 'png', 'bmp', 'gif', 'webp', 'tif', 'tiff'}
        img_format = image_format.strip().lower()
        if not img_format or img_format not in allowed_formats:
            raise ValueError(f"Invalid image format: {image_format} - supported: {', '.join(allowed_formats)}")

        # Resolve output path
        output_path = output_path if output_path else self.output_dir
        os.makedirs(output_path, exist_ok=True)

        # Convert image data
        tensor = image_input.cpu().numpy().squeeze()
        if tensor.ndim not in (2, 3):
            raise ValueError("Input image must be 2D (grayscale) or 3D (RGB/RGBA)")

        # Normalize to 0-255 and cast dtype
        image_np = np.clip(tensor * 255, 0, 255).astype(np.uint8)

        # Channel handling (key section)
        if image_np.ndim == 3:
            channels = image_np.shape[-1]
            if channels == 4:
                # RGBA conversion (keep original alpha)
                alpha = image_np[..., 3:4].astype(np.float32) / 255.0
                rgb = image_np[..., :3].astype(np.float32)
                unpremultiplied_rgb = np.clip(rgb / np.where(alpha > 0, alpha, 1.0), 0, 255).astype(np.uint8)
                alpha_channel = image_np[..., 3].astype(np.uint8)  # use original alpha data
                combined = np.concatenate([unpremultiplied_rgb, alpha_channel[..., np.newaxis]], axis=-1)
                pil_image = Image.fromarray(combined, mode='RGBA')
            elif channels == 3:
                pil_image = Image.fromarray(image_np[..., :3], mode='RGB')
            else:
                raise ValueError(f"Unsupported channel count: {channels}")
        else:  # grayscale
            pil_image = Image.fromarray(image_np, mode='L')

        # Filename generation
        if use_raw_filename:
            filename = f"{filename_prefix}.{img_format}"
        else:
            next_num = self.get_next_sequence(output_path, filename_prefix, filename_separator, index_digits, img_format)
            num_str = f"{next_num:0{index_digits}d}"
            filename = (
                f"{num_str}{filename_separator}{filename_prefix}.{img_format}"
                if auto_index_position == "prefix" 
                else f"{filename_prefix}{filename_separator}{num_str}.{img_format}"
            )

        # Save-parameter config
        format_mapping = {
            'jpg': 'JPEG',
            'jpeg': 'JPEG',
            'png': 'PNG',
            'bmp': 'BMP',
            'gif': 'GIF',
            'webp': 'WEBP',
            'tif': 'TIFF',
            'tiff': 'TIFF'
        }
        pil_format = format_mapping[img_format]

        save_args = {}
        if pil_format in ["JPEG", "WEBP"]:
            save_args["quality"] = quality
        if pil_format == "WEBP":
            save_args["lossless"] = False
        if pil_format == "TIFF":
            save_args["compression"] = "tiff_deflate"

        # Format compat (key section)
        if pil_format in ["JPEG", "BMP"] and pil_image.mode == 'RGBA':
            pil_image = pil_image.convert('RGB')
        elif pil_format == "PNG" and pil_image.mode == 'RGBA':
            pass  # keep RGBA to preserve alpha

        # Save image
        full_path = os.path.join(output_path, filename)
        pil_image.save(
            full_path,
            format=pil_format,
            dpi=(dpi, dpi),
            **save_args
        )

        return (image_input,)

NODE_CLASS_MAPPINGS = {
    "ImageSaveNode_孤海": ImageSaveNode
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ImageSaveNode_孤海": "Goohai - Image Save (Advanced)"
}