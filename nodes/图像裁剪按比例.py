import torch
import numpy as np
import math
from PIL import Image, ImageOps
from nodes import MAX_RESOLUTION
import folder_paths

class guhai_image_crop_ratio:
    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "image": ("IMAGE",),
                "scale_method": (["orig_px", "fixed_width", "fixed_height", "fixed_total_px"], {"default": "orig_px"}),
                "ratio_w": ("FLOAT", {"default": 1.0, "min": 0.1, "max": 100.0, "step": 0.1}),
                "ratio_h": ("FLOAT", {"default": 1.0, "min": 0.1, "max": 100.0, "step": 0.1}),
                "interpolation": (["bilinear", "bicubic", "area", "nearest_exact", "Lanczos"], {"default": "Lanczos"}),
                "scale_mode": (["crop", "pad"], {"default": "crop"}),
                "enable_fill": ("BOOLEAN", {"default": True}),
                "fill_color": ("GHCOLOR", {"default": "#364254"}),
                "auto_rotate": ("BOOLEAN", {"default": False}),
            },
            "optional": {
                "mask": ("MASK",),
            }
        }

    RETURN_TYPES = ("IMAGE", "INT", "INT", "MASK", "MASK", "BOOLEAN")
    RETURN_NAMES = ("image", "width", "height", "mask", "expanded_mask", "bool")
    FUNCTION = "process_image"
    CATEGORY = "💧 Goohai Toolbox/Image"

    def process_image(self, image, scale_method, ratio_width, ratio_height, scale_interpolation, scale_mode, enable_fill_color, fill_color, adaptive_rotation, mask=None):
        interpolation_map = {
            "bilinear": Image.BILINEAR,
            "bicubic": Image.BICUBIC,
            "area": Image.BOX,
            "nearest_exact": Image.NEAREST,
            "Lanczos": Image.LANCZOS
        }
        interpolation = interpolation_map[scale_interpolation]
        
        img = tensor2pil(image)
        original_w, original_h = img.size
        rotated = False

        # Image adaptive rotation processing
        if adaptive_rotation:
            target_ratio = ratio_width / ratio_height
            src_ratio = original_w / original_h
            if (target_ratio >= 1 and src_ratio < 1) or (target_ratio < 1 and src_ratio >= 1):
                if not (0.9 < target_ratio < 1.1) and not (0.9 < src_ratio < 1.1):
                    img = img.rotate(90, expand=True)
                    rotated = True
        w, h = img.size

        # Calculate the target size
        a, b = ratio_width, ratio_height
        if scale_method == "orig_px":
            if scale_mode == "crop":
                if w/h <= a/b:
                    new_w = w
                    new_h = int(b * w / a)
                else:
                    new_h = h
                    new_w = int(a * h / b)
            else:
                if w/h <= a/b:
                    new_h = h
                    new_w = int(a * h / b)
                else:
                    new_w = w
                    new_h = int(b * w / a)
        elif scale_method == "fixed_width":
            new_w = w
            new_h = int(b * w / a)
        elif scale_method == "fixed_height":
            new_h = h
            new_w = int(a * h / b)
        else:  # Total pixels unchanged
            total = w * h
            new_w = int(math.sqrt(total * a / b))
            new_h = int(math.sqrt(total * b / a))

        new_w, new_h = max(1, new_w), max(1, new_h)

        # Process expanded mask
        if scale_mode == "crop":
            fill_area = False
            mask = torch.zeros((new_h, new_w), dtype=torch.float32)
            img = ImageOps.fit(img, (new_w, new_h), method=interpolation, centering=(0.5, 0.5))
        else:
            scale = min(new_w/w, new_h/h)
            scaled_w = int(w * scale)
            scaled_h = int(h * scale)
            img = img.resize((scaled_w, scaled_h), resample=interpolation)
            
            pad_w = new_w - scaled_w
            pad_h = new_h - scaled_h
            left = pad_w // 2
            top = pad_h // 2
            right = pad_w - left
            bottom = pad_h - top
            
            if enable_fill_color:
                color = Image.new("RGB", (1,1), fill_color).getpixel((0,0))
            else:
                color = (128, 128, 128)
            
            if max(pad_w, pad_h) > 0 and max(pad_w/new_w, pad_h/new_h) > 0.025:
                img = ImageOps.expand(img, (left, top, right, bottom), fill=color)
                fill_area = True
                mask = torch.zeros((new_h, new_w), dtype=torch.float32)
                mask[top:top+scaled_h, left:left+scaled_w] = 1.0
                mask = 1 - mask
            else:
                fill_area = False
                mask = torch.zeros((new_h, new_w), dtype=torch.float32)

        # Process input mask
        if mask is not None:
            mask_pil = mask2pil(mask)
            if rotated:
                mask_pil = mask_pil.rotate(90, expand=True)
            if scale_mode == "crop":
                mask_pil = ImageOps.fit(mask_pil, (new_w, new_h), method=Image.NEAREST, centering=(0.5, 0.5))
            else:
                original_mask_w, original_mask_h = mask_pil.size
                scale = min(new_w/original_mask_w, new_h/original_mask_h)
                scaled_w = int(original_mask_w * scale)
                scaled_h = int(original_mask_h * scale)
                mask_pil = mask_pil.resize((scaled_w, scaled_h), resample=Image.NEAREST)
                pad_w = new_w - scaled_w
                pad_h = new_h - scaled_h
                mask_pil = ImageOps.expand(mask_pil, 
                    (pad_w//2, pad_h//2, pad_w-pad_w//2, pad_h-pad_h//2), 
                    fill=0)
            output_mask = pil2mask(mask_pil)
        else:
            output_mask = torch.zeros((new_h, new_w), dtype=torch.float32)

        return (pil2tensor(img), new_w, new_h, output_mask.unsqueeze(0), mask.unsqueeze(0), fill_area)

def tensor2pil(image):
    return Image.fromarray(np.clip(255. * image.cpu().numpy().squeeze(), 0, 255).astype(np.uint8))

def pil2tensor(image):
    return torch.from_numpy(np.array(image).astype(np.float32) / 255.0).unsqueeze(0)

def mask2pil(mask):
    return Image.fromarray(np.clip(255. * mask.cpu().numpy().squeeze(), 0, 255).astype(np.uint8))

def pil2mask(image):
    return torch.from_numpy(np.array(image).astype(np.float32) / 255.0)

NODE_CLASS_MAPPINGS = {
    "孤海图像裁剪按比例": guhai_image_crop_ratio
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海图像裁剪按比例": "Goohai image crop by ratio"
}
