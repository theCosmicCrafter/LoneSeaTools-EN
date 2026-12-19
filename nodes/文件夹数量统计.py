import os
import random
import torch

class guhai_folder_count:
    
    def __init__(self):
        pass
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "folder_path": ("STRING", {"default": ""}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff}),
            }
        }

    RETURN_TYPES = ("INT",)
    RETURN_NAMES = ("Folder Count",)
    FUNCTION = "Statistics"
    CATEGORY = "💧 Goohai Toolbox/File"
    
    def statistics(self, folder_path, seed):
        # Update random seed (ensure change on every run even if unused)
 
        
        # Check path validity
        if not os.path.exists(folder_path):
            raise ValueError(f"Path does not exist: {folder_path}")
        if not os.path.isdir(folder_path):
            raise ValueError(f"Path is not a folder: {folder_path}")

        # Count first-level subfolders
        folder_count = 0
        for entry in os.listdir(folder_path):
            full_path = os.path.join(folder_path, entry)
            if os.path.isdir(full_path):
                folder_count += 1
                
        return (folder_count,)
    
NODE_CLASS_MAPPINGS = {"孤海-文件夹数量统计": guhai_folder_count}
NODE_DISPLAY_NAME_MAPPINGS = {"孤海-文件夹数量统计": "Goohai - folder count statistics"}
