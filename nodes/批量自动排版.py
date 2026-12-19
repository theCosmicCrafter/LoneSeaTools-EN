import os
import math
import torch
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
import comfy
import folder_paths

def convert_unit(value, unit, dpi):
    if unit == "cm":
        return int(round(value * dpi / 2.54, 0))
    elif unit == "inch":
        return int(round(value * dpi, 0))
    return int(round(value, 0))

class GH_BatchLayout:
    def __init__(self):
        pass

    @classmethod
    def INPUT_TYPES(cls):
        current_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.dirname(current_dir)
        font_dir = os.path.join(parent_dir, "fonts")
        fonts = ["default"]
        if os.path.exists(font_dir):
            fonts += [f for f in os.listdir(font_dir) if f.lower().endswith(('.ttf', '.otf'))]
        
        return {
            "required": {
                "input_folder": ("STRING", {"default": "", "folder": True}),
                "output_folder": ("STRING", {"default": "", "folder": True}),
                "image_format_filter": (["all_images", "JPG/JPEG", "PNG", "BMP", "GIF", "TIF/TIFF", "WEBP"], {"default": "all_images"}),
                "output_filename": ("STRING", {"default": "Goohai Layout"}),              
                "save_format": (["JPG", "PNG"], {"default": "JPG"}),
                "enable_batch": ("BOOLEAN", {"default": True}),
                "include_subdirs": ("BOOLEAN", {"default": False}),
                "unit": (["px", "cm", "inch"], {"default": "cm"}),
                "canvas_width": ("FLOAT", {"default": 15.2, "min": 1.0, "max": 10000.0, "step": 0.1}),
                "canvas_height": ("FLOAT", {"default": 10.1, "min": 1.0, "max": 10000.0, "step": 0.1}),
                "resolution": ("INT", {"default": 300, "min": 72, "max": 1200}),
                "photo_width": ("FLOAT", {"default": 3.5, "min": 1.0, "max": 10000.0, "step": 0.1}),
                "photo_height": ("FLOAT", {"default": 4.5, "min": 1.0, "max": 10000.0, "step": 0.1}),
                "horizontal_spacing": ("FLOAT", {"default": 0.1, "min": 0.0, "max": 100.0, "step": 0.05}),
                "vertical_spacing": ("FLOAT", {"default": 0.1, "min": 0.0, "max": 100.0, "step": 0.05}),
                "crop_mode": (["center_crop", "top_crop", "bottom_crop", "pad"], {"default": "center_crop"}),
                "auto_rotate": ("BOOLEAN", {"default": True}),
                "background_color": ("GHCOLOR", {"default": "#FFFFFF"}),
                "corner_radius": ("INT", {"default": 0, "min": 0, "max": 1000}),
                "stroke_px": ("INT", {"default": 0, "min": 0, "max": 50}),
                "stroke_color": ("GHCOLOR", {"default": "#364254"}),
                "show_filename": (["off", "filename_only", "filename+ext", "path+filename", "path+filename+ext", "dirname_only", "dirname+first_image"], {"default": "off"}),
                "font_selection": (fonts, {"default": "default"}),
                # Added priority display option
                "priority_display": (["left", "right"], {"default": "left"}),
                "font_color": ("GHCOLOR", {"default": "#000000"}),
                "font_size": ("INT", {"default": 24, "min": 0, "max": 150}),
                "safe_margin": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 200.0, "step": 0.1}),  # New safe margin parameter
            }
        }

    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("image", "Completion Report")
    FUNCTION = "process"
    CATEGORY = "💧 Goohai Toolbox/Layout"

    def process(self, **kwargs):
        params = self.preprocess_params(kwargs)
        file_list = self.get_file_list(params["input_folder"], params["include_subdirs"], params["image_format_filter"])
        
        if not file_list:
            raise ValueError("No valid image files found")

        layout_params = self.calculate_layout_params(params, len(file_list))
        
        if not params["enable_batch"]:
            layout_params["total_pages"] = 1
            layout_params["items_per_page"] = min(layout_params["items_per_page"], len(file_list))
            file_list = file_list[:layout_params["items_per_page"]]

        result_tensors = []
        start_num = self.get_start_index(params["output_folder"], params["output_filename"], params["save_format"])
        
        processed_count = layout_params["total_pages"] * layout_params["items_per_page"]
        report = f"Processed {min(len(file_list), processed_count)} images in total,\n arranged {layout_params['total_pages']} layouts,\n with {layout_params['items_per_page']} images per layout."

        first_canvas = None  # Used to store the first layout image
        
        for page in range(layout_params["total_pages"]):
            current_files = file_list[
                page*layout_params["items_per_page"] : (page+1)*layout_params["items_per_page"]
            ]
            images = self.load_current_page_img(current_files)
            
            # Determine if it is the last page and the image is insufficient for one page
            is_last_page = (page == layout_params["total_pages"] - 1)
            is_full_page = len(images) == layout_params["items_per_page"]
            
            canvas = self.generate_canvas(images, layout_params, params, is_last_page and not is_full_page)
            
            output_path = os.path.join(
                params["output_folder"], 
                f"{params['output_filename']}_{start_num + page:02d}.{params['save_format'].lower()}"
            )
            self.save_canvas(canvas, output_path, params)
            
            # Save only the first layout image
            if page == 0:
                first_canvas = canvas
                result_tensors.append(self.convert_to_tensor(canvas))
            
            del images, canvas

        # If no layout images, return empty tensor
        if first_canvas is None:
            return (torch.zeros(0), report)
        
        return (torch.stack(result_tensors), report)

    # ================ Core Methods ================
    def preprocess_params(self, raw_params):
        params = raw_params.copy()
        
        # Handle background color based on save format
        if params["save_format"] == "PNG":
            # PNG uses transparent background
            params["bg_color"] = (0, 0, 0, 0)
        else:
            # Other formats use user-specified color
            params["bg_color"] = self.parse_color(params["background_color"])
        
        # Convert safety margin to pixels
        params["safe_margin_px"] = int(convert_unit(params["safe_margin"], params["unit"], params["resolution"]))
        
        # Calculate the canvas size after deducting the safe margin
        params["canvas_width_px"] = int(convert_unit(params["canvas_width"], params["unit"], params["resolution"]))
        params["canvas_height_px"] = int(convert_unit(params["canvas_height"], params["unit"], params["resolution"]))
        params["avail_width_px"] = max(0, params["canvas_width_px"] - 2 * params["safe_margin_px"])
        params["avail_height_px"] = max(0, params["canvas_height_px"] - 2 * params["safe_margin_px"])
        
        params["photo_width_px"] = int(convert_unit(params["photo_width"], params["unit"], params["resolution"]))
        params["photo_height_px"] = int(convert_unit(params["photo_height"], params["unit"], params["resolution"]))
        # Modify spacing unit processing
        params["h_spacing_px"] = int(convert_unit(params["horizontal_spacing"], params["unit"], params["resolution"]))
        params["v_spacing_px"] = int(convert_unit(params["vertical_spacing"], params["unit"], params["resolution"]))
   
        if not os.path.isdir(params["input_folder"]):
            raise NotADirectoryError(f"Input path does not exist: {params['input_folder']}")
        os.makedirs(params["output_folder"], exist_ok=True)
        
        params["font"] = self.load_font(params["font_selection"], params["font_size"])
        
        params["stroke_color"] = self.parse_color(params["stroke_color"])
        params["text_color"] = self.parse_color(params["font_color"])
        
        # Added priority display parameter handling
        params["priority_display"] = raw_params.get("priority_display", "left")

        # Process output filename
        params["output_filename"] = params["output_filename"].strip() or "Goohai Layout"
        
        return params

    def load_font(self, font_choice, font_size):
        if font_choice != "default":
            current_dir = os.path.dirname(os.path.abspath(__file__))
            parent_dir = os.path.dirname(current_dir)
            font_path = os.path.join(parent_dir, "fonts", font_choice)
            try:
                return ImageFont.truetype(font_path, font_size)
            except Exception as e:
                print(f"Failed to load font: {str(e)}")
        
        try:
            font = ImageFont.load_default()
            return font.font_variant(size=font_size)
        except:
            raise RuntimeError("Failed to load system default font")

    def parse_color(self, color_input):
        # Process integer input (e.g., 0xFFFFFF)
        if isinstance(color_input, int):
            color_str = f"{color_input:06x}"  # Convert to 6-digit hex string
        else:
            color_str = str(color_input).lstrip('#')  # Handle string input
    
        # Process short format (e.g., #RGB to RRGGBB)
        length = len(color_str)
        if length in (3, 4):
            color_str = ''.join([c*2 for c in color_str])
    
        # Parse color value and add alpha channel
        return tuple(int(color_str[i:i+2], 16) for i in range(0, len(color_str), 2)) + (255,)*(4 - len(color_str)//2)

    # ================ File Processing ================
    def get_file_list(self, input_dir, include_subfolders, format_filter):
        format_map = {
            "all_images": ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.tif', '.tiff', '.bmp'),
            "JPG/JPEG": ('.jpg', '.jpeg'),
            "PNG": ('.png',),
            "BMP": ('.bmp',),
            "GIF": ('.gif',),
            "TIF/TIFF": ('.tif', '.tiff'),
            "WEBP": ('.webp',)
        }
        valid_exts = format_map.get(format_filter, format_map["all_images"])
        
        file_list = []
        if include_subfolders:
            for root, _, files in os.walk(input_dir):
                for f in files:
                    if f.lower().endswith(valid_exts):
                        rel_path = os.path.relpath(os.path.join(root, f), input_dir)
                        file_list.append((rel_path, os.path.join(root, f)))
        else:
            for f in os.listdir(input_dir):
                if f.lower().endswith(valid_exts):
                    file_list.append((f, os.path.join(input_dir, f)))
        return file_list

    def get_start_index(self, output_dir, base_name, save_format):
        existing_files = [f for f in os.listdir(output_dir) 
                         if f.startswith(f"{base_name}_") and f.lower().endswith(f".{save_format.lower()}")]
        max_num = 0
        for f in existing_files:
            try:
                num_part = f.rsplit("_", 1)[-1].split(".")[0]
                num = int(num_part)
                max_num = max(max_num, num)
            except (ValueError, IndexError):
                continue
        return max_num + 1

    # ================ Layout Calculation ================
    def calculate_layout_params(self, params, total_files):
        # calculate_text_height (only calculated when text under each image is needed)
        if params["show_filename"] in ["filename_only", "filename+ext", "path+filename", "path+filename+ext"]:
            text_height = self.calculate_text_height(params["font"])
        else:
            text_height = 0
        
        # Calculate layout using available size after deducting safe margin
        count_per_row = max(1, (params["avail_width_px"] - params["h_spacing_px"]) // 
                    (params["photo_width_px"] + params["h_spacing_px"]))
        count_per_column = max(1, (params["avail_height_px"] - params["v_spacing_px"]) // 
                    (params["photo_height_px"] + params["v_spacing_px"] + text_height))
        count_per_page = count_per_row * count_per_column
        
        if params["enable_batch"]:
            total_pages = math.ceil(total_files / count_per_page)
        else:
            total_pages = 1
            count_per_page = min(count_per_page, total_files)
        
        return {
            "per_row": count_per_row,
            "quantity_per_column": count_per_column,
            "items_per_page": count_per_page,
            "total_pages": total_pages,
            "text_height": text_height
        }

    def calculate_text_height(self, font):
        try:
            metrics = font.getmetrics()
            return metrics[0] + metrics[1] + 5 if isinstance(metrics, tuple) else font.size + 5
        except:
            return int(font.size * 1.2) + 5

    # ================ Image Processing ================
    def load_current_page_img(self, file_paths):
        images = []
        for rel_path, abs_path in file_paths:
            try:
                img = Image.open(abs_path).convert('RGBA')
                images.append((rel_path, img))
            except Exception as e:
                print(f"Failed to load image: {abs_path} - {str(e)}")
        return images

    def generate_canvas(self, images, layout_params, params, is_incomplete_page):
        # Use pre-processed background color
        canvas = Image.new('RGBA', 
                         (params["canvas_width_px"], params["canvas_height_px"]), 
                         params["bg_color"])
        draw = ImageDraw.Draw(canvas)
        
        # Content width and height calculation (based on available space within safe margin)
        content_width = layout_params["per_row"] * (params["photo_width_px"] + params["h_spacing_px"]) - params["h_spacing_px"]
        
        # Calculate the content height of the full version (full page)
        content_height_full = layout_params["quantity_per_column"] * (params["photo_height_px"] + params["v_spacing_px"] + layout_params["text_height"]) - params["v_spacing_px"]
        
        # Calculate the starting position of the full version (vertically centered within the safe margin)
        start_y_full = params["safe_margin_px"] + max(0, (params["avail_height_px"] - content_height_full) // 2)
        
        # Calculate the content height of the current page
        num_rows = math.ceil(len(images) / layout_params["per_row"])
        content_height_current = num_rows * (params["photo_height_px"] + params["v_spacing_px"] + layout_params["text_height"]) - params["v_spacing_px"]
        
        # Horizontally centered within safe margins
        start_x = params["safe_margin_px"] + max(0, (params["avail_width_px"] - content_width) // 2)
        
        # Vertical direction processing: if it is the last page and images are insufficient, use the top margin distance of the complete version
        if is_incomplete_page:
            start_y = start_y_full
        else:
            start_y = params["safe_margin_px"] + max(0, (params["avail_height_px"] - content_height_current) // 2)
        
        x, y = start_x, start_y
        
        # Initialize filename for the first image (for "dirname+first_image" option)
        first_image_name = None
        
        # Process filename display under each image
        for idx, (filename, img) in enumerate(images):
            # Record filename of the first image (for "dirname+first_image")
            if idx == 0:
                first_image_name = filename
                
            # Only display text under images when not "dirname_only"
            if params["show_filename"] != "dirname_only" and params["show_filename"] != "dirname+first_image":
                text, text_x, text_y = self.prepare_filename(
                    filename, params["show_filename"], x, y, 
                    params["photo_width_px"], params["photo_height_px"], 
                    params["font"]
                )
            else:
                text, text_x, text_y = None, 0, 0
            
            processed_img = self.process_single_img(
                img, 
                params["photo_width_px"], 
                params["photo_height_px"], 
                params["crop_mode"], 
                params["auto_rotate"], 
                params["bg_color"], 
                params["stroke_color"], 
                params["stroke_px"],
                params["corner_radius"]
            )
            
            canvas.paste(processed_img, (x, y), processed_img)
            if text:
                draw.text((text_x, text_y), text, fill=params["text_color"], font=params["font"])
            
            x += params["photo_width_px"] + params["h_spacing_px"]
            if (idx + 1) % layout_params["per_row"] == 0:
                x = start_x
                y += params["photo_height_px"] + params["v_spacing_px"] + layout_params["text_height"]
        
        # Process bottom text ("dirname_only" and "dirname+first_image")
        if params["show_filename"] in ["dirname_only", "dirname+first_image"]:
            if params["show_filename"] == "dirname_only":
                # Get basename of input folder (last directory name)
                folder_name = os.path.basename(os.path.normpath(params["input_folder"]))
                folder_name = folder_name if folder_name else "Root directory"
                text_content = folder_name
            else:  # "dirname+first_image"
                folder_name = os.path.basename(os.path.normpath(params["input_folder"]))
                folder_name = folder_name if folder_name else "Root directory"
                
                # Extract filename of first image (without extension)
                if first_image_name:
                    _, file_part = os.path.split(first_image_name)
                    file_name, _ = os.path.splitext(file_part)
                    text_content = f"{folder_name}_{file_name}"
                else:
                    text_content = f"{folder_name}_no_image"
            
            # Calculate the text width and available area width
            text_width = params["font"].getlength(text_content)
            available_width = params["avail_width_px"]
            
            # Calculate the margin limit (0.5% of the entire canvas width)
            margin_bound = int(0.005 * params["canvas_width_px"])
            
            if text_width <= available_width:
                # Text width within available width, centered display
                text_x = params["safe_margin_px"] + (available_width - text_width) // 2
            else:
                # Text width exceeds available width, adjust according to "priority_display" option
                if params["priority_display"] == "left":
                    # Start from a position 0.5% of the canvas width to the left within the safe margin
                    text_x = params["safe_margin_px"] + margin_bound
                else:  # "right"
                    # Text right aligns with the position 0.5% of canvas width from the right safety margin
                    text_x = params["safe_margin_px"] + available_width - text_width - margin_bound
            
            # Text y-coordinate remains unchanged
            text_y = params["canvas_height_px"] - params["safe_margin_px"] - self.calculate_text_height(params["font"]) - 50
            
            # Draw folder name
            draw.text((text_x, text_y), text_content, fill=params["text_color"], font=params["font"])
        
        return canvas

    def prepare_filename(self, filename, show_mode, x, y, img_w, img_h, font):
        if show_mode == "off" or show_mode == "dirname_only" or show_mode == "dirname+first_image":
            return None, 0, 0
        
        path_part, file_part = os.path.split(filename)
        name_part, ext_part = os.path.splitext(file_part)
    
        # Construct text based on display mode
        if show_mode == "filename_only":
            text = name_part
        elif show_mode == "filename+ext":
            text = file_part
        elif show_mode == "path+filename":
            text = os.path.join(path_part, name_part)
        elif show_mode == "path+filename+ext":
            text = filename
        else:
            text = ""

        max_width = img_w
        ellipsis = "…"
    
        # If original text does not need truncation
        if font.getlength(text) <= max_width:
            return text, x + (img_w - font.getlength(text)) // 2, y + img_h + 2
    
        ellipsis_width = font.getlength(ellipsis)
        available_width = max_width - ellipsis_width
    
        # Initialize candidate text as ellipsis (handle extreme cases)
        candidate = ellipsis
    
        if available_width > 0:
            front_max = available_width // 2
            back_max = available_width - front_max

            # Get front retained content
            front_part = ""
            current_front = 0
            for char in text:
                char_width = font.getlength(char)
                if current_front + char_width > front_max:
                    break
                front_part += char
                current_front += char_width

            # Get back retained content
            back_part = ""
            current_back = 0
            for char in reversed(text):
                char_width = font.getlength(char)
                if current_back + char_width > back_max:
                    break
                back_part = char + back_part
                current_back += char_width

            candidate = front_part + ellipsis + back_part

        # Final width validation
        while font.getlength(candidate) > max_width and len(candidate) > 1:
            candidate = candidate[:-1]  # Force truncate until width is appropriate

        # Minimum retention logic (retain at least 1 character at start and end)
        if len(candidate) < 4 and len(text) >= 2:
            new_candidate = text[0] + ellipsis + text[-1]
            if font.getlength(new_candidate) <= max_width:
                candidate = new_candidate
            elif font.getlength(ellipsis) <= max_width:
                candidate = ellipsis
            else:
                candidate = ""

        # Calculate the final coordinates
        text_width = font.getlength(candidate)
        return candidate, x + (img_w - text_width) // 2, y + img_h + 2

    def process_single_img(self, img, target_w, target_h, crop_mode, auto_rotate, bg_color, stroke_color, stroke_size, corner_radius):
        # Preprocess image
        if auto_rotate:
            target_ratio = target_w / target_h
            orig_ratio = img.width / img.height
            if (target_ratio < 1 and orig_ratio > 1) or (target_ratio > 1 and orig_ratio < 1):
                img = img.rotate(90, expand=True)
        
        # Modify crop mode processing logic
        if crop_mode == "pad":
            processed = ImageOps.pad(img, (target_w, target_h), color=bg_color, centering=(0.5, 0.5))
        else:
            # Set cropping position parameters
            if crop_mode == "center_crop":
                centering = (0.5, 0.5)  # Centered horizontally and vertically
            elif crop_mode == "top_crop":
                centering = (0.5, 0)    # Horizontally centered, vertically top-aligned
            elif crop_mode == "bottom_crop":
                centering = (0.5, 1)    # Horizontally centered, vertically bottom-aligned
            else:
                centering = (0.5, 0.5)  # Default center alignment
            
            processed = ImageOps.fit(img, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=centering)
        
        # Optimize rounded corner processing (4x super sampling)
        if corner_radius > 0:
            mask = Image.new('L', (target_w*4, target_h*4), 0)
            draw = ImageDraw.Draw(mask)
            draw.rounded_rectangle(
                [(0, 0), (target_w*4, target_h*4)],
                radius=corner_radius*4,
                fill=255
            )
            mask = mask.resize((target_w, target_h), Image.Resampling.LANCZOS)
            alpha = processed.split()[-1]
            alpha = Image.composite(alpha, Image.new('L', alpha.size, 0), mask)
            processed.putalpha(alpha)

        # Improved stroke processing logic - fix overlay order issue
        if stroke_size > 0:
            # Draw stroke using super sampling
            scale = 4
            scaled_size = stroke_size * scale
            scaled_w = target_w * scale
            scaled_h = target_h * scale
            
            # Create stroke layer
            stroke_layer = Image.new('RGBA', (scaled_w, scaled_h))
            draw = ImageDraw.Draw(stroke_layer)
        
            # Draw external shape
            if corner_radius > 0:
                cr = corner_radius * scale
                draw.rounded_rectangle(
                    [(0, 0), (scaled_w, scaled_h)],
                    radius=cr,
                    fill=stroke_color
                )
                # Draw internal shape (shrink stroke pixels)
                inner_rect = (
                    scaled_size, 
                    scaled_size, 
                    scaled_w - scaled_size, 
                    scaled_h - scaled_size
                )
                inner_radius = max(0, cr - scaled_size)
                draw.rounded_rectangle(
                    inner_rect,
                    radius=inner_radius,
                    fill=(0,0,0,0)  # Transparent fill
                )
            else:
                draw.rectangle(
                    [(0, 0), (scaled_w, scaled_h)],
                    fill=stroke_color
                )
                # Draw internal rectangle
                draw.rectangle(
                    [
                        (scaled_size, scaled_size),
                        (scaled_w - scaled_size, scaled_h - scaled_size)
                    ],
                    fill=(0,0,0,0)
                )
            
            # Shrink stroke layer and apply anti-aliasing
            stroke_layer = stroke_layer.resize((target_w, target_h), Image.Resampling.LANCZOS)
            
            # Fix: place stroke layer above image, not below
            processed = Image.alpha_composite(processed, stroke_layer)

        return processed

    # ================ Output Methods ================
    def save_canvas(self, canvas, output_path, params):
        if params["save_format"] == "JPG":
            # Convert to RGB and fill background color
            rgb_canvas = Image.new("RGB", canvas.size, params["bg_color"][:3])
            rgb_canvas.paste(canvas, mask=canvas.split()[-1])
            rgb_canvas.save(
                output_path,
                format="JPEG",
                quality=100,
                subsampling=0,
                dpi=(params["resolution"], params["resolution"])
            )
        else:
            canvas.save(
                output_path,
                format="PNG",
                optimize=False,
                dpi=(params["resolution"], params["resolution"])
            )

    def convert_to_tensor(self, canvas):
        return torch.from_numpy(
            np.array(canvas.convert("RGB")).astype(np.float32) / 255.0
        )

NODE_CLASS_MAPPINGS = {"GH_BatchLayout": GH_BatchLayout}
NODE_DISPLAY_NAME_MAPPINGS = {"GH_BatchLayout": "Goohai Batch Auto Layout"}
