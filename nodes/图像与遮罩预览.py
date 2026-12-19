import torch
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import os
import folder_paths

class ImageMaskPreview_Guhai:
    """
    Image & Mask Preview - Goohai node
    Takes an image and masks, overlays mask-region colors and index numbers
    """

    @classmethod
    def INPUT_TYPES(cls):
        # Get font list
        fonts = cls.get_fonts()

        return {
            "required": {
                "image": ("IMAGE",),
                "mask": ("MASK",),
                "mask_opacity": ("FLOAT", {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.1}),
                "mask_color": ("GHCOLOR", {"default": "#00ffff"}),
                "show_index": ("BOOLEAN", {"default": False}),
                "index_opacity": ("FLOAT", {"default": 0.8, "min": 0.0, "max": 1.0, "step": 0.1}),
                "index_scale_mode": (["follow mask scale", "fixed size"], {"default": "follow mask scale"}),
                "font_scale": ("FLOAT", {"default": 0.6, "min": 0.1, "max": 2.0, "step": 0.1}),
                "index_font": (fonts, {"default": "苹方特粗.ttf"}),
                "index_color": ("GHCOLOR", {"default": "#ffffff"}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "preview"
    CATEGORY = "💧Goohai Toolbox/Image"
    DESCRIPTION = "Takes an image and a mask batch, overlays each mask region with color and its index; overlay color and opacity are configurable"


    @classmethod
    def get_fonts(cls):
        """Get the font list from the fonts directory"""
        try:
            # Parent dir of this node
            current_dir = os.path.dirname(os.path.abspath(__file__))
            parent_dir = os.path.dirname(current_dir)
            fonts_dir = os.path.join(parent_dir, "fonts")

            if not os.path.exists(fonts_dir):
                return ["default.ttf"]

            # Collect all font files
            font_files = []
            for file in os.listdir(fonts_dir):
                if file.lower().endswith(('.ttf', '.otf', '.ttc')):
                    font_files.append(file)

            return font_files if font_files else ["default.ttf"]
        except:
            return ["default.ttf"]

    def hex_to_rgb(self, hex_color):
        """Convert hex color to RGB tuple"""
        hex_color = hex_color.lstrip('#')
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

    def convert_to_binary_mask(self, mask):
        """Convert input mask to a binary mask"""
        if isinstance(mask, torch.Tensor):
            mask = mask.cpu().numpy()

        # Ensure single channel
        if len(mask.shape) == 3:
            if mask.shape[0] == 1:  # [1, H, W]
                mask = mask[0]
            elif mask.shape[2] == 1:  # [H, W, 1]
                mask = mask[:, :, 0]
            else:  # multi-channel: average then binarize
                mask = np.mean(mask, axis=2)

        # Normalize to 0-1
        if mask.max() > 1.0:
            mask = mask / 255.0

        # Binarize (threshold 0.5)
        binary_mask = (mask > 0.5).astype(np.float32)
        return binary_mask

    def get_mask_center_and_size(self, binary_mask):
        """Compute mask center and size"""
        # Find mask bounding box
        rows = np.any(binary_mask, axis=1)
        cols = np.any(binary_mask, axis=0)

        if not np.any(rows) or not np.any(cols):
            return None, None, None, None  # empty mask

        rmin, rmax = np.where(rows)[0][[0, -1]]
        cmin, cmax = np.where(cols)[0][[0, -1]]

        # Compute center
        center_x = (cmin + cmax) // 2
        center_y = (rmin + rmax) // 2

        # Compute size
        width = cmax - cmin
        height = rmax - rmin

        return center_x, center_y, width, height

    def get_text_metrics(self, draw, text, font):
        """Precise text size and baseline info"""
        try:
            # New PIL uses textbbox
            bbox = draw.textbbox((0, 0), text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            
            # Baseline position (approximate)
            # For most fonts baseline is ~3/4 of text height
            baseline_offset = text_height * 0.75
            
            return text_width, text_height, baseline_offset
        except AttributeError:
            # Old PIL uses textsize
            text_width, text_height = draw.textsize(text, font=font)
            # Approximate baseline
            baseline_offset = text_height * 0.75
            return text_width, text_height, baseline_offset

    def preview(self, image, mask, mask_opacity, mask_color, show_index, index_font, index_opacity, index_scale_mode, font_scale, index_color):
        # 1. Input image - take first, convert to PIL
        if image.dim() == 4:  # batch
            input_image = image[0]  # take first
        else:
            input_image = image

        # To numpy array
        img_np = input_image.cpu().numpy()

        # RGBA -> RGB (transparent -> black)
        if img_np.shape[2] == 4:
            # Transparent channel to black
            alpha = img_np[:, :, 3:4]
            rgb = img_np[:, :, :3]
            # Transparent areas to black
            img_np = rgb * alpha
            # To 0-255 uint8
            img_np = (img_np * 255).astype(np.uint8)
        else:
            img_np = (img_np * 255).astype(np.uint8)

        # To PIL image
        pil_image = Image.fromarray(img_np, mode='RGB')
        width, height = pil_image.size

        # 2. Masks -> binary mask list
        mask_list = []
        if mask.dim() == 2:  # single mask [H, W]
            mask_list.append(self.convert_to_binary_mask(mask))
        elif mask.dim() == 3:  # batch [B,H,W] or [H,W,C]
            if mask.shape[0] == 1:  # only one
                mask_list.append(self.convert_to_binary_mask(mask[0]))
            else:  # multiple
                for i in range(mask.shape[0]):
                    mask_list.append(self.convert_to_binary_mask(mask[i]))
        else:  # other shapes, try anyway
            mask_list.append(self.convert_to_binary_mask(mask))

        # 3. Create canvas (original image)
        canvas = pil_image.copy()

        # 4. Overlay mask color
        if len(mask_list) > 0:
            # Parse mask color
            mask_color_rgb = self.hex_to_rgb(mask_color)

            # Create color layer
            color_layer = Image.new('RGBA', (width, height), (*mask_color_rgb, 0))
            draw_color = ImageDraw.Draw(color_layer)

            # Overlay all masks
            for mask in mask_list:
                if mask is None or mask.size == 0:
                    continue

                # Ensure mask matches image size
                if mask.shape[0] != height or mask.shape[1] != width:
                    # Resize mask to image size
                    mask_img = Image.fromarray((mask * 255).astype(np.uint8), mode='L')
                    mask_img = mask_img.resize((width, height), Image.NEAREST)
                    mask = np.array(mask_img) / 255.0

                # Mask alpha layer
                mask_alpha = (mask * mask_opacity * 255).astype(np.uint8)
                alpha_layer = Image.fromarray(mask_alpha, mode='L')

                # Apply color layer to canvas
                temp_canvas = Image.new('RGBA', (width, height))
                temp_canvas.paste(canvas, (0, 0))
                temp_canvas.paste(color_layer, (0, 0), alpha_layer)

                # Back to RGB
                canvas = temp_canvas.convert('RGB')

        # 5. Draw index numbers (if enabled)
        if show_index and len(mask_list) > 0:
            # Parse index color
            number_color_rgb = self.hex_to_rgb(index_color)

            # All mask sizes (for fixed-size mode)
            max_height = 0
            mask_info = []

            for idx, mask in enumerate(mask_list):
                if mask is None or mask.size == 0:
                    continue

                center_x, center_y, width_mask, height_mask = self.get_mask_center_and_size(mask)

                if center_x is None:
                    continue

                # Record mask info
                mask_info.append({
                    'index': idx + 1,
                    'center': (center_x, center_y),
                    'height': height_mask
                })

                # Track max height
                if index_scale_mode == "fixed size":
                    if height_mask > max_height:
                        max_height = height_mask

            # Draw index on canvas
            for info in mask_info:
                idx = info['index']
                center_x, center_y = info['center']
                mask_height = info['height']

                # Actual font size per mode
                if index_scale_mode == "follow mask scale":
                    font_size = int(mask_height * font_scale)
                else:  # fixed size
                    font_size = int(max_height * font_scale)

                # Keep font size >= 1
                font_size = max(1, font_size)

                # Load font
                try:
                    # Font path
                    current_dir = os.path.dirname(os.path.abspath(__file__))
                    parent_dir = os.path.dirname(current_dir)
                    fonts_dir = os.path.join(parent_dir, "fonts")
                    font_path = os.path.join(fonts_dir, index_font)
                    font = ImageFont.truetype(font_path, font_size)
                except:
                    # Fall back to default font on load failure
                    font = ImageFont.load_default()

                # Temp image for alpha compositing
                temp_img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
                temp_draw = ImageDraw.Draw(temp_img)

                # Precise text size and baseline
                text = str(idx)
                text_width, text_height, baseline_offset = self.get_text_metrics(temp_draw, text, font)

                # Position text so its center hits the mask center
                draw_x = center_x - text_width // 2
                # Key fix: baseline offset for vertical centering
                draw_y = center_y - baseline_offset

                # Draw text
                temp_draw.text((draw_x, draw_y), text, fill=(*number_color_rgb, int(index_opacity * 255)), font=font)

                # Blend temp image onto main canvas
                canvas_rgba = canvas.convert('RGBA')
                combined = Image.alpha_composite(canvas_rgba, temp_img)
                canvas = combined.convert('RGB')

        # 6. Back to ComfyUI format
        output_array = np.array(canvas).astype(np.float32) / 255.0
        output_tensor = torch.from_numpy(output_array).unsqueeze(0)  # [1, H, W, 3]

        return (output_tensor,)

# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "ImageMaskPreview_Guhai": ImageMaskPreview_Guhai
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ImageMaskPreview_Guhai": "Image & Mask Preview (Goohai)"
}