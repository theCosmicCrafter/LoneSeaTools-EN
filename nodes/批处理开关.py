import comfy.sd
import comfy.utils

class GuHaiParameterSummary:
    FUNCTION = "get_params"    
    CATEGORY = "💧 Goohai Toolbox/Logic"
    RETURN_TYPES = ("BOOLEAN", "BOOLEAN", "FLOAT", "FLOAT")
    RETURN_NAMES = ("Boolean1", "Boolean2", "Float 1", "Float 2")
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "batch_process": ("BOOLEAN", {
                    "default": False,
                    "label": "batch_process",
                    "display": ["Off", "On"]  # Add custom display
                }),
                "include_subdirs": ("BOOLEAN", {
                    "default": False,
                    "label": "include_subdirs",
                    "display": ["Off", "On"]  # Add custom display
                }),
                "top_of_head_proportion": ("FLOAT", {"min": 0, "max": 0.5, "default": 0.1, "step": 0.01, "label": "top_of_head_proportion"}),
                "face_ratio": ("FLOAT", {"min": 0.1, "max": 0.8, "default": 0.5, "step": 0.01, "label": "face_ratio"}),
            }
        }

    def get_params(self, batch_process, include_subfolders, headroom_ratio, face_ratio):
        return (batch_process, include_subfolders, headroom_ratio, face_ratio)

NODE_CLASS_MAPPINGS = {
    "GuHaiParameterSummary": GuHaiParameterSummary
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "GuHaiParameterSummary": "Goohai Batch Processing Switch"
}
