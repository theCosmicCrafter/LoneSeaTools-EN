import re

class guhai_extract_code_custom:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {"forceInput": True}),
            }
        }
    
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("Codename",)
    FUNCTION = "extract_code"
    CATEGORY = "💧 Goohai Toolbox/Text"

    def extract_code(self, text_content):
        # Match letters A-H (case-insensitive) + 1-2 digits
        match = re.search(r'([A-Ha-h])(\d{1,2})', text_content)
        
        if not match:
            raise ValueError("Error: No Valid A-H Code Found")
            
        # Extract full match part
        full_match = match.group(0)
        # Convert letters to uppercase
        result = full_match[0].upper() + full_match[1:]
        
        return (result,)

NODE_CLASS_MAPPINGS = {
    "孤海-提取代号定制": guhai_extract_code_custom
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海-提取代号定制": "Goohai - extract code customization"
}
