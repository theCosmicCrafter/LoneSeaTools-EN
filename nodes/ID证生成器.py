import os
import re
import torch
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from datetime import datetime
from nodes import MAX_RESOLUTION

class IDInfoNode:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "name": ("STRING", {"default": "Zhang San"}),
                "gender": ("STRING", {"default": "Male", "choices": ["Male", "Female"]}),
                "ethnicity": ("STRING", {"default": "Han"}),
                "birth_date": ("STRING", {"default": "19850802"}),
                "address": ("STRING", {"default": "Room X, Building X, Example Community, Example Street, Chaoyang District, Beijing"}),
                "id_number": ("STRING", {"default": "110101198508021234"}),
            }
        }
    
    RETURN_TYPES = ("ID_INFO", "STRING")
    RETURN_NAMES = ("personal_info", "prompt")
    FUNCTION = "generate_id_info"
    CATEGORY = "💧Goohai Toolbox/ID Photo"

    def generate_id_info(self, name, gender, ethnicity, birth_date, address, id_number):
        # Validate birth date format
        digits = re.sub(r'\D', '', birth_date)
        if len(digits) != 8:
            raise ValueError(f"Invalid birth date format: '{birth_date}' — must contain 8 digits")
        
        # Calculate age
        try:
            birth_year = int(digits[0:4])
            birth_month = int(digits[4:6])
            birth_day = int(digits[6:8])
            
            today = datetime.now()
            age = today.year - birth_year
            
            # Subtract 1 if this year's birthday hasn't passed
            if (today.month, today.day) < (birth_month, birth_day):
                age -= 1
        except ValueError:
            raise ValueError(f"Invalid birth date format: '{birth_date}'")
        
        # Build gender title
        if age < 10:
            gender_title = "boy" if gender == "Male" else "girl"
        elif age < 30:
            gender_title = "boy" if gender == "Male" else "girl"
        elif age < 60:
            gender_title = "man" if gender == "Male" else "woman"
        else:
            gender_title = "old man" if gender == "Male" else "old woman"
        
        # Build prompt
        prompt = f"a {age}-year-old Chinese {gender_title}"
        
        # Pack personal info
        personal_info = {
            "name": name,
            "gender": gender,
            "ethnicity": ethnicity,
            "birth_date": birth_date,
            "address": address,
            "id_number": id_number
        }
        
        return (personal_info, prompt)

class IDCardGenerator:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "template_image": ("IMAGE",),
                "avatar": ("IMAGE",),
                "personal_info": ("ID_INFO",),
                "transparent_bg": ("BOOLEAN", {"default": True}),
            }
        }
    
    RETURN_TYPES = ("IMAGE", "MASK")
    RETURN_NAMES = ("image", "mask")
    FUNCTION = "generate_id_card"
    CATEGORY = "💧Goohai Toolbox/ID Photo"

    def generate_id_card(self, template_image, avatar, personal_info, transparent_bg):
        # Extract fields from personal info
        name = personal_info["name"]
        gender = personal_info["gender"]
        ethnicity = personal_info["ethnicity"]
        birth_date = personal_info["birth_date"]
        address = personal_info["address"]
        id_number = personal_info["id_number"]
        
        # Convert tensor to PIL image
        template_img = self.tensor2pil(template_image)
        avatar_img = self.tensor2pil(avatar)
        
        # Validate template size
        if template_img.size != (2048, 1536):
            raise ValueError("Template image must be 2048x1536 pixels")
        
        # Process avatar
        avatar_img = self.process_avatar(avatar_img)
        
        # Create draw object - ensure RGBA mode
        composite_img = template_img.copy().convert('RGBA')
        composite_img.paste(avatar_img, (1568 - avatar_img.width // 2, 700 - avatar_img.height // 2), avatar_img)
        
        # Get font path
        font_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")
        
        # Set text color (with alpha)
        text_color = (12, 12, 15, 255)  # #0c0c0f
        
        # 1. Draw name
        composite_img = self.draw_name(composite_img, name, font_dir, text_color)
        
        # 2. Draw gender
        composite_img = self.draw_gender(composite_img, gender, font_dir, text_color)
        
        # 3. Draw ethnicity
        composite_img = self.draw_ethnicity(composite_img, ethnicity, font_dir, text_color)
        
        # 4. Draw birth date
        year, month, day = self.parse_birth_date(birth_date)
        composite_img = self.draw_birth_date(composite_img, year, month, day, font_dir, text_color)
        
        # 5. Draw address
        composite_img = self.draw_address(composite_img, address, font_dir, text_color)
        
        # 6. Draw ID number
        composite_img = self.draw_id_number(composite_img, id_number, font_dir, text_color)
        
        # 7. Validate ID number
        self.validate_id_number(id_number, year, month, day, gender)
        
        # Handle background
        if not transparent_bg:
            # Create white background
            bg = Image.new("RGB", composite_img.size, (255, 255, 255))
            # Composite transparent image onto white background
            bg.paste(composite_img, (0, 0), composite_img)
            composite_img = bg
            # Create all-white mask
            mask = Image.new("L", composite_img.size, 255)
        else:
            # Keep RGBA transparent background
            # Create mask from alpha channel
            mask = composite_img.getchannel("A")
        
        # Convert back to tensor
        return (self.pil2tensor(composite_img), self.pil2tensor(mask)[:, :, :, 0])
    
    def tensor2pil(self, image):
        # Handle single image or image batch
        if len(image.shape) == 4:
            image = image[0]
        i = 255. * image.cpu().numpy().squeeze()
        img = Image.fromarray(np.clip(i, 0, 255).astype(np.uint8))
        # Ensure RGBA output to preserve alpha
        if img.mode != 'RGBA':
            img = img.convert('RGBA')
        return img
    
    def pil2tensor(self, image):
        # Handle different image modes
        if image.mode == 'RGBA':
            # For RGBA: convert to float32, keep 4 channels
            image_array = np.array(image).astype(np.float32) / 255.0
        elif image.mode == 'RGB':
            # For RGB: convert to float32
            image_array = np.array(image).astype(np.float32) / 255.0
        elif image.mode == 'L':
            # For grayscale: float32 + channel dim
            image_array = np.array(image).astype(np.float32) / 255.0
            image_array = np.expand_dims(image_array, axis=-1)
        else:
            # Convert other modes to RGB
            image = image.convert('RGB')
            image_array = np.array(image).astype(np.float32) / 255.0
        
        # Add batch dimension
        if len(image_array.shape) == 3:
            image_array = np.expand_dims(image_array, axis=0)
        
        return torch.from_numpy(image_array)
    
    def process_avatar(self, avatar_img):
        # Ensure avatar is RGBA
        if avatar_img.mode != 'RGBA':
            avatar_img = avatar_img.convert('RGBA')
            
        # Compute target size (26:32 ratio)
        target_width = 584
        target_height = int(target_width * 32 / 26)
        
        # Scale proportionally
        avatar_img = avatar_img.resize((target_width, target_height), Image.LANCZOS)
        return avatar_img
    
    def load_font(self, font_dir, font_name, size):
        """Safely load a font file"""
        font_path = os.path.join(font_dir, font_name)
        
        # Check font file exists
        if not os.path.exists(font_path):
            raise FileNotFoundError(f"Font file not found: {font_path}")
        
        try:
            return ImageFont.truetype(font_path, size)
        except OSError as e:
            raise OSError(f"Cannot load font file '{font_name}' (size: {size}): {str(e)}")
    
    def draw_text_with_stroke(self, img, position, text, font, fill_color, stroke_width=1):
        """Precise 0.5px stroke effect"""
        # Create temp image for drawing
        temp_img = Image.new("RGBA", img.size, (0, 0, 0, 0))
        temp_draw = ImageDraw.Draw(temp_img)
        
        # Draw stroke on temp image
        x, y = position
        stroke_color = (0, 0, 0, 128)  # semi-transparent black stroke
        
        # Precise 0.5px stroke implementation
        # Draw semi-transparent stroke in 4 directions
        temp_draw.text((x-0.5, y), text, font=font, fill=stroke_color)
        temp_draw.text((x+0.5, y), text, font=font, fill=stroke_color)
        temp_draw.text((x, y-0.5), text, font=font, fill=stroke_color)
        temp_draw.text((x, y+0.5), text, font=font, fill=stroke_color)
        
        # Composite stroke onto main image
        img = Image.alpha_composite(img, temp_img)
        
        # Draw filled text on main image
        draw = ImageDraw.Draw(img)
        draw.text(position, text, font=font, fill=fill_color)
        
        return img
    
    def draw_name(self, img, name, font_dir, text_color):
        # Normalize name: strip all spaces
        name = name.replace(" ", "").replace("　", "")
        
        # Load font
        font = self.load_font(font_dir, "华文细黑.ttf", 80)
        
        # Position
        x = 425
        y = 317  # was 338 -> 328 -> 323 -> 317 (moved up 3px more)
        
        # For 2-char names, draw chars separately with fixed spacing
        if len(name) == 2:
            # Compute first char position
            x1 = x
            y1 = y
            
            # Draw first char (0.5px stroke)
            img = self.draw_text_with_stroke(img, (x1, y1), name[0], font, text_color, stroke_width=1)
            
            # Second char pos (first char width + 50px spacing)
            char1_width = font.getlength(name[0])
            x2 = x1 + char1_width + 50
            
            # Draw second char (0.5px stroke)
            img = self.draw_text_with_stroke(img, (x2, y1), name[1], font, text_color, stroke_width=1)
        else:
            # Other name lengths: draw directly (0.5px stroke)
            img = self.draw_text_with_stroke(img, (x, y), name, font, text_color, stroke_width=1)
        
        return img
    
    def draw_gender(self, img, gender, font_dir, text_color):
        # Load font
        font = self.load_font(font_dir, "华文细黑.ttf", 66)
        # Position: Y shifted up 18px (was 485 -> 479)
        img = self.draw_text_with_stroke(img, (425, 479), gender, font, text_color, stroke_width=1)
        return img
    
    def draw_ethnicity(self, img, ethnicity, font_dir, text_color):
        # Load font
        font = self.load_font(font_dir, "华文细黑.ttf", 66)
        # Position: Y shifted up 18px (was 485 -> 479)
        img = self.draw_text_with_stroke(img, (815, 479), ethnicity, font, text_color, stroke_width=1)
        return img
    
    def parse_birth_date(self, birth_date):
        # Extract date digits
        digits = re.sub(r'\D', '', birth_date)
        if len(digits) != 8:
            raise ValueError(f"Invalid birth date format: '{birth_date}' — must contain 8 digits")
        
        year = digits[0:4]
        month = str(int(digits[4:6]))  # strip leading zero
        day = str(int(digits[6:8]))    # strip leading zero
        
        return year, month, day
    
    def draw_birth_date(self, img, year, month, day, font_dir, text_color):
        # Draw all date parts with wsis721.ttf
        date_font = self.load_font(font_dir, "wsis721.ttf", 70)
        
        # Draw year - centered (18px up)
        year_width = date_font.getlength(year)
        year_x = 505 - year_width/2
        year_y = 680 - 35 - 18
        img = self.draw_text_with_stroke(img, (year_x, year_y), year, date_font, text_color, stroke_width=1)
        
        # Draw month (centered, 18px up)
        month_width = date_font.getlength(month)
        month_x = 732 - month_width/2
        month_y = 680 - 35 - 18
        img = self.draw_text_with_stroke(img, (month_x, month_y), month, date_font, text_color, stroke_width=1)
        
        # Draw day (aligned, 18px up)
        day_width = date_font.getlength(day)
        day_x = 920 - day_width/2
        day_y = 680 - 35 - 18
        img = self.draw_text_with_stroke(img, (day_x, day_y), day, date_font, text_color, stroke_width=1)
        
        return img
    
    def draw_address(self, img, address, font_dir, text_color):
        # Load font
        font = self.load_font(font_dir, "华文细黑.ttf", 66)
        
        # Split into lines
        lines = []
        line = ""
        for char in address:
            # Each CJK char counts as one unit
            line += char
            if len(line) >= 11:  # wrap at 11 chars
                lines.append(line)
                line = ""
        if line:
            lines.append(line)
        
        # Max 3 lines
        lines = lines[:3]
        
        # Line height (font height + spacing)
        # Measure height using the '中' glyph
        _, _, _, height = font.getbbox("中")
        line_height = height + 38  # 38px line spacing
        
        # Draw text - Y up 18px (was 786 -> 783)
        y_pos = 783
        for line in lines:
            img = self.draw_text_with_stroke(img, (425, y_pos), line, font, text_color, stroke_width=1)
            y_pos += line_height
        
        return img
    
    def draw_id_number(self, img, id_number, font_dir, text_color):
        # Use 92px font size
        font = self.load_font(font_dir, "OCR-B 10 BT.ttf", 92)
        
        img = self.draw_text_with_stroke(img, (726, 1175), id_number, font, text_color, stroke_width=1)
        return img
    
    def validate_id_number(self, id_number, year, month, day, gender):
        # Validate length
        if len(id_number) != 18:
            raise ValueError(f"ID number must be 18 digits, got: {len(id_number)}")
        
        # Extract birth date part
        id_date = id_number[6:14]
        
        # Format birth date as 8-digit string
        formatted_birth_date = f"{year}{month.zfill(2)}{day.zfill(2)}"
        
        # Validate birth date
        if id_date != formatted_birth_date:
            raise ValueError(f"Birth date does not match ID number: ID date {id_date} != birth date {formatted_birth_date}")
        
        # Validate gender
        try:
            gender_digit = int(id_number[16])
        except ValueError:
            raise ValueError(f"17th character of ID number is not a digit: '{id_number[16]}'")
        
        if gender == "Male" and gender_digit % 2 == 0:
            raise ValueError(f"2nd-to-last ID digit mismatches gender: male requires odd, got {gender_digit}")
        if gender == "Female" and gender_digit % 2 == 1:
            raise ValueError(f"2nd-to-last ID digit mismatches gender: female requires even, got {gender_digit}")

# Node registration
NODE_CLASS_MAPPINGS = {
    "孤海_ID信息": IDInfoNode,
    "孤海_ID证生成器": IDCardGenerator
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海_ID信息": "Goohai - ID Info",
    "孤海_ID证生成器": "Goohai - ID Card Generator"
}
