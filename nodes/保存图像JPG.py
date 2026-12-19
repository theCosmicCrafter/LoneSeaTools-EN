# -*- coding: utf-8 -*-

import os
import io
import re
import shutil
from datetime import datetime
from PIL import Image
import numpy as np
import torch

class SaveImageJPG_GH:
    """
    Save Image JPG - Goohai
    """
    
    @classmethod
    def INPUT_TYPES(cls):

        return {
            "required": {
                "image": ("IMAGE",),
                "filename_prefix": ("STRING", {"default": "ComfyUI"}),
            },
        }
    
    RETURN_TYPES = ()
    RETURN_NAMES = ()
    FUNCTION = "save_jpg"
    CATEGORY = "💧Goohai Toolbox/Image"
    OUTPUT_NODE = True
    DESCRIPTION = """Save images as compact JPGs with no quality loss  
   
Custom filename variables:  
1) %date:yyyymmdd% - date; %time:hhmmss% - time  
2) %INDEX% - current image index   
3) %BATCH_SIZE% - batch size  
4) %BATCH_INDEX% - index within batch   
Examples:  
 %date:yyyy-MM-dd%/test_%time:hhmmss% → creates folder "2026-01-20" under output, saves as: test_143022.jpg  
 %date:YYmmdd%/%date:mmdd%-%time:hhmmss% → creates folder "260120" under output, saves as: 0120-143022.jpg  
 (absolute paths OK) D:/Desktop/batch/hd_%time:HH-mm-ss% -> D:/Desktop/batch/hd_08-12-56.jpg
"""
    
    def save_jpg(cls, image, filename_prefix):
        """
        Save image as JPG with high-quality compression
        """
        # Handle separators in filename prefix
        filename_prefix = filename_prefix.strip()
        
        # Get current time
        now = datetime.now()
        
        # Process date/time variables first
        filename_prefix = cls.process_datetime_vars(filename_prefix, now)
        
        # Check for absolute path
        is_absolute = os.path.isabs(filename_prefix)
        
        # split_path_filename
        path, filename_pattern = cls.split_path_filename(filename_prefix, is_absolute)
        
        # Build the full output path
        if is_absolute:
            # Absolute: use the given path
            output_dir = path
            preview_dir = os.path.join("output", "preview_absolute")
        else:
            # Relative: create under output/
            output_dir = os.path.join("output", path) if path else "output"
            preview_dir = output_dir
        
        # Create output dir (incl. subdirs)
        if not os.path.exists(output_dir):
            os.makedirs(output_dir, exist_ok=True)
        
        # For absolute paths, create the preview dir
        if is_absolute and not os.path.exists(preview_dir):
            os.makedirs(preview_dir, exist_ok=True)
        
        batch_size = image.shape[0]
        saved_images = []
        
        for index in range(batch_size):
            # Get single image
            single_image = image[index]
            
            # Convert to [0,255] numpy array
            img_array = (single_image.cpu().numpy() * 255).astype(np.uint8)
            
            # Convert to PIL image (ensure RGB)
            if img_array.shape[-1] == 4:
                # RGBA -> RGB
                pil_img = Image.fromarray(img_array).convert("RGB")
            else:
                pil_img = Image.fromarray(img_array)
            
            # Generate filename
            filename = cls.format_filename(filename_pattern, now, index, batch_size)
            
            # Ensure unique filename
            filename_full = cls.ensure_unique_filename(output_dir, filename)
            file_path = os.path.join(output_dir, filename_full)
            
            # Save with high-quality compression
            # quality 90, optimize, subsampling 1 (max quality)
            pil_img.save(file_path, format="JPEG", quality=90, optimize=True, subsampling=1)
            
            # For absolute paths, make a preview copy
            if is_absolute:
                preview_file_path = os.path.join(preview_dir, filename_full)
                # Ensure unique preview filename
                preview_filename_full = cls.ensure_unique_filename(preview_dir, filename)
                preview_file_path = os.path.join(preview_dir, preview_filename_full)
                
                # Copy into preview dir
                shutil.copy2(file_path, preview_file_path)
                
                # Record saved image info for preview
                subfolder = "preview_absolute"
            else:
                # Relative: use the normal path
                subfolder = path if path else ""
            
            saved_images.append({
                "filename": filename_full if not is_absolute else preview_filename_full,
                "subfolder": subfolder,
                "type": "output"
            })
        
        # Return ComfyUI OUTPUT_NODE standard format
        return {
            "ui": {
                "images": saved_images
            },
            "result": ()
        }
    
    def process_datetime_vars(cls, text, now):
        """
        Process date/time variables in the string
        """
        # Handle date vars %date:format%
        def replace_date_var(m):
            fmt = m.group(1)
            return cls.format_date_custom(fmt, now)
        
        # Handle time vars %time:format%
        def replace_time_var(m):
            fmt = m.group(1)
            return cls.format_time_custom(fmt, now)
        
        # Replace date variables
        text = re.sub(r'%date:([^%]+)%', replace_date_var, text, flags=re.IGNORECASE)
        
        # Replace time variables
        text = re.sub(r'%time:([^%]+)%', replace_time_var, text, flags=re.IGNORECASE)
        
        return text
    
    def format_date_custom(cls, fmt, now):
        """
        format_date_custom
        """
        # Get date components
        year = now.year
        month = now.month
        day = now.day
        
        # Replace format codes (case-insensitive)
        result = fmt
        
        # Year handling
        result = result.replace('yyyy', f'{year:04d}').replace('YYYY', f'{year:04d}')  # 4-digit year
        result = result.replace('yy', f'{year % 100:02d}').replace('YY', f'{year % 100:02d}')  # 2-digit year
        
        # Month handling
        result = result.replace('MM', f'{month:02d}').replace('mm', f'{month:02d}')  # 2-digit month
        if 'M' in result and 'MM' not in result:
            result = result.replace('M', f'{month}')  # 1-2 digit month
        if 'm' in result and 'mm' not in result:
            result = result.replace('m', f'{month}')  # 1-2 digit month
        
        # Day handling
        result = result.replace('DD', f'{day:02d}').replace('dd', f'{day:02d}')  # 2-digit day
        if 'D' in result and 'DD' not in result:
            result = result.replace('D', f'{day}')  # 1-2 digit day
        if 'd' in result and 'dd' not in result:
            result = result.replace('d', f'{day}')  # 1-2 digit day
        
        return result
    
    def format_time_custom(cls, fmt, now):
        """
        format_time_custom
        """
        # Get time components
        hour = now.hour
        minute = now.minute
        second = now.second
        
        # Replace format codes
        result = fmt
        
        # Hour handling
        result = result.replace('HH', f'{hour:02d}').replace('hh', f'{hour:02d}')  # 2-digit hour
        if 'H' in result and 'HH' not in result:
            result = result.replace('H', f'{hour}')  # 1-2 digit hour
        if 'h' in result and 'hh' not in result:
            result = result.replace('h', f'{hour}')  # 1-2 digit hour
        
        # Minute handling
        result = result.replace('MM', f'{minute:02d}').replace('mm', f'{minute:02d}')  # 2-digit minute
        if 'M' in result and 'MM' not in result:
            result = result.replace('M', f'{minute}')  # 1-2 digit minute
        if 'm' in result and 'mm' not in result:
            result = result.replace('m', f'{minute}')  # 1-2 digit minute
        
        # Second handling
        result = result.replace('SS', f'{second:02d}').replace('ss', f'{second:02d}')  # 2-digit second
        if 'S' in result and 'SS' not in result:
            result = result.replace('S', f'{second}')  # 1-2 digit second
        if 's' in result and 'ss' not in result:
            result = result.replace('s', f'{second}')  # 1-2 digit second
        
        return result
    
    def clean_path(cls, path, is_absolute=False):
        """
        Clean illegal chars from path, keep separators and drive colon
        """
        if not path:
            return ""
        
        # For absolute paths, special-case the drive-letter colon
        if is_absolute and ':' in path:
            # Split drive letter and path
            drive, rest_path = path.split(':', 1)
            drive += ':'  # restore colon
            
            # Clean the remaining path parts
            cleaned_rest = cls.clean_path_part(rest_path)
            
            return drive + cleaned_rest
        else:
            # Relative or drive-less path
            return cls.clean_path_part(path)
    
    def clean_path_part(cls, path):
        """
        Clean illegal chars in each path part
        """
        # Split by path separator
        path_parts = path.replace('\\', '/').split('/')
        
        # Clean illegal chars in each part
        cleaned_parts = []
        for part in path_parts:
            if part:  # skip empty parts
                cleaned_part = cls.strip_filename_chars(part)
                if cleaned_part:  # ensure non-empty after cleaning
                    cleaned_parts.append(cleaned_part)
        
        # Rejoin the path
        return '/'.join(cleaned_parts)
    
    def strip_filename_chars(cls, text):
        """
        Strip chars not allowed in filenames (excl. separators and drive colon)
        """
        # Chars not allowed in Windows filenames (excl. separators and colon)
        illegal_chars = r'[<>"|?*]'
        return re.sub(illegal_chars, '', text)
    
    def split_path_filename(cls, path_str, is_absolute=False):
        """
        split_path_filename
        """
        if not path_str:
            return "", "ComfyUI"
        
        # Normalize to forward slashes
        path_str = path_str.replace('\\', '/')
        
        # For absolute paths, special-case
        if is_absolute:
            # Absolute: split path and filename directly
            parts = path_str.rsplit('/', 1)
            if len(parts) == 1:
                path = path_str
                filename = "ComfyUI"
            else:
                path = parts[0]
                filename = parts[1] if parts[1] else "ComfyUI"
            
            # Clean path
            path = cls.clean_path(path, is_absolute)
        else:
            # Relative: original logic
            # A trailing / means it is a directory
            if path_str.endswith('/'):
                path = path_str.rstrip('/')
                filename = "ComfyUI"
            else:
                # Split path and filename
                parts = path_str.rsplit('/', 1)
                if len(parts) == 1:
                    path = ""
                    filename = parts[0] if parts[0] else "ComfyUI"
                else:
                    path = parts[0]
                    filename = parts[1] if parts[1] else "ComfyUI"
            
            # Clean path
            path = cls.clean_path(path, is_absolute)
        
        # Strip extra separators
        path = path.rstrip('/')
        
        return path, filename
    
    def format_filename(cls, filename_pattern, now, index, batch_size):
        """
        Format filename, supports date/time variables
        """
        # Process date/time variables first
        filename = cls.process_datetime_vars(filename_pattern, now)
        
        # Strip illegal filename chars
        filename = cls.strip_filename_chars(filename)
        
        # Replace custom variables
        filename = filename.replace("%INDEX%", f"{index+1:03d}")
        filename = filename.replace("%BATCH_SIZE%", f"{batch_size:03d}")
        filename = filename.replace("%BATCH_INDEX%", f"{index+1:03d}")
        
        # Append index (when batch > 1)
        if batch_size > 1:
            stem, ext = os.path.splitext(filename)
            filename = f"{stem}_{index+1:03d}{ext}"
        
        # Ensure extension
        if not filename.endswith('.jpg') and not filename.endswith('.jpeg'):
            filename += '.jpg'
        
        return filename
    
    def ensure_unique_filename(cls, directory, filename):
        """
        Ensure unique filename, appending a counter if it exists
        """
        stem, ext = os.path.splitext(filename)
        seq = 1
        new_filename = filename
        
        while os.path.exists(os.path.join(directory, new_filename)):
            new_filename = f"{stem}_{seq:03d}{ext}"
            seq += 1
        
        return new_filename

# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "SaveImageJPG_GH": SaveImageJPG_GH
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SaveImageJPG_GH": "Save Image JPG"
}