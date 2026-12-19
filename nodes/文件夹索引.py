import os
import platform
import comfy

class guhai_folder_index:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "folder_path": ("STRING", {"default": ""}),
                "start_index": ("INT", {"default": 0, "min": 0, "step": 1}),
                "total_count_to_process": ("INT", {"default": 0, "min": 0, "step": 1}),
            }
        }

    RETURN_TYPES = ("STRING", "INT", "STRING")
    RETURN_NAMES = ("Subdirectory", "Total Directories", "Path")
    FUNCTION = "Get directory info"
    CATEGORY = "💧 Goohai Toolbox/File"

    def get_dir_info(self, folder_path, start_index, total_processed):
        # Check folder path validity
        if not os.path.exists(folder_path):
            raise ValueError(f"Path does not exist: {folder_path}")
        if not os.path.isdir(folder_path):
            raise ValueError(f"Not a valid directory: {folder_path}")
        
        # Get all direct subdirectories
        all_subdirs = []
        for item in os.listdir(folder_path):
            item_path = os.path.join(folder_path, item)
            if os.path.isdir(item_path):
                all_subdirs.append(item)
        
        all_subdirs.sort()  # Sort by name
        
        # Calculate the total number of actual directories
        actual_dir_count = len(all_subdirs)
        total_dirs = actual_dir_count if total_processed == 0 else total_processed
        
        # Get subdirectory at specified index (supports cyclic indexing)
        subdir_name = ""
        full_path = ""
        if all_subdirs:
            loop_index = start_index % actual_dir_count  # Loop when out of range
            subdir_name = all_subdirs[loop_index]
            
            # Build complete path and adjust separator based on OS
            path = os.path.join(folder_path, subdir_name)
            if platform.system() == "Windows":
                # Windows uses backslashes
                full_path = path.replace("/", "\\")
            else:
                # Linux/Mac uses forward slashes
                full_path = path.replace("\\", "/")
        elif start_index == 0:
            # Allow continuation when folder is empty and index is 0
            subdir_name = ""
            full_path = ""
        else:
            # Give warning when index out of range and folder is empty
            print(f"⚠️ Warning: Index {start_index} out of range (directory is empty)")
            
        return (subdir_name, total_dirs, full_path)

NODE_CLASS_MAPPINGS = {"孤海-文件夹索引": guhai_folder_index}
NODE_DISPLAY_NAME_MAPPINGS = {"孤海-文件夹索引": "Goohai - folder index"}
