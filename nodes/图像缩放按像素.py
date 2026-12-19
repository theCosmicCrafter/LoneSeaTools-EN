from PIL import Image, ImageOps, ImageDraw
import numpy as np
import torch
import comfy.utils

class guhai_image_scale_px:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "scale_method": (["keep_ratio_long", "maintain_proportion_by_short_side", "custom_w_h"], {"default": "keep_ratio_long"}),
                "width": ("INT", {"default": 512, "min": 0, "max": 100000}),
                "height": ("INT", {"default": 512, "min": 0, "max": 100000}),
                "scale_edge_to": ("INT", {"default": 1024, "min": 1, "max": 100000}),
                "interpolation": (["bilinear", "bicubic", "area", "nearest_exact", "Lanczos"], {"default": "Lanczos"}),
                "scale_mode": (["stretch", "crop", "pad"], {"default": "crop"}),
                "exec_condition": (["always", "when_long_gt", "when_short_lt"], {"default": "always"}),
                "enable_fill": ("BOOLEAN", {"default": False}),
                "fill_color": ("GHCOLOR", {"default": "#364254"}),
                "auto_rotate": ("BOOLEAN", {"default": False}),
                "divisor": ("INT", {"default": 0, "min": 0, "max": 256}),
            },
            "optional": {
                "mask": ("MASK",),
            }
        }

    RETURN_TYPES = ("IMAGE", "INT", "INT", "MASK", "MASK", "BOOLEAN")
    RETURN_NAMES = ("image", "width", "height", "mask", "expanded_mask", "bool")
    FUNCTION = "do_scale"
    CATEGORY = "💧 Goohai Toolbox/Image"

    def execute_scaling(self, image, scale_method, width, height, scale_edge_to, scale_interpolation, scale_mode, execution_condition, enable_fill_color, fill_color, adaptive_rotation, divisor, mask=None):
        if image is None:
            return (None, 0, 0, mask, None, False)

        img = tensor2pil(image)
        original_width, original_height = img.size
        
        # Process input mask
        if mask is not None:
            mask_pil = tensor2mask(mask)
            if mask_pil.size != (original_width, original_height):
                mask_pil = mask_pil.resize((original_width, original_height), Image.NEAREST)
        else:
            mask_pil = Image.new("L", (original_width, original_height), 0)
        
        expand_mask = Image.new("L", (original_width, original_height), 0)
        boolean = False

        # Adaptive rotation logic
        if adaptive_rotation and scale_method == "custom_w_h" and width != 0 and height != 0:
            input_aspect_ratio = width / height
            original_aspect_ratio = original_width / original_height
            
            if not (abs(input_aspect_ratio - 1) < 0.1 or abs(original_aspect_ratio - 1) < 0.1):
                input_landscape = input_aspect_ratio > 1.1
                input_portrait = input_aspect_ratio < 0.9
                original_landscape = original_aspect_ratio > 1.1
                original_portrait = original_aspect_ratio < 0.9
                
                if (input_landscape and original_portrait) or (input_portrait and original_landscape):
                    img = img.rotate(90, expand=True)
                    mask_pil = mask_pil.rotate(90, expand=True)
                    expand_mask = expand_mask.rotate(90, expand=True)
                    original_width, original_height = original_height, original_width

        # Execute conditional judgment
        longest_edge = max(original_width, original_height)
        shortest_edge = min(original_width, original_height)
        need_scale = True
        
        if execution_condition == "when_long_gt" and longest_edge <= scale_edge_to:
            need_scale = False
        elif execution_condition == "when_short_lt" and shortest_edge >= scale_edge_to:
            need_scale = False
        
        # Apply divisibility requirement (processed before scaling)
        def apply_division(target_width, target_height):
            if divisor > 1:
                target_width = (target_width // divisor) * divisor
                target_height = (target_height // divisor) * divisor
                # Ensure minimum size is a divisor
                target_width = max(divisor, target_width)
                target_height = max(divisor, target_height)
            return target_width, target_height
        
        if need_scale:
            if scale_method == "keep_ratio_long":
                ratio = scale_edge_to / longest_edge
                new_width = round(original_width * ratio)
                new_height = round(original_height * ratio)
                # Apply divisibility requirement
                new_width, new_height = apply_division(new_width, new_height)
                img, mask_pil = self.adjust_size(img, mask_pil, new_width, new_height, scale_interpolation)
                expand_mask = Image.new("L", (new_width, new_height), 0)
                
            elif scale_method == "maintain_proportion_by_short_side":
                ratio = scale_edge_to / shortest_edge
                new_width = round(original_width * ratio)
                new_height = round(original_height * ratio)
                # Apply divisibility requirement
                new_width, new_height = apply_division(new_width, new_height)
                img, mask_pil = self.adjust_size(img, mask_pil, new_width, new_height, scale_interpolation)
                expand_mask = Image.new("L", (new_width, new_height), 0)
                
            else:  # Custom width and height mode
                # Special handling: when one dimension is 0, maintain the original aspect ratio
                if width == 0 and height != 0:
                    ratio = height / original_height
                    new_width = round(original_width * ratio)
                    new_height = height
                elif height == 0 and width != 0:
                    ratio = width / original_width
                    new_width = width
                    new_height = round(original_height * ratio)
                else:
                    new_width, new_height = width, height
                
                # Apply divisibility requirement (before scaling operation)
                new_width, new_height = apply_division(new_width, new_height)
                
                if scale_mode == "stretch":
                    img, mask_pil = self.adjust_size(img, mask_pil, new_width, new_height, scale_interpolation)
                    boolean = False
                elif scale_mode == "crop":
                    img, mask_pil, expand_mask = self.center_crop(img, mask_pil, new_width, new_height, scale_interpolation)
                    boolean = False
                else:
                    img, mask_pil, expand_mask, boolean = self.smart_fill(img, mask_pil, new_width, new_height, scale_interpolation, enable_fill_color, fill_color)
        else:
            # When no scaling is needed, directly apply integer division requirements
            new_width, new_height = original_width, original_height
            if divisor > 1:
                divided_width = (original_width // divisor) * divisor
                divided_height = (original_height // divisor) * divisor
                divided_width = max(divisor, divided_width)
                divided_height = max(divisor, divided_height)
                
                if divided_width < original_width or divided_height < original_height:
                    # Center crop to divisible size
                    left_edge = (original_width - divided_width) // 2
                    top_edge = (original_height - divided_height) // 2
                    right_side = left_edge + divided_width
                    bottom_edge = top_edge + divided_height
                    
                    img = img.crop((left_edge, top_edge, right_side, bottom_edge))
                    mask_pil = mask_pil.crop((left_edge, top_edge, right_side, bottom_edge))
                    expand_mask = expand_mask.crop((left_edge, top_edge, right_side, bottom_edge))
                    new_width, new_height = divided_width, divided_height

        img_tensor = pil2tensor(img)
        mask_tensor = pil2mask(mask_pil)
        expand_mask_tensor = pil2mask(expand_mask)

        return (img_tensor, new_width, new_height, mask_tensor, expand_mask_tensor, boolean)

    def adjust_size(self, img, mask, width, height, interpolation_method):
        interpolation_map = {
            "bilinear": Image.BILINEAR,
            "bicubic": Image.BICUBIC,
            "nearest_exact": Image.NEAREST,
            "Lanczos": Image.LANCZOS,
            "area": Image.BOX
        }
        return (
            img.resize((width, height), interpolation_map.get(interpolation_method, Image.LANCZOS)),
            mask.resize((width, height), interpolation_map.get(interpolation_method, Image.LANCZOS))
        )

    def center_crop(self, img, mask, target_width_cn, target_height_cn, interpolation_method):
        # Calculate the size that needs to be scaled to cover the target area
        aspect_ratio = target_width_cn / img.width
        height_ratio = target_height_cn / img.height
        ratio = max(aspect_ratio, height_ratio)
        
        scale_width_cn = round(img.width * ratio)
        scale_height_cn = round(img.height * ratio)
        
        img_scaled = img.resize((scale_width_cn, scale_height_cn), self.get_interpolation_method(interpolation_method))
        mask_scaled = mask.resize((scale_width_cn, scale_height_cn), self.get_interpolation_method(interpolation_method))
        
        # center_crop
        left_edge = (scale_width_cn - target_width_cn) // 2
        top_edge = (scale_height_cn - target_height_cn) // 2
        return (
            img_scaled.crop((left_edge, top_edge, left_edge + target_width_cn, top_edge + target_height_cn)),
            mask_scaled.crop((left_edge, top_edge, left_edge + target_width_cn, top_edge + target_height_cn)),
            Image.new("L", (target_width_cn, target_height_cn), 0)
        )

    def smart_fill(self, img, mask, target_width_cn, target_height_cn, interpolation_method, enable_fill_color, color):
        fill_color = color if enable_fill_color else "#808080"
        
        # Scale maintaining original aspect ratio
        aspect_ratio = target_width_cn / img.width
        height_ratio = target_height_cn / img.height
        ratio = min(aspect_ratio, height_ratio)
        
        new_width = round(img.width * ratio)
        new_height = round(img.height * ratio)
        
        img_scaled = img.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))
        mask_scaled = mask.resize((new_width, new_height), self.get_interpolation_method(interpolation_method))
        
        # Create new image and center placed scaled image
        new_img = Image.new("RGB", (target_width_cn, target_height_cn), color=fill_color)
        new_mask = Image.new("L", (target_width_cn, target_height_cn), color=0)
        
        left_edge = (target_width_cn - new_width) // 2
        top_edge = (target_height_cn - new_height) // 2
        
        new_img.paste(img_scaled, (left_edge, top_edge))
        new_mask.paste(mask_scaled, (left_edge, top_edge))
        
        # Create extended mask
        expand_mask = Image.new("L", (target_width_cn, target_height_cn), 0)
        draw = ImageDraw.Draw(expand_mask)
        
        # Padding area on top and bottom
        if new_height < target_height_cn:
            top_pad_height = (target_height_cn - new_height) // 2
            bottom_padding_height = target_height_cn - new_height - top_pad_height
            draw.rectangle([0, 0, target_width_cn, top_pad_height], fill=255)
            draw.rectangle([0, target_height_cn - bottom_padding_height, target_width_cn, target_height_cn], fill=255)
        
        # Padding area on left and right
        if new_width < target_width_cn:
            left_padding_width = (target_width_cn - new_width) // 2
            right_padding_width = target_width_cn - new_width - left_padding_width
            draw.rectangle([0, 0, left_padding_width, target_height_cn], fill=255)
            draw.rectangle([target_width_cn - right_padding_width, 0, target_width_cn, target_height_cn], fill=255)
        
        fill_area = (new_width < target_width_cn) or (new_height < target_height_cn)
        
        return new_img, new_mask, expand_mask, fill_area

    def get_interpolation_method(self, interpolation_name):
        interpolation_map = {
            "bilinear": Image.BILINEAR,
            "bicubic": Image.BICUBIC,
            "nearest_exact": Image.NEAREST,
            "Lanczos": Image.LANCZOS,
            "area": Image.BOX
        }
        return interpolation_map.get(interpolation_name, Image.LANCZOS)

def tensor2pil(image):
    return Image.fromarray(np.clip(255. * image.cpu().numpy().squeeze(), 0, 255).astype(np.uint8))

def tensor2mask(mask):
    return Image.fromarray(np.clip(255. * mask.cpu().numpy().squeeze(), 0, 255).astype(np.uint8))

def pil2tensor(image):
    return torch.from_numpy(np.array(image).astype(np.float32) / 255.0).unsqueeze(0)

def pil2mask(image):
    return torch.from_numpy(np.array(image.convert("L")).astype(np.float32) / 255.0).unsqueeze(0)

NODE_CLASS_MAPPINGS = {"孤海图像缩放按像素": guhai_image_scale_px}
NODE_DISPLAY_NAME_MAPPINGS = {"孤海图像缩放按像素": "Goohai image scaling by pixels"}
