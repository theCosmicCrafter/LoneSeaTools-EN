import random
import time
import comfy

class GH_EffectSwitcher:
    """
    Goohai-Effect Switch Node - 14-15 digit random seed version (with cache optimization)
    Added "fix_this_effect" function, which can reuse the output value of the previous time
    """
    def __init__(self):
        self.last_output = None
        self.last_choice = None
        self.last_effect = None  # Track the type of effect used last time
        self.last_used_cache = False  # Track whether cache was used last time

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "effect_selection": (["high_similarity", "face_micro_beauty", "random_effect"], 
                          {"default": "high_similarity"}),
                "fix_this_effect": ("BOOLEAN", {"default": False}),  # New boolean switch
            }
        }

    RETURN_TYPES = ("INT",)
    RETURN_NAMES = ("int",)
    FUNCTION = "switch_effect"
    CATEGORY = "💧 Goohai Toolbox/Logic"

    def generate_14_15_seed(self):
        """Generate Random Seed of 14-15 Digits"""
        if random.random() < 0.5:
            min_val = 10**13
            max_val = 10**14 - 1
        else:
            min_val = 10**14
            max_val = 10**15 - 1
        
        return random.randint(min_val, max_val)

    def switch_effect(self, effect_selection, fixed_effect):
        # If "fix_this_effect" is enabled and there is a cached value, return the cached value directly
        if fixed_effect and self.last_output is not None:
            self.last_used_cache = True
            return (self.last_output,)
            
        self.last_used_cache = False
        
        # Process three effect modes
        if effect_selection == "high_similarity":
            output_value = 970755074317040
        elif effect_selection == "face_micro_beauty":
            output_value = 1077796217562309
        else:  # Random effect
            output_value = self.generate_14_15_seed()
        
        # Update cache
        self.last_output = output_value
        self.last_choice = effect_selection
        self.last_effect = effect_selection
        
        return (output_value,)

    def IS_CHANGED(self, effect_selection, fixed_effect, **kwargs):
        """Core method for implementing caching mechanism"""
        # If "fix_this_effect" is enabled and there is a cached value, treat as no change
        if fixed_effect and self.last_output is not None:
            return getattr(self, "_unchanged_token", None) or "unchanged"
            
        # Random effects always require re-execution
        if effect_selection == "random_effect":
            return float(time.time())
        
        # Fixed effect: only needs execution when different from last selection
        if effect_selection != self.last_effect:
            return effect_selection
        
        # Return special marker indicating use of cache
        return getattr(self, "_unchanged_token", None) or "unchanged"

    def display(self):
        """Display effect value and output value in node interface"""
        if self.last_choice is None or self.last_output is None:
            return "Not executed"
            
        num_str = str(self.last_output)
        digits = len(num_str)
        digit_info = f"{digits} digits"
        
        # Use member variables instead of parameters
        if self.last_choice == "high_similarity":
            type_info = "(Fixed Value)"
        elif self.last_choice == "face_micro_beauty":
            type_info = "(Fixed Value)"
        else:
            type_info = "(Random Value)"
        
        # Add cache usage flag
        cache_info = "[Use Cache]" if self.last_used_cache else ""
        
        return {
            "effect_selection": self.last_choice,
            "integer_value": f"{self.last_output} {digit_info} {type_info}{cache_info}"
        }

# Node registration
NODE_CLASS_MAPPINGS = {"GH_EffectSwitcher": GH_EffectSwitcher}
NODE_DISPLAY_NAME_MAPPINGS = {"GH_EffectSwitcher": "Goohai - Effect Switching"}
