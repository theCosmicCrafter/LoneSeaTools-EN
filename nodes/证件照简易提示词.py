import random

class SimpleIDPhotoPrompts:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "composition": (["none", "random", "Portrait Face Close-up", "Upper Body Close-Up", "Medium Shot Composition", "Half-body composition", "Seven-Tenths Composition"], {"default": "Portrait Face Close-up"}),
                "nationality": (["none", "random", "China", "Japan", "Korean", "Southeast Asia", "India", "Middle East", "Russia", "Nordic", "Western European", "Southern Europe", "North America", "South America", "African", "Indigenous", "Mixed Race"], {"default": "China"}),
                "gender": (["none", "random", "Girl", "Boy", "Woman", "Man", "Elderly man", "Elderly woman", "Old man", "Little Girl", "Little Boy", "Female infant", "Male Infant"], {"default": "Girl"}),
                "body_type": (["none", "random", "Slender", "Slim", "Plump", "Muscular", "Petite", "Tall", "Obese"], {"default": "Plump"}),
                "hair_color": (["none", "random", "black", "Blue Black", "Tea black", "Dark Brown", "Chocolate Brown", "Linen Brown", "Aspen Brown", "Champagne Gold", "wine", "Berry red", "Orange-red", "Grandma gray", "Haze Gray", "Grayish Purple", "Blue gray", "Peacock blue", "Sakura pink", "Rose Pink", "Pink Purple", "Milk tea color", "Lavender Purple", "Coral Orange", "Gradient Color"], {"default": "Linen Brown"}),
                "hairstyle": (["none", "random", "Flowing Long Hair", "Bob Cut", "Elf Short Hair", "Ear-Revealing Short Hair", "Air Bangs", "Medium Long Hair", "Collarbone-Length Hair", "Wavy Curl", "French Bangs", "Blunt Bangs", "Long Hair", "Big waves", "Straight Black Hair", "Hime Cut", "High Ponytail", "Retro slicked-back hair", "Retro curly hair", "Single ponytail", "Twin ponytails", "Dreadlocks", "Bun Hair","Head-hugging hairstyle"], {"default": "random"}),
                "clothing_color": (["none", "random", "Neutral Color", "black", "white", "gray", "Beige", "Khaki", "Camel Color", "Cool color", "Navy Blue", "Sky blue", "Royal Blue", "Light Blue", "Dark green", "Army Green", "Light Green", "Warm color", "Red", "wine", "Light Red", "pink", "Rose Pink", "Light Pink", "Orange color", "Yellow", "Light Yellow", "Purple", "Light Purple", "Dark Purple", "Brown", "Coffee brown", "Denim Blue", "Fluorescent color", "Fluorescent yellow", "Fluorescent green", "Gold", "Silver"], {"default": "none"}),
                "clothing_style": (["none", "random", "V-Neck T-Shirt", "Crew neck T-shirt", "Shirt", "V-Neck Shirt", "Polo Shirt", "Puff Sleeves", "Sweater", "Hoodie", "Jacket", "Blazer", "V-Neck Formal Wear", "Trench Coat", "Leather Jacket", "Down jacket", "High-End Wedding Dress", "High-End Gown", "Vest", "Dress", "Denim Shirt", "Military Uniform", "Police Uniform", "Nurse Uniform", "Chef uniform", "School uniform", "White Coat", "Pajamas", "Qipao", "Pencil skirt", "Overalls", "Spring clothes", "Summer wear", "Autumn Wear", "Winter Wear"], {"default": "random"}),
                "accessories_and_ornaments": (["none", "random", "Tie", "Plaid tie", "Diagonal Tie", "Bow Tie", "Bow Tie", "Belt", "Scarf"], {"default": "random"}),
                "makeup": (["none", "random", "No Makeup", "Light Makeup", "Daily makeup", "Fresh Makeup", "Natural Makeup", "Office makeup", "Smoky Makeup", "Evening makeup", "Bridal Makeup", "Stage makeup", "Korean Makeup", "Japanese style makeup", "Chinese Classical Makeup", "Retro makeup", "Western makeup", "Pure Desire Makeup"], {"default": "random"}),
                "emoji": (["none", "random", "Smile", "Laughing hard", "Smile", "Sweet Smile and White Teeth", "Cold Expression", "Sneer"], {"default": "random"}),
                "background_color": (["none", "random", "Simple Background", "Neutral Color", "black", "white", "gray", "Beige", "Khaki", "Camel Color", "Cool color", "Navy Blue", "Sky blue", "Royal Blue", "Light Blue", "Dark green", "Army Green", "Light Green", "Warm color", "Red", "wine", "Light Red", "pink", "Rose Pink", "Light Pink", "Orange color", "Yellow", "Light Yellow", "Purple", "Light Purple", "Dark Purple", "Brown", "Coffee brown", "Denim Blue", "Fluorescent color", "Fluorescent yellow", "Fluorescent green", "Gold", "Silver"], {"default": "Simple Background"}),
                "other_accessories": (["none", "random", "Hat", "Glasses", "Thin-Rimmed Glasses", "Thick-Rimmed Glasses", "Earrings", "Stud earrings", "Necklace", "Headpiece", "Headband"], {"default": "none"}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff}),  # Added random seed
            }
        }

    RETURN_TYPES = ("STRING",)
    FUNCTION = "generate_prompt"
    CATEGORY = "💧 Goohai Toolbox/ID Photo"

    def generate_prompt(self, **kwargs):
        # Set random seed
        seed = kwargs.get("seed", 0)
        random.seed(seed)

        def process_param(param_name):
            value = kwargs[param_name]
            options = self.INPUT_TYPES()["required"][param_name][0]
            
            if value == "none":
                return ""
            if value == "random":
                valid_options = [opt for opt in options if opt not in ("none", "random")]
                return random.choice(valid_options) if valid_options else ""
            return value

        prompt_parts = []

        # Process basic description (body type + nationality + gender)
        base_descs = []
        for param in ["body_type","nationality","gender"]:
            value = process_param(param)
            if value:
                base_descs.append(value)
        if base_descs:
            prompt_parts.append(f"a {' '.join(base_descs)}")

        # Process combined parameters
        combo_params = [
            ("composition", ""),
            ("hair_color", "hairstyle", " "),
            ("clothing_color", "clothing_style", " "),
            ("accessories_and_ornaments", ""),
            ("emoji", ""),
            ("makeup", ""),
            ("other_accessories", ""),
        ]

        for item in combo_params:
            if len(item) == 3:
                param1, param2, sep = item
                val1 = process_param(param1)
                val2 = process_param(param2)
                if val1 or val2:
                    combined = sep.join(filter(None, [val1, val2]))
                    prompt_parts.append(combined)
            else:
                param, _ = item
                value = process_param(param)
                if value:
                    prompt_parts.append(value)

        # Process background color
        background = process_param("background_color")
        if background:
            prompt_parts.append(f"{background}simple background")

        final_prompt = ", ".join(filter(None, prompt_parts))
        return (final_prompt,)

NODE_CLASS_MAPPINGS = {
    "SimpleIDPhotoPrompts": SimpleIDPhotoPrompts
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "SimpleIDPhotoPrompts": "Goohai - Simple ID Photo Prompt"
}
