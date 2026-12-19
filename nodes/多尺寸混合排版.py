import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont, ImageColor
import comfy
import os

def convert_units(value, unit, dpi):
    if value <= 0:
        return 0
    if unit == "cm":
        return int(round(value * dpi / 2.54))
    elif unit == "inch":
        return int(round(value * dpi))
    return int(round(value))

def get_font_list():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.dirname(current_dir)
    font_dir = os.path.join(parent_dir, "fonts")
    font_list = []
    if os.path.exists(font_dir):
        for file in os.listdir(font_dir):
            if file.lower().endswith(('.ttf', '.otf')):
                font_list.append(file)
    return ["default_font"] + font_list if font_list else ["default_font"]

class MultiSizeLayoutNode_ZH:
    @classmethod
    def INPUT_TYPES(cls):
        font_list = get_font_list()
        return {
            "required": {
                "image": ("IMAGE", {"label": "Input Image"}),
                "unit": (["px", "cm", "inch"], {"default": "cm", "label": "unit"}),
                "canvas_width": ("FLOAT", {"default": 15.2, "min": 1, "max": 10000, "step": 0.1, "label": "canvas_width"}),
                "canvas_height": ("FLOAT", {"default": 10.1, "min": 1, "max": 10000, "step": 0.1, "label": "canvas_height"}),
                "resolution": ("INT", {"default": 300, "min": 72, "max": 5000, "label": "resolution"}),
                "——": ("STRING", {"default": "——————— Photo ① ——————", "multiline": False}),
                "width1": ("FLOAT", {"default": 3.5, "min": 0.1, "step": 0.1, "label": "width"}),
                "height_1": ("FLOAT", {"default": 4.5, "min": 0.1, "step": 0.1, "label": "height"}),
                "horizontal_count_1": ("INT", {"default": 4, "min": 1, "label": "horizontal_count"}),
                "vertical_count_1": ("INT", {"default": 2, "min": 1, "label": "vertical_count"}),
                "rotate_1": ("BOOLEAN", {"default": False, "label": "rotate_90"}),
                "————": ("STRING", {"default": "———— Photo ② ——————", "multiline": False}),
                "width2": ("FLOAT", {"default": 0, "min": 0, "step": 0.1, "label": "width"}),
                "height_2": ("FLOAT", {"default": 0, "min": 0, "step": 0.1, "label": "height"}),
                "photo_row_count_2": ("INT", {"default": 2, "min": 0, "label": "Number of Rows"}),
                "arrangement_direction_2": (["bottom", "right"], {"default": "right", "label": "Arrangement Orientation"}),
                "rotate_2": ("BOOLEAN", {"default": False, "label": "rotate_90"}),
                "———": ("STRING", {"default": "———— Photo ③ ——————", "multiline": False}),
                "width3": ("FLOAT", {"default": 0, "min": 0, "step": 0.1, "label": "width"}),
                "height_3": ("FLOAT", {"default": 0, "min": 0, "step": 0.1,"label": "height"}),
                "photo_row_count_3": ("INT", {"default": 2, "min": 0, "label": "Number of Rows"}),
                "arrangement_direction_3": (["bottom", "right"], {"default": "bottom", "label": "Arrangement Orientation"}),
                "rotate_3": ("BOOLEAN", {"default": False, "label": "rotate_90"}),
                "—————": ("STRING", {"default": "————————————", "multiline": False}),
                "photo_spacing": ("INT", {"default": 10, "min": 0, "max": 300, "label": "photo_spacing"}),
                "stroke_width": ("INT", {"default": 1, "min": 0, "max": 50, "label": "stroke_px"}),
                "stroke_color": ("GHCOLOR", {"default": "#000000", "label": "stroke_color"}),
                "filename": ("STRING", {"default": "", "multiline": False, "label": "filename"}),
                "font": (get_font_list(), {"default": "default_font", "label": "font"}),
                "text_size": ("INT", {"default": 0, "min": 0, "max": 100, "label": "text_size"}),
                "text_color": ("GHCOLOR", {"default": "#000000", "label": "text_color"}),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "layout_images"
    CATEGORY = "💧 Goohai Toolbox/Layout"

    def layout_images(self, **kwargs):
        unit = kwargs["unit"]
        dpi = kwargs["resolution"]
        canvas_w = convert_units(kwargs["canvas_width"], unit, dpi)
        canvas_h = convert_units(kwargs["canvas_height"], unit, dpi)
        
        img = tensor2pil(kwargs["image"])
        regions = []  # Store final drawing info for all regions (photos and text)
        photo_regions = [] # Store photo region info (for calculating overall photo bounding box)
        text_region_info = None # Store information about the text region (position and image)
        self.prev_groups = []

        # Process photo group
        group1_regions = self.process_photo_group(img, kwargs, 1, {'x':0,'y':0})
        photo_regions += group1_regions
        if group1_regions:
            self.prev_groups.append(self.get_group_boundary(group1_regions))

        for group_num in [2, 3]:
            if kwargs[f"width{group_num}"] > 0 and kwargs[f"height{group_num}"] > 0:
                group_regions = self.process_secondary_group(img, kwargs, group_num, self.prev_groups)
                if group_regions:
                    photo_regions += group_regions
                    self.prev_groups.append(self.get_group_boundary(group_regions))

        # Text processing optimization
        if kwargs["text_size"] > 0 and kwargs["filename"].strip() != "":
            font_size = int(canvas_h * kwargs["text_size"] / 1000)
            spacing = int(canvas_h * 0.01)
            text_color = ImageColor.getrgb(kwargs["text_color"])
            
            # load_font
            if kwargs["font"] != "default_font":
                current_dir = os.path.dirname(os.path.abspath(__file__))
                parent_dir = os.path.dirname(current_dir)
                font_path = os.path.join(parent_dir, "fonts", kwargs["font"])
                try:
                    font = ImageFont.truetype(font_path, font_size)
                except:
                    font = ImageFont.load_default()
            else:
                font = ImageFont.load_default()

            # Precisely calculate text size
            try:
                ascent, descent = font.getmetrics()
                bbox = font.getbbox(kwargs["filename"])
                text_w = bbox[2] - bbox[0]
                text_h = ascent + descent  # Includes the font's descent part
            except:
                text_w, text_h = font.getsize(kwargs["filename"])

            # Create a transparent text layer
            text_img = Image.new("RGBA", (text_w, text_h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(text_img)
            
            # Precise text positioning
            try:
                draw.text((0, -bbox[1]), kwargs["filename"], font=font, fill=text_color)
            except:
                draw.text((0, 0), kwargs["filename"], font=font, fill=text_color)

            # Calculate the text position
            # === Optimization: Change text horizontal position calculation to center on the entire canvas, rather than within the photo area ===
            # Regardless of photo presence, text is horizontally centered across the entire canvas width
            text_x = (canvas_w - text_w) // 2

            # Ensure text does not exceed the bottom of the canvas
            text_y = int(canvas_h * 0.98) 
            if text_y < 0:
                text_y = 0
            if text_y + text_h > canvas_h:
                text_y = canvas_h - text_h
            # === End of modification ===

            # Save text area information, temporarily not added to total regions list, will be processed uniformly in center_all
            text_region_info = (text_x, text_y, text_x + text_w, text_y + text_h, text_img)

        # Create final canvas and set DPI
        canvas = self.center_all(canvas_w, canvas_h, photo_regions, text_region_info)
        canvas = canvas.convert("RGB")
        canvas.info['dpi'] = (dpi, dpi)
        
        return (pil2tensor(canvas), )

    def get_group_boundary(self, regions):
        min_x = min(r[0] for r in regions)
        max_x = max(r[2] for r in regions)
        min_y = min(r[1] for r in regions)
        max_y = max(r[3] for r in regions)
        return (min_x, min_y, max_x, max_y)

    def process_photo_group(self, img, kwargs, group_num, start_pos):
        stroke_width = kwargs["stroke_width"]
        spacing = kwargs["photo_spacing"]
        effective_spacing = spacing if spacing != 0 else -stroke_width

        orig_width = convert_units(kwargs[f"width{group_num}"], kwargs["unit"], kwargs["resolution"])
        orig_height = convert_units(kwargs[f"height{group_num}"], kwargs["unit"], kwargs["resolution"])
        rotate = kwargs[f"rotation{group_num}"]
        
        if orig_width <= 0 or orig_height <= 0:
            return []

        cropped = self.center_crop(img, orig_width, orig_height)
        if rotate:
            rotated = cropped.rotate(90, expand=True)
            actual_width, actual_height = rotated.size
        else:
            rotated = cropped
            actual_width, actual_height = orig_width, orig_height

        if kwargs["stroke_width"] > 0:
            self.add_stroke(rotated, stroke_width, kwargs["stroke_color"])

        h_num = max(0, kwargs[f"horizontal_count{group_num}"])
        v_num = max(0, kwargs[f"vertical_count{group_num}"])

        positions = []
        for row in range(v_num):
            for col in range(h_num):
                x = start_pos['x'] + col * (actual_width + effective_spacing)
                y = start_pos['y'] + row * (actual_height + effective_spacing)
                positions.append((
                    int(x), 
                    int(y), 
                    int(x + actual_width), 
                    int(y + actual_height), 
                    rotated.copy()
                ))
        return positions

    def process_secondary_group(self, img, kwargs, group_num, prev_groups):
        stroke_width = kwargs["stroke_width"]
        spacing = kwargs["photo_spacing"]
        effective_spacing = spacing if spacing != 0 else -stroke_width

        direction = kwargs[f"arrangement_direction{group_num}"]
        orig_width = convert_units(kwargs[f"width{group_num}"], kwargs["unit"], kwargs["resolution"])
        orig_height = convert_units(kwargs[f"height{group_num}"], kwargs["unit"], kwargs["resolution"])
        rotate = kwargs[f"rotation{group_num}"]
        row_col_num = kwargs[f"photo{group_num}rows"]

        if orig_width <= 0 or orig_height <= 0 or row_col_num <= 0:
            return []

        cropped = self.center_crop(img, orig_width, orig_height)
        if rotate:
            rotated = cropped.rotate(90, expand=True)
            actual_width, actual_height = rotated.size
        else:
            rotated = cropped
            actual_width, actual_height = orig_width, orig_height

        if kwargs["stroke_width"] > 0:
            self.add_stroke(rotated, stroke_width, kwargs["stroke_color"])

        if not prev_groups:
            return []
        
        ref_min_x = min(g[0] for g in prev_groups)
        ref_max_x = max(g[2] for g in prev_groups)
        ref_min_y = min(g[1] for g in prev_groups)
        ref_max_y = max(g[3] for g in prev_groups)

        positions = []
        if direction == "right":
            available_height = ref_max_y - ref_min_y
            rows = available_height // (actual_height)
            cols = row_col_num

            if rows > 0 and cols > 0:
                total_height = rows * actual_height
                remaining_space = available_height - total_height
                spacing_adjusted = remaining_space / (rows - 1) if rows > 1 else 0

                start_x = ref_max_x + effective_spacing
                for col in range(cols):
                    x = start_x + col * (actual_width + effective_spacing)
                    for row in range(rows):
                        y = ref_min_y + row * (actual_height + spacing_adjusted)
                        positions.append((
                            int(x),
                            int(y),
                            int(x + actual_width),
                            int(y + actual_height),
                            rotated.copy()
                        ))
        else:
            available_width = ref_max_x - ref_min_x
            cols = available_width // (actual_width)
            rows = row_col_num

            if rows > 0 and cols > 0:
                total_width = cols * actual_width
                remaining_space = available_width - total_width
                spacing_adjusted = remaining_space / (cols - 1) if cols > 1 else 0

                start_y = ref_max_y + effective_spacing
                for row in range(rows):
                    y = start_y + row * (actual_height + effective_spacing)
                    for col in range(cols):
                        x = ref_min_x + col * (actual_width + spacing_adjusted)
                        positions.append((
                            int(x),
                            int(y),
                            int(x + actual_width),
                            int(y + actual_height),
                            rotated.copy()
                        ))

        return positions

    def center_crop(self, img, target_w, target_h):
        if target_w <= 0 or target_h <= 0:
            return img
            
        img_w, img_h = img.size
        target_ratio = target_w / target_h
        img_ratio = img_w / img_h

        if img_ratio < target_ratio:
            scale_w = target_w
            scale_h = int(target_w / img_ratio)
        else:
            scale_h = target_h
            scale_w = int(target_h * img_ratio)

        scaled_img = img.resize((scale_w, scale_h), Image.LANCZOS)
        left = (scale_w - target_w) // 2
        top = (scale_h - target_h) // 10
        return scaled_img.crop((left, top, left + target_w, top + target_h))

    def add_stroke(self, image, width, color):
        if width == 0:
            return
        draw = ImageDraw.Draw(image)
        draw.rectangle(
            [(0, 0), (image.width-1, image.height-1)],
            outline=color,
            width=width
        )

    def center_all(self, canvas_w, canvas_h, photo_regions, text_region_info):
       
        # Create canvas
        canvas = Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))
        
        # If no photos, directly process text (if any) and return
        if not photo_regions:
            if text_region_info:
                x1, y1, x2, y2, img = text_region_info
                if img.mode == 'RGBA':
                    canvas.paste(img, (x1, y1), img)
                else:
                    canvas.paste(img, (x1, y1))
            return canvas

        # Calculate the boundary of the entire photo
        photo_min_x = min(r[0] for r in photo_regions)
        photo_max_x = max(r[2] for r in photo_regions)
        photo_min_y = min(r[1] for r in photo_regions)
        photo_max_y = max(r[3] for r in photo_regions)
        
        photo_content_width = photo_max_x - photo_min_x
        photo_content_height = photo_max_y - photo_min_y

        # Determine top position of text area (if text exists)
        text_top = canvas_h
        if text_region_info:
            text_top = text_region_info[1]  # Y coordinate of the text (top)

        # Calculate the centered position of the entire photo in the vertical direction
        # Available vertical space = text top - 0 (canvas top)
        available_vertical_space = text_top - 0
        # The photo overall needs to be vertically centered within this space
        target_photo_center_y = available_vertical_space // 2
        current_photo_center_y = photo_min_y + photo_content_height // 2
        # Calculate vertical offset
        offset_y = target_photo_center_y - current_photo_center_y

        # Maintain original horizontal centering logic
        target_photo_center_x = canvas_w // 2
        current_photo_center_x = photo_min_x + photo_content_width // 2
        offset_x = target_photo_center_x - current_photo_center_x

        # Apply offset to all photo areas
        for x1, y1, x2, y2, img in photo_regions:
            new_x1 = x1 + offset_x
            new_y1 = y1 + offset_y
            if img.mode == 'RGBA':
                canvas.paste(img, (new_x1, new_y1), img)
            else:
                canvas.paste(img, (new_x1, new_y1))

        # Draw text (position remains unchanged, i.e., absolute coordinates)
        if text_region_info:
            x1, y1, x2, y2, img = text_region_info
            if img.mode == 'RGBA':
                canvas.paste(img, (x1, y1), img)
            else:
                canvas.paste(img, (x1, y1))

        return canvas

def tensor2pil(image):
    if isinstance(image, torch.Tensor):
        image = image.cpu().numpy()
    return Image.fromarray(np.clip(255. * image[0], 0, 255).astype(np.uint8))

def pil2tensor(image):
    array = np.array(image).astype(np.float32) / 255.0
    return torch.from_numpy(array)[None,]

NODE_CLASS_MAPPINGS = {
    "MultiSizeLayoutNode_ZH": MultiSizeLayoutNode_ZH
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "MultiSizeLayoutNode_ZH": "Goohai - Multi-size Mixed Layout"
}
