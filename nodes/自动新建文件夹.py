import os
from pathlib import Path
import comfy

class GuHaiCreateAutoFolder:
    def __init__(self):
        pass

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image_path": ("STRING", {"default": ""}),
                "input_path": ("STRING", {"default": ""}),
                "output_path": ("STRING", {"default": ""}),
            }
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("output_path",)
    FUNCTION = "create_folder"
    CATEGORY = "💧 Goohai Toolbox/File"

    def get_separator(self, path_str):
        """Determine separator based on path string"""
        return '\\' if '\\' in path_str else '/'

    def normalize_path(self, path_str, separator):
        """Unified path separator and handle null values"""
        if not path_str:
            return ""
        return path_str.replace('/', separator).replace('\\', separator).rstrip(separator)

    def create_folder(self, img_path, input_path, output_path):
        # Determine the separator to use
        sep = self.get_separator(img_path) if img_path else self.get_separator(input_path)

        # Normalize all paths
        a = self.normalize_path(img_path, sep)
        b = self.normalize_path(input_path, sep)
        c = self.normalize_path(output_path, sep)

        # Process edge cases
        if not a or not b or not c:
            return (c + sep,)

        # Construct comparison path
        compare_b = b + sep if b and not b.endswith(sep) else b
        
        # Calculate the relative path
        if a.startswith(compare_b):
            relative_path = a[len(compare_b):]
        elif a == b:
            relative_path = ""
        else:
            return (c + sep,)

        # Construct complete output path
        final_path = sep.join([c, relative_path]) if relative_path else c

        # Convert system path format and create directory
        system_path = final_path.replace(sep, os.sep)
        Path(system_path).mkdir(parents=True, exist_ok=True)

        # Unify output path format
        formatted_path = final_path.replace('/', sep).replace('\\', sep)
        return (formatted_path + (sep if not formatted_path else ""), )

# Node registration
NODE_CLASS_MAPPINGS = {
    "GuHaiCreateAutoFolder": GuHaiCreateAutoFolder
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GuHaiCreateAutoFolder": "Goohai Auto New Folder"
}
