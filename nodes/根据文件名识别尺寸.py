import re
import math

class guhai_detect_size_by_filename:
    def __init__(self):
        pass

    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "filename": ("STRING", {"default": "", "multiline": False}),
                "size_definition": ("STRING", {
                    "multiline": True, 
                    "default": "【1 inch】2.5x3.5, Canvas:12.7x8.9\n【2 inch】3.5x4.9, Canvas:8.9x12.7\n【5 inch】8.9×12.7, Canvas:15x10"
                }),
                "unit": (["cm", "px", "inch"], {"default": "cm"}),
                "resolution": ("INT", {"default": 300, "min": 72, "max": 5000}),
            }
        }

    RETURN_TYPES = ("FLOAT", "FLOAT", "STRING", "FLOAT", "FLOAT")
    RETURN_NAMES = ("width", "height", "Size Name", "Canvas Width", "Canvas Height")
    FUNCTION = "process"
    CATEGORY = "💧 Goohai Toolbox/Image"

    def process(self, filename, size_definition, unit, resolution):
        # preprocess_filename: convert Chinese numeral sizes to Arabic numeral format
        chinese_size_mapping = {
            "1_inch": "1 inch",
            "two_inch": "2-inch",
            "2_inch": "2-inch",
            "3_inch": "3 inch",
            "4_inch": "4 inch",
            "five_inch": "5 inch",
            "six_inch": "6 inch",
            "7_inch": "7 inch"
        }
        
        # Create the preprocessed filename (keep original filename unchanged)
        preprocess_filename = filename
        for chinese_size, number_size in chinese_size_mapping.items():
            if chinese_size in preprocess_filename:
                preprocess_filename = preprocess_filename.replace(chinese_size, number_size)

        # Improve regular expression to handle more cases
        pattern = r'【(.*?)】\s*([\d.]+)\s*[xX×]\s*([\d.]+)\s*(?:[,，]\s*canvas\s*[:：=]?\s*([\d.]+)\s*[xX×]\s*([\d.]+))?'
        match_result = re.findall(pattern, size_definition)
        
        if not match_result:
            # Attempt simplified format without canvas
            pattern = r'【(.*?)】\s*([\d.]+)\s*[xX×]\s*([\d.]+)'
            match_result = re.findall(pattern, size_definition)
        
        target_size = None
        for match_item in match_result:
            size_name = match_item[0]
            if size_name in preprocess_filename:  # Use preprocessed filename for matching
                target_size = match_item
                break
        
        if not target_size:
            return (0.0, 0.0, "Not matched", 0.0, 0.0)
        
        # Extract size data
        size_name = target_size[0]
        try:
            width_cm = float(target_size[1])
            height_cm = float(target_size[2])
            # If matched item length > 3, it indicates canvas data
            has_canvas_data = len(target_size) > 3 and target_size[3] and target_size[4]
            canvas_width_cm_cn = float(target_size[3]) if has_canvas_data else 0.0
            canvas_height_cm_cn = float(target_size[4]) if has_canvas_data else 0.0
        except ValueError:
            return (0.0, 0.0, "Format error", 0.0, 0.0)
        
        # Unit conversion
        if unit == "cm":
            width, height, canvas_width, canvas_height = width_cm, height_cm, canvas_width_cm_cn, canvas_height_cm_cn
        elif unit == "inch":
            conversion_coefficient = 0.393701  # cm to inch conversion
            width = width_cm * conversion_coefficient
            height = height_cm * conversion_coefficient
            canvas_width = canvas_width_cm_cn * conversion_coefficient
            canvas_height = canvas_height_cm_cn * conversion_coefficient
        elif unit == "px":
            pixel_density = resolution / 2.54  # Pixels per cm
            width = width_cm * pixel_density
            height = height_cm * pixel_density
            canvas_width = canvas_width_cm_cn * pixel_density
            canvas_height = canvas_height_cm_cn * pixel_density
        
        return (width, height, size_name, canvas_width, canvas_height)

# Node registration
NODE_CLASS_MAPPINGS = {
    "孤海根据文件名识别尺寸": guhai_detect_size_by_filename
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海根据文件名识别尺寸": "Goohai - Identify Size by Filename"
}
