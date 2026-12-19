# -*- coding: utf-8 -*-
# Guhai folder image statistics node - random seed refresh version
import os
import random

IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tiff','.tif', '.gif'}

class LoneSeaImageCounter:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "folder_path": ("STRING", {"default": "", "multiline": False}),
                "include_subdirs": ("BOOLEAN", {"default": False,
                     "label_on": "include_subdirs",
                     "label_off": "include_subdirs"
               }),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff}),
            },
        }

    RETURN_TYPES = ("INT",)
    RETURN_NAMES = ("Number of images",)
    FUNCTION = "count_images"
    CATEGORY = "💧 Goohai Toolbox/File"

    def count_images(self, folder_path, include_subdirs, seed):
        # Random seed does not participate in actual calculation, only used to trigger refresh
        # Actual statistics logic starts
        clean_path = folder_path.strip()
        if not clean_path:
            return (0,)

        try:
            count = 0
            if include_subdirs:
                for root, _, files in os.walk(clean_path):
                    count += sum(1 for f in files if os.path.splitext(f)[1].lower() in IMAGE_EXTS)
            else:
                with os.scandir(clean_path) as entries:
                    count = sum(1 for entry in entries if entry.is_file() 
                                and os.path.splitext(entry.name)[1].lower() in IMAGE_EXTS)
        except Exception as e:
            print(f"【GuHai Statistics】Path error: {str(e)}")
            return (0,)

        return (count,)

NODE_CLASS_MAPPINGS = {
    "LoneSeaImageCounter": LoneSeaImageCounter
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "LoneSeaImageCounter": "📁 Goohai Folder Image Stats"
}
