import re
from typing import Any

class string_split_by_type_guhai:
    """
    Split the string by boundaries of different character types
        """
    
    @classmethod
    def INPUT_TYPES(cls) -> dict:
        return {
            "required": {
                "string": ("STRING", {
                    "multiline": False,
                    "default": "",
                    "placeholder": "Please enter string"
                }),
                "delimiter": ("STRING", {
                    "default": " ",
                    "placeholder": "Delimiter, default is space"
                }),
                "delimiter_type": ([
                    "Chinese+Number",
                    "Chinese+English", 
                    "English + Numbers",
                    "English + Chinese",
                    "Number + Chinese", 
                    "Number + English"
                ], {
                    "default": "Chinese+Number"
                }),
            }
        }
    
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("string",)
    FUNCTION = "process"
    CATEGORY = "💧 Goohai Toolbox/Text"
    
    def process(self, string: str, separator: str, separator_type: str) -> tuple:
        """String delimiter processing logic"""
        
        # Define character type judgment function
        def is_chinese(char: str) -> bool:
            """Check if Chinese character"""
            return '\u4e00' <= char <= '\u9fff' or '\u3400' <= char <= '\u4DBF'
        
        def is_english(char: str) -> bool:
            """Check if English letter"""
            return 'a' <= char.lower() <= 'z'
        
        def is_digit(char: str) -> bool:
            """Check if number"""
            return '0' <= char <= '9'
        
        def get_char_type(char: str) -> str:
            """Get character type"""
            if is_chinese(char):
                return "Chinese"
            elif is_english(char):
                return "English"
            elif is_digit(char):
                return "Number"
            return "Other"
        
        # Determine separator type pair based on separator type
        type_pair = separator_type.split("+")
        if len(type_pair) != 2:
            return (string,)
        
        type_1, type_2 = type_pair
        
        # Process string
        if len(string) < 2:
            return (string,)
        
        result = string[0]
        
        for i in range(1, len(string)):
            prev_char = string[i-1]
            current_char = string[i]
            
            # Get previous character and current character types
            front_type = get_char_type(prev_char)
            current_type = get_char_type(current_char)
            
            # Check if separator insertion is needed
            if (front_type == type_1 and current_type == type_2) or (front_type == type_2 and current_type == type_1):
                # But only insert when current type = type 1 AND current type = type 2 (in specified order)
                if front_type == type_1 and current_type == type_2:
                    result += separator + current_char
                else:
                    # If not in specified order, do not insert separator
                    result += current_char
            else:
                result += current_char
        
        return (result,)

# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "字符串按类型分隔_孤海": string_split_by_type_guhai
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "字符串按类型分隔_孤海": "Split string by type Goohai"
}
