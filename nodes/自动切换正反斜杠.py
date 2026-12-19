import os
from platform import system
import comfy

class SlashConverter:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "folder_path": ("STRING", {"default": "", "multiline": False}),
            }
        }
    
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("Path",)
    FUNCTION = "convert_slash"
    CATEGORY = "💧 Goohai Toolbox/File"

    def convert_slash(self, folder_path):
        # Return directly for empty path
        if not folder_path:
            return (folder_path,)
        
        # Check if path contains any slashes
        has_slash = '/' in folder_path
        has_backslash = '\\' in folder_path
        
        # Return as-is if no slash
        if not (has_slash or has_backslash):
            return (folder_path,)
        
        # Get operating system type
        os_name = system().lower()
        
        # Handle paths based on system type
        if 'win' in os_name:  # Windows system
            # Replace forward slash with backslash
            converted_path = folder_path.replace('/', '\\')
            # Handle possible double backslash case
            converted_path = converted_path.replace('\\\\', '\\')
        else:  # Linux/Mac system
            # Replace backslash with forward slash
            converted_path = folder_path.replace('\\', '/')
            # Handle possible double slash case
            converted_path = converted_path.replace('//', '/')
        
        return (converted_path,)

# Node description
NODE_CLASS_MAPPINGS = {"SlashConverter": SlashConverter}
NODE_DISPLAY_NAME_MAPPINGS = {"SlashConverter": "Goohai - Auto Switch Forward/Backward Slash"}

