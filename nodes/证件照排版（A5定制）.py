import os
import math
from PIL import Image, ImageDraw, ImageFont, ImageOps
import numpy as np
import torch
import folder_paths

class GuHaiIDPhotoLayout:
    def __init__(self):
        pass

    @classmethod
    def INPUT_TYPES(cls):
        # Get font file list
        current_dir = os.path.dirname(os.path.abspath(__file__))
        parent_dir = os.path.dirname(current_dir)
        font_dir = os.path.join(parent_dir, "fonts")
        font_files = []
        if os.path.exists(font_dir) and os.path.isdir(font_dir):
            font_files = [f for f in os.listdir(font_dir) if f.lower().endswith(('.ttf', '.otf', '.ttc'))]

        return {
            "required": {
                "image": ("IMAGE",),
                "size_selection": (
                    ["small_1_inch_14_sheets", "standard_1_inch_12_sheets", "large_1_inch_8_sheets", "small_2_inch_8_sheets",
                     "standard_2_inch_8_sheets", "large_2_inch_8_sheets", "small_1_inch_9_sheets_small_2_inch_4_sheets",
                     "1_inch_8_sheets_small_2_inch_4_sheets", "1_inch_8_sheets_2_inch_4_sheets", "22x32_8_sheets_31x46_4_sheets",
                     "1_inch_8_sheets_large_1_inch_4_sheets", "2.4 x 3.4 + 3.3 x 4.8 no spacing", "3_4_x_4_9_no_spacing"],
                ),
                "DPI": ("INT", {"default": 300, "min": 72, "max": 3000, "step": 1}),
                "stroke_width": ("INT", {"default": 1, "min": 0, "max": 50, "step": 1}),
                "stroke_color": ("COLOR", {"default": "#000000"}),
                "filename": ("STRING", {"default": "ID Photo"}),
                "font": (font_files,) if font_files else (["no_available_fonts"],),
                "text_size": ("INT", {"default": 12, "min": 0, "max": 100, "step": 1})
            }
        }

    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("Layout Image", "Size Name")
    FUNCTION = "layout_photos"
    CATEGORY = "💧 Goohai Toolbox/ID Photo"

    def cm_to_pixel(self, cm, dpi):
        """Convert centimeters to pixels"""
        return int(cm * dpi / 2.54)

    def crop_image_to_ratio(self, img, target_width_cm, target_height_cm, dpi):
        """Crop Image to Target Aspect Ratio, Centered Crop"""
        # Convert to pixels
        target_width = self.cm_to_pixel(target_width_cm, dpi)
        target_height = self.cm_to_pixel(target_height_cm, dpi)
        target_ratio = target_width / target_height

        # Calculate original image aspect ratio
        img_width, img_height = img.size
        img_ratio = img_width / img_height

        # Determine scaling ratio
        if img_ratio > target_ratio:
            # Image is wider, scale by height
            scale = target_height / img_height
            new_width = int(img_width * scale)
            new_height = target_height
            # Center crop width
            crop_x = (new_width - target_width) // 2
            img = img.resize((new_width, new_height), Image.LANCZOS)
            img = img.crop((crop_x, 0, crop_x + target_width, target_height))
        else:
            # Image is taller, scale by width
            scale = target_width / img_width
            new_width = target_width
            new_height = int(img_height * scale)
            # Center crop height
            crop_y = (new_height - target_height) // 2
            img = img.resize((new_width, new_height), Image.LANCZOS)
            img = img.crop((0, crop_y, target_width, crop_y + target_height))

        return img

    def add_border(self, img, width, color):
        """Add Border to Image"""
        if width <= 0:
            return img
        return ImageOps.expand(img, border=width, fill=color)

    def layout_photos(self, image, size_selection, DPI, stroke_width, stroke_color, filename, font, text_size):
        # A5 landscape size is 21 x 14.8 cm
        a5_width_cm = 21  # Landscape width
        a5_height_cm = 14.8  # Landscape height

        # Convert to pixels
        canvas_width = self.cm_to_pixel(a5_width_cm, DPI)
        canvas_height = self.cm_to_pixel(a5_height_cm, DPI)

        # Create white canvas
        canvas = Image.new('RGB', (canvas_width, canvas_height), color='white')
        draw = ImageDraw.Draw(canvas)

        # Convert color format
        if stroke_color.startswith('#'):
            stroke_color = tuple(int(stroke_color[i:i+2], 16) for i in (1, 3, 5))

        # Get the first image from the batch
        if isinstance(image, torch.Tensor):
            image = image[0].cpu().numpy()
            image = (image * 255).astype(np.uint8)
            image = Image.fromarray(image)
        else:
            image = image[0]

        # Define various ID photo sizes (cm)
        sizes = {
            "small_1_inch": (2.2, 3.2),
            "std 1-inch": (2.5, 3.5),
            "large_1_inch": (3.3, 4.8),
            "small 2-inch": (3.5, 4.5),
            "standard_2_inch": (3.5, 5),
            "large_2_inch": (3.5, 5.3),
            "2-inch": (3.5, 5),  # Alias for standard 2-inch
            "22x32": (2.2, 3.2),
            "31x46": (3.1, 4.6)
        }

        # spacing (cm)
        spacing_cm = 0.4
        spacing = self.cm_to_pixel(spacing_cm, DPI)

        # Initialize total_height variable to prevent unassigned error
        total_height = 0

        # Layout based on selected size
        if size_selection == "small_1_inch_14_sheets":
            # Small 1-inch 14 photos: 7 horizontally, 2 vertically
            w, h = sizes["small_1_inch"]
            photo_width = self.cm_to_pixel(w, DPI)
            photo_height = self.cm_to_pixel(h, DPI)

            # Calculate the total width and height
            total_width = 7 * photo_width + 6 * spacing
            total_height = 2 * photo_height + 1 * spacing

            # Calculate the starting position (centered)
            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            # Crop photo
            cropped_img = self.crop_image_to_ratio(image, w, h, DPI)
            # Add border
            if stroke_width > 0:
                cropped_img = self.add_border(cropped_img, stroke_width, stroke_color)

            # Layout
            for row in range(2):
                for col in range(7):
                    x = start_x + col * (photo_width + spacing)
                    y = start_y + row * (photo_height + spacing)
                    canvas.paste(cropped_img, (x, y))

        elif size_selection == "standard_1_inch_12_sheets":
            # Standard 1-inch 12 copies: 6 horizontal, 2 vertical
            w, h = sizes["std 1-inch"]
            photo_width = self.cm_to_pixel(w, DPI)
            photo_height = self.cm_to_pixel(h, DPI)

            total_width = 6 * photo_width + 5 * spacing
            total_height = 2 * photo_height + 1 * spacing

            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            cropped_img = self.crop_image_to_ratio(image, w, h, DPI)
            if stroke_width > 0:
                cropped_img = self.add_border(cropped_img, stroke_width, stroke_color)

            for row in range(2):
                for col in range(6):
                    x = start_x + col * (photo_width + spacing)
                    y = start_y + row * (photo_height + spacing)
                    canvas.paste(cropped_img, (x, y))

        elif size_selection == "large_1_inch_8_sheets":
            # Large 1-inch 8 photos: 4 horizontal, 2 vertical
            w, h = sizes["large_1_inch"]
            photo_width = self.cm_to_pixel(w, DPI)
            photo_height = self.cm_to_pixel(h, DPI)

            total_width = 4 * photo_width + 3 * spacing
            total_height = 2 * photo_height + 1 * spacing

            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            cropped_img = self.crop_image_to_ratio(image, w, h, DPI)
            if stroke_width > 0:
                cropped_img = self.add_border(cropped_img, stroke_width, stroke_color)

            for row in range(2):
                for col in range(4):
                    x = start_x + col * (photo_width + spacing)
                    y = start_y + row * (photo_height + spacing)
                    canvas.paste(cropped_img, (x, y))

        elif size_selection == "small_2_inch_8_sheets":
            # Small 2-inch 8 photos: 4 horizontally, 2 vertically
            w, h = sizes["small 2-inch"]
            photo_width = self.cm_to_pixel(w, DPI)
            photo_height = self.cm_to_pixel(h, DPI)

            total_width = 4 * photo_width + 3 * spacing
            total_height = 2 * photo_height + 1 * spacing

            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            cropped_img = self.crop_image_to_ratio(image, w, h, DPI)
            if stroke_width > 0:
                cropped_img = self.add_border(cropped_img, stroke_width, stroke_color)

            for row in range(2):
                for col in range(4):
                    x = start_x + col * (photo_width + spacing)
                    y = start_y + row * (photo_height + spacing)
                    canvas.paste(cropped_img, (x, y))

        elif size_selection == "standard_2_inch_8_sheets":
            # Standard 2-inch 8 copies: 4 horizontal, 2 vertical
            w, h = sizes["standard_2_inch"]
            photo_width = self.cm_to_pixel(w, DPI)
            photo_height = self.cm_to_pixel(h, DPI)

            total_width = 4 * photo_width + 3 * spacing
            total_height = 2 * photo_height + 1 * spacing

            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            cropped_img = self.crop_image_to_ratio(image, w, h, DPI)
            if stroke_width > 0:
                cropped_img = self.add_border(cropped_img, stroke_width, stroke_color)

            for row in range(2):
                for col in range(4):
                    x = start_x + col * (photo_width + spacing)
                    y = start_y + row * (photo_height + spacing)
                    canvas.paste(cropped_img, (x, y))

        elif size_selection == "large_2_inch_8_sheets":
            # Large 2-inch 8 photos: 4 horizontal, 2 vertical
            w, h = sizes["large_2_inch"]
            photo_width = self.cm_to_pixel(w, DPI)
            photo_height = self.cm_to_pixel(h, DPI)

            total_width = 4 * photo_width + 3 * spacing
            total_height = 2 * photo_height + 1 * spacing

            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            cropped_img = self.crop_image_to_ratio(image, w, h, DPI)
            if stroke_width > 0:
                cropped_img = self.add_border(cropped_img, stroke_width, stroke_color)

            for row in range(2):
                for col in range(4):
                    x = start_x + col * (photo_width + spacing)
                    y = start_y + row * (photo_height + spacing)
                    canvas.paste(cropped_img, (x, y))

        elif size_selection == "small_1_inch_9_sheets_small_2_inch_4_sheets":
            # Left: Small 1-inch 9 photos (3 horizontally, 3 vertically)
            w1, h1 = sizes["small_1_inch"]
            w2, h2 = sizes["small 2-inch"]

            photo1_width = self.cm_to_pixel(w1, DPI)
            photo1_height = self.cm_to_pixel(h1, DPI)
            photo2_width = self.cm_to_pixel(w2, DPI)
            photo2_height = self.cm_to_pixel(h2, DPI)

            # Calculate the total size on the left
            left_width = 3 * photo1_width + 2 * spacing
            left_height = 3 * photo1_height + 2 * spacing

            # Calculate total right-side size
            right_width = 2 * photo2_width + 1 * spacing
            right_height = 2 * photo2_height + 1 * spacing

            # Overall total size
            total_width = left_width + right_width + spacing
            total_height = max(left_height, right_height)

            # Starting position (centered)
            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            # Left layout
            cropped_img1 = self.crop_image_to_ratio(image, w1, h1, DPI)
            if stroke_width > 0:
                cropped_img1 = self.add_border(cropped_img1, stroke_width, stroke_color)

            for row in range(3):
                for col in range(3):
                    x = start_x + col * (photo1_width + spacing)
                    y = start_y + row * (photo1_height + spacing)
                    canvas.paste(cropped_img1, (x, y))

            # Right layout
            cropped_img2 = self.crop_image_to_ratio(image, w2, h2, DPI)
            if stroke_width > 0:
                cropped_img2 = self.add_border(cropped_img2, stroke_width, stroke_color)

            right_start_x = start_x + left_width + spacing
            for row in range(2):
                for col in range(2):
                    x = right_start_x + col * (photo2_width + spacing)
                    y = start_y + row * (photo2_height + spacing)
                    canvas.paste(cropped_img2, (x, y))

        elif size_selection == "1_inch_8_sheets_small_2_inch_4_sheets":
            # Left: Standard 1-inch 8 photos (rotated 90 degrees, 2 horizontally, 4 vertically)
            # Right: Small 2-inch 4 images (horizontal 2, vertical 2)
            w1, h1 = sizes["std 1-inch"]
            w2, h2 = sizes["small 2-inch"]

            # Dimensions swap after rotation
            rotated_w1 = h1
            rotated_h1 = w1

            photo1_width = self.cm_to_pixel(rotated_w1, DPI)
            photo1_height = self.cm_to_pixel(rotated_h1, DPI)
            photo2_width = self.cm_to_pixel(w2, DPI)
            photo2_height = self.cm_to_pixel(h2, DPI)

            # Calculate the total size on the left
            left_width = 2 * photo1_width + 1 * spacing
            left_height = 4 * photo1_height + 3 * spacing

            # Calculate total right-side size
            right_width = 2 * photo2_width + 1 * spacing
            right_height = 2 * photo2_height + 1 * spacing

            # Overall total size
            total_width = left_width + right_width + spacing
            total_height = max(left_height, right_height)

            # Starting position (centered)
            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            # Left layout (rotated 90 degrees)
            cropped_img1 = self.crop_image_to_ratio(image, w1, h1, DPI)
            # Rotate 90 degrees counter-clockwise
            cropped_img1 = cropped_img1.rotate(90, expand=True)
            if stroke_width > 0:
                cropped_img1 = self.add_border(cropped_img1, stroke_width, stroke_color)

            for row in range(4):
                for col in range(2):
                    x = start_x + col * (photo1_width + spacing)
                    y = start_y + row * (photo1_height + spacing)
                    canvas.paste(cropped_img1, (x, y))

            # Right layout
            cropped_img2 = self.crop_image_to_ratio(image, w2, h2, DPI)
            if stroke_width > 0:
                cropped_img2 = self.add_border(cropped_img2, stroke_width, stroke_color)

            right_start_x = start_x + left_width + spacing
            for row in range(2):
                for col in range(2):
                    x = right_start_x + col * (photo2_width + spacing)
                    y = start_y + row * (photo2_height + spacing)
                    canvas.paste(cropped_img2, (x, y))

        elif size_selection == "1_inch_8_sheets_2_inch_4_sheets":
            # Left: Standard 1-inch 8 photos (rotated 90 degrees, 2 horizontally, 4 vertically)
            # Right: Standard 2-inch 4 images (horizontal 2, vertical 2)
            w1, h1 = sizes["std 1-inch"]
            w2, h2 = sizes["standard_2_inch"]

            # Dimensions swap after rotation
            rotated_w1 = h1
            rotated_h1 = w1

            photo1_width = self.cm_to_pixel(rotated_w1, DPI)
            photo1_height = self.cm_to_pixel(rotated_h1, DPI)
            photo2_width = self.cm_to_pixel(w2, DPI)
            photo2_height = self.cm_to_pixel(h2, DPI)

            # Calculate the total size on the left
            left_width = 2 * photo1_width + 1 * spacing
            left_height = 4 * photo1_height + 3 * spacing

            # Calculate total right-side size
            right_width = 2 * photo2_width + 1 * spacing
            right_height = 2 * photo2_height + 1 * spacing

            # Overall total size
            total_width = left_width + right_width + spacing
            total_height = max(left_height, right_height)

            # Starting position (centered)
            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            # Left layout (rotated 90 degrees)
            cropped_img1 = self.crop_image_to_ratio(image, w1, h1, DPI)
            # Rotate 90 degrees counter-clockwise
            cropped_img1 = cropped_img1.rotate(90, expand=True)
            if stroke_width > 0:
                cropped_img1 = self.add_border(cropped_img1, stroke_width, stroke_color)

            for row in range(4):
                for col in range(2):
                    x = start_x + col * (photo1_width + spacing)
                    y = start_y + row * (photo1_height + spacing)
                    canvas.paste(cropped_img1, (x, y))

            # Right layout
            cropped_img2 = self.crop_image_to_ratio(image, w2, h2, DPI)
            if stroke_width > 0:
                cropped_img2 = self.add_border(cropped_img2, stroke_width, stroke_color)

            right_start_x = start_x + left_width + spacing
            for row in range(2):
                for col in range(2):
                    x = right_start_x + col * (photo2_width + spacing)
                    y = start_y + row * (photo2_height + spacing)
                    canvas.paste(cropped_img2, (x, y))

        elif size_selection == "22x32_8_sheets_31x46_4_sheets":
            # Use portrait A5 canvas (14.8cm x 21cm)
            a5_width_cm = 14.8  # Portrait width
            a5_height_cm = 21   # Portrait height

            # Convert to pixels
            canvas_width = self.cm_to_pixel(a5_width_cm, DPI)
            canvas_height = self.cm_to_pixel(a5_height_cm, DPI)

            # Create white canvas
            canvas = Image.new('RGB', (canvas_width, canvas_height), color='white')
            draw = ImageDraw.Draw(canvas)

            # Define two sizes
            w1, h1 = 2.2, 3.2   # 22x32 mm
            w2, h2 = 3.1, 4.6   # 31x46 mm

            # Convert to pixels
            photo1_width = self.cm_to_pixel(w1, DPI)
            photo1_height = self.cm_to_pixel(h1, DPI)
            photo2_width = self.cm_to_pixel(w2, DPI)
            photo2_height = self.cm_to_pixel(h2, DPI)

            # spacing (cm)
            spacing_cm = 0.3
            spacing = self.cm_to_pixel(spacing_cm, DPI)

            # Starting Y position: 2cm from top
            start_y = self.cm_to_pixel(2, DPI)

            # Crop photo 1 (22x32)
            cropped_img1 = self.crop_image_to_ratio(image, w1, h1, DPI)
            if stroke_width > 0:
                cropped_img1 = self.add_border(cropped_img1, stroke_width, stroke_color)

            # Crop photo 2 (31x46), and rotate 90 degrees
            cropped_img2 = self.crop_image_to_ratio(image, w2, h2, DPI)
            cropped_img2 = cropped_img2.rotate(90, expand=True)  # Rotate 90 degrees
            if stroke_width > 0:
                cropped_img2 = self.add_border(cropped_img2, stroke_width, stroke_color)

            # First row: 4 photos of 22x32
            row1_width = 4 * photo1_width + 3 * spacing
            start_x1 = (canvas_width - row1_width) // 2

            for col in range(4):
                x = start_x1 + col * (photo1_width + spacing)
                y = start_y
                canvas.paste(cropped_img1, (x, y))

            # Second row: 4 photos of 22x32
            start_y2 = start_y + photo1_height + spacing
            for col in range(4):
                x = start_x1 + col * (photo1_width + spacing)
                y = start_y2
                canvas.paste(cropped_img1, (x, y))

            # Third row: 2 photos of 31x46 (rotated)
            # Dimensions after rotation
            rotated_photo2_width = self.cm_to_pixel(h2, DPI)  # Width after rotation is the original height
            rotated_photo2_height = self.cm_to_pixel(w2, DPI)  # Height after rotation is the original width

            row3_width = 2 * rotated_photo2_width + 1 * spacing
            start_x3 = (canvas_width - row3_width) // 2
            start_y3 = start_y2 + photo1_height + spacing

            for col in range(2):
                x = start_x3 + col * (rotated_photo2_width + spacing)
                y = start_y3
                canvas.paste(cropped_img2, (x, y))

            # Fourth row: 2 photos of 31x46 (rotated)
            start_y4 = start_y3 + rotated_photo2_height + spacing
            for col in range(2):
                x = start_x3 + col * (rotated_photo2_width + spacing)
                y = start_y4
                canvas.paste(cropped_img2, (x, y))

            # Calculate the total height for text positioning
            total_height = start_y4 + rotated_photo2_height - start_y

        # ==================== New layout logic added ====================

        elif size_selection == "1_inch_8_sheets_large_1_inch_4_sheets":
            # A5 landscape canvas 21 x 14.8 cm
            # Left: Standard 1-inch (2.5x3.5) 8 photos, counter-clockwise rotated 90 degrees becomes 3.5x2.5, 4 rows 2 columns
            # Right: Large 1-inch (3.3x4.8) 4 images, no rotation, 2 rows 2 columns
            # spacing：0.35cm
            w1, h1 = 2.5, 3.5    # Standard 1 inch original size
            w2, h2 = 3.3, 4.8    # Large 1 inch size

            # Dimensions swap after rotation
            rotated_w1 = h1  # 3.5
            rotated_h1 = w1  # 2.5

            photo1_width = self.cm_to_pixel(rotated_w1, DPI)   # Width after rotation 3.5
            photo1_height = self.cm_to_pixel(rotated_h1, DPI)  # Height after rotation 2.5
            photo2_width = self.cm_to_pixel(w2, DPI)            # 3.3
            photo2_height = self.cm_to_pixel(h2, DPI)           # 4.8

            # spacing 0.35cm
            sp = self.cm_to_pixel(0.35, DPI)

            # Left: 4 rows 2 columns
            left_width = 2 * photo1_width + 1 * sp
            left_height = 4 * photo1_height + 3 * sp

            # Right: 2 rows 2 columns
            right_width = 2 * photo2_width + 1 * sp
            right_height = 2 * photo2_height + 1 * sp

            # Overall total size
            total_width = left_width + sp + right_width
            total_height = max(left_height, right_height)

            # Center start position
            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            # Left layout (counter-clockwise rotated 90 degrees)
            cropped_img1 = self.crop_image_to_ratio(image, w1, h1, DPI)
            cropped_img1 = cropped_img1.rotate(90, expand=True)
            if stroke_width > 0:
                cropped_img1 = self.add_border(cropped_img1, stroke_width, stroke_color)

            for row in range(4):
                for col in range(2):
                    x = start_x + col * (photo1_width + sp)
                    y = start_y + row * (photo1_height + sp)
                    canvas.paste(cropped_img1, (x, y))

            # Right layout (no rotation)
            cropped_img2 = self.crop_image_to_ratio(image, w2, h2, DPI)
            if stroke_width > 0:
                cropped_img2 = self.add_border(cropped_img2, stroke_width, stroke_color)

            right_start_x = start_x + left_width + sp
            for row in range(2):
                for col in range(2):
                    x = right_start_x + col * (photo2_width + sp)
                    y = start_y + row * (photo2_height + sp)
                    canvas.paste(cropped_img2, (x, y))

        elif size_selection == "2.4 x 3.4 + 3.3 x 4.8 no spacing":
            # A5 landscape canvas 21 x 14.8 cm
            # Left: 2.4x3.4 8 photos, counter-clockwise rotated 90 degrees becomes 3.4x2.4, 4 rows 2 columns
            # Right: Large 1-inch (3.3x4.8) 4 images, no rotation, 2 rows 2 columns
            # spacing: 0 (no spacing)
            w1, h1 = 2.4, 3.4    # Original size on the left
            w2, h2 = 3.3, 4.8    # Large 1 inch size

            # Dimensions swap after rotation
            rotated_w1 = h1  # 3.4
            rotated_h1 = w1  # 2.4

            photo1_width = self.cm_to_pixel(rotated_w1, DPI)   # Width after rotation 3.4
            photo1_height = self.cm_to_pixel(rotated_h1, DPI)  # Height after rotation 2.4
            photo2_width = self.cm_to_pixel(w2, DPI)            # 3.3
            photo2_height = self.cm_to_pixel(h2, DPI)           # 4.8

            # No spacing
            sp = 0

            # Left: 4 rows 2 columns
            left_width = 2 * photo1_width + sp
            left_height = 4 * photo1_height + 3 * sp

            # Right: 2 rows 2 columns
            right_width = 2 * photo2_width + sp
            right_height = 2 * photo2_height + sp

            # Overall total size
            total_width = left_width + sp + right_width
            total_height = max(left_height, right_height)

            # Center start position
            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            # Left layout (counter-clockwise rotated 90 degrees)
            cropped_img1 = self.crop_image_to_ratio(image, w1, h1, DPI)
            cropped_img1 = cropped_img1.rotate(90, expand=True)
            if stroke_width > 0:
                cropped_img1 = self.add_border(cropped_img1, stroke_width, stroke_color)

            for row in range(4):
                for col in range(2):
                    x = start_x + col * (photo1_width + sp)
                    y = start_y + row * (photo1_height + sp)
                    canvas.paste(cropped_img1, (x, y))

            # Right layout (no rotation)
            cropped_img2 = self.crop_image_to_ratio(image, w2, h2, DPI)
            if stroke_width > 0:
                cropped_img2 = self.add_border(cropped_img2, stroke_width, stroke_color)

            right_start_x = start_x + left_width + sp
            for row in range(2):
                for col in range(2):
                    x = right_start_x + col * (photo2_width + sp)
                    y = start_y + row * (photo2_height + sp)
                    canvas.paste(cropped_img2, (x, y))

        elif size_selection == "3_4_x_4_9_no_spacing":
            # A5 landscape canvas 21 x 14.8 cm
            # 8 photos of 3.4x4.9, 2 rows 4 columns directly stitched, spacing is 0
            w, h = 3.4, 4.9
            photo_width = self.cm_to_pixel(w, DPI)
            photo_height = self.cm_to_pixel(h, DPI)

            # No spacing
            sp = 0

            # Total width and height
            total_width = 4 * photo_width + 3 * sp
            total_height = 2 * photo_height + sp

            # Center start position
            start_x = (canvas_width - total_width) // 2
            start_y = (canvas_height - total_height) // 2

            cropped_img = self.crop_image_to_ratio(image, w, h, DPI)
            if stroke_width > 0:
                cropped_img = self.add_border(cropped_img, stroke_width, stroke_color)

            for row in range(2):
                for col in range(4):
                    x = start_x + col * (photo_width + sp)
                    y = start_y + row * (photo_height + sp)
                    canvas.paste(cropped_img, (x, y))

        # ==================== End of new layout logic ====================

        # Add filename and size name text (if text size is not 0)
        if text_size > 0 and font and font != "no_available_fonts":
            try:
                # load_font
                current_dir = os.path.dirname(os.path.abspath(__file__))
                parent_dir = os.path.dirname(current_dir)
                font_path = os.path.join(parent_dir, "fonts", font)
                font_obj = ImageFont.truetype(font_path, text_size)

                # Create combined text: filename + " | " + size_selection
                display_text = f"{filename} | {size_selection}"

                # Calculate the text position (Y value at the bottom of all photos + 0.5 cm)
                if size_selection == "22x32_8_sheets_31x46_4_sheets":
                    text_y = start_y + total_height + self.cm_to_pixel(0.5, DPI)
                else:
                    text_y = start_y + total_height + self.cm_to_pixel(0.5, DPI)

                # Horizontal centering
                text_bbox = draw.textbbox((0, 0), display_text, font=font_obj)
                text_width = text_bbox[2] - text_bbox[0]
                text_x = (canvas_width - text_width) // 2

                # Draw text (black)
                draw.text((text_x, text_y), display_text, font=font_obj, fill=(0, 0, 0))
            except Exception as e:
                print(f"Error adding text: {e}")

        # Convert to format required by ComfyUI
        canvas_np = np.array(canvas).astype(np.float32) / 255.0
        canvas_tensor = torch.from_numpy(canvas_np).unsqueeze(0)

        # Return typeset image and size name
        return (canvas_tensor, size_selection)

# Node registration
NODE_CLASS_MAPPINGS = {
    "孤海-证件照排版（A5定制）": GuHaiIDPhotoLayout
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海-证件照排版（A5定制）": "Goohai - ID photo layout (A5 custom)"
}
