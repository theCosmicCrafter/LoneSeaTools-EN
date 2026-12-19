import re
import os
import urllib.parse
import sys

class GuhaiCustomChildrenStickerQuadrate:
    """
    Goohai Custom-Children Collage Template-Square
    Output corresponding image path and size based on two dropdown selections
    """
    
    # Use raw string to avoid escape issues
    TEMPLATE_STYLES = r"""
【01. Yellow heart】{image_display\PNG square\Yellow heart.png}
【02. White background colorful ball】{image_display\PNG square\White background colorful ball.png}
【03. Pure white】{image_display\PNG square\Pure white.png}
【04. Pure pink】{image_display\PNG square\Pure pink.png}
【05. Pure blue】{image_display\PNG square\Pure blue.png}
【06. Pure green】{image_display\PNG square\Pure green.png}
【07. Bus】{image_display\PNG square\Bus.png}
【08. Unicorn】{image_display\PNG square\Unicorn.png}
【09. Plane】{image_display\PNG square\Plane.png}
【10. Pink strawberry】{image_display\PNG square\Pink strawberry.png}
【11. Pink girl】{image_display\PNG square\Pink girl.png}
【12. Yellow main image】{image_display\PNG square\Yellow main image.png}
【13. Blue plaid boy】{image_display\PNG square\Blue plaid boy.png}
【14. Green boy】{image_display\PNG square\Green boy.png}
【15. Bubble girl】{image_display\PNG square\Bubble girl.png}
【16. Purple diamond girl】{image_display\PNG square\Purple diamond girl.png}
    """
    
    # Size list also uses original string
    LAYOUT_SIZES = r"""
【1 inch 42 sheets】{1 inch 42 sheets}
【1 inch 49 sheets】{1 inch 49 sheets}
【2 inch 25 sheets】{2 inch 25 sheets}
【3 inch 9 sheets】{3 inch 9 sheets}
【1 inch 18 sheets + 2 inch 15 sheets】{1 inch 18 sheets + 2 inch 15 sheets}
【(Small) 1 inch 14 sheets】{(Small) 1 inch 14 sheets}
【(Small) 1 inch 21 sheets】{(Small) 1 inch 21 sheets}
【(Small) 2 inch 10 sheets】{(Small) 2 inch 10 sheets}
【(Small) 1 inch 7 sheets + 2 inch 5 sheets】{(Small) 1 inch 7 sheets + 2 inch 5 sheets}
    """
    
    # Pre-parsed list
    _parsed_templates = None
    _parsed_sizes = None
    
    @classmethod
    def _parse_list(cls, text):
        """Parse Manifest Text, Return List of (Display Text, Corresponding Value)"""
        parsed = []
        pattern = r"【(.+?)】{([^}]+)}"
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            match = re.match(pattern, line)
            if match:
                display = match.group(1).strip()
                value = match.group(2).strip()
                parsed.append((display, value))
            else:
                print(f"[Goohai] Skipping unparseable line: {line}")
        return parsed
    
    @classmethod
    def get_template_styles(cls):
        """Get parsed template style list"""
        if cls._parsed_templates is None:
            cls._parsed_templates = cls._parse_list(cls.TEMPLATE_STYLES)
        return cls._parsed_templates
    
    @classmethod
    def get_layout_sizes(cls):
        """Get parsed layout size list"""
        if cls._parsed_sizes is None:
            cls._parsed_sizes = cls._parse_list(cls.LAYOUT_SIZES)
        return cls._parsed_sizes
    
    @classmethod
    def INPUT_TYPES(cls):
        """Define Input Type"""
        templates = cls.get_template_styles()
        sizes = cls.get_layout_sizes()
        
        # Create dropdown menu options
        template_choices = [display for display, _ in templates]
        size_choices = [display for display, _ in sizes]
        
        return {
            "required": {
                "template_style": (template_choices, {"default": template_choices[0] if template_choices else ""}),
                "impose_size": (size_choices, {"default": size_choices[0] if size_choices else ""}),
            }
        }
    
    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("image_path", "size")
    FUNCTION = "get_selected"
    CATEGORY = "💧 Goohai Toolbox/Layout"
    
    def get_selected(self, template_style, layout_size):
        """Output the selected image path (auto path separators) and size"""
        # Get selected template path
        selected_path = ""
        for display, path in self.get_template_styles():
            if display == template_style:
                # Directly use the original path, no further escaping processing
                selected_path = path
                
                # Check if URL; URLs do not convert path separators
                if not urllib.parse.urlparse(path).scheme:  # Only handle local paths
                    # Key optimization: automatically convert path separators based on OS
                    if sys.platform.startswith('win'):
                        # Windows systems keep backslashes
                        selected_path = path.replace('/', '\\')
                    else:
                        # Linux/macOS systems use forward slashes
                        selected_path = path.replace('\\', '/')
                break
        
        # Get selected size
        selected_size = ""
        for display, size in self.get_layout_sizes():
            if display == layout_size:
                selected_size = size
                break
        
        return (selected_path, selected_size)

# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "GuhaiCustomChildrenStickerQuadrate": GuhaiCustomChildrenStickerQuadrate
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GuhaiCustomChildrenStickerQuadrate": "Goohai Custom - Kids Sticker Template - Square"
}
