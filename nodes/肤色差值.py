import torch
import torch.nn.functional as F

class GhostSeaSkinColorDifference:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image1": ("IMAGE",),
                "image2": ("IMAGE",),
                "color_threshold": ("INT", {
                    "default": 150,
                    "min": 1,
                    "max": 255,
                    "step": 1,
                    "display": "slider"
                }),
            },
            "optional": {
                "mask_1": ("MASK",),
                "mask_2": ("MASK",),
            }
        }
    
    RETURN_TYPES = ("FLOAT", "BOOLEAN",)
    RETURN_NAMES = ("Color Difference", "S Boolean Value",)
    FUNCTION = "calculate_difference"
    CATEGORY = "💧 Goohai Toolbox/Color"
    DESCRIPTION = "Compare color difference between two images, output saturation boolean toggle"

    def calculate_difference(self, image1, image2, color_threshold, mask_1=None, mask_2=None):
        # Ensure image processing is on CPU
        image1 = image1.cpu().float()
        image2 = image2.cpu().float()
        
        # Process mask
        mask_1 = self.prepare_mask(mask_1, image1.shape)
        mask_2 = self.prepare_mask(mask_2, image2.shape)
        
        # Calculate the average color and saturation
        color1, saturation1 = self.calculate_avg_color_and_saturation(image1, mask_1)
        color2, saturation2 = self.calculate_avg_color_and_saturation(image2, mask_2)
        
        # Check saturation condition
        s_boolean = self.check_saturation_condition(saturation1, saturation2)
        
        # If saturation condition met, set color difference directly to 1.0
        if s_boolean:
            color_diff = 1.0
        else:
            # Otherwise calculate color difference
            color_difference = torch.sqrt(torch.sum((color1 - color2) ** 2)).item()
            
            # Normalize to 0-1 range based on threshold
            color_diff = min(color_difference / color_threshold, 1.0)
        
        # Return boolean instead of float
        return (color_diff, s_boolean,)
    
    def check_saturation_condition(self, saturation1, saturation2):
        """Check saturation special condition: returns True if one image has saturation <5% and another >15%"""
        # Convert to percentage value
        saturation1 *= 100
        saturation2 *= 100
        
        # Condition 1: Image 1 low saturation and Image 2 high saturation
        cond1 = saturation1 < 5 and saturation2 > 15
        
        # Condition 2: Image 2 low saturation and Image 1 high saturation
        cond2 = saturation2 < 5 and saturation1 > 15
        
        return cond1 or cond2

    def prepare_mask(self, mask, image_shape):
        """Process mask into binary mask matching image dimensions"""
        if mask is None:
            return torch.ones((image_shape[1], image_shape[2]))
        
        mask = mask.cpu().float()
        
        # Process multi-channel mask
        if mask.dim() == 3 and mask.size(0) > 1:
            mask = mask.mean(dim=0, keepdim=True)
        
        # Resize
        mask = F.interpolate(
            mask.unsqueeze(0), 
            size=image_shape[1:3], 
            mode="bilinear",
            align_corners=False
        )
        
        # Convert to binary mask (values > 0.5 considered valid area)
        return (mask[0, 0] > 0.5).float()

    def calculate_avg_color_and_saturation(self, image, mask):
        """Calculate Average RGB and Saturation in Mask Area"""
        # Ensure correct image dimensions [batch, height, width, channels]
        if image.dim() == 4:
            # Take only the first batch
            image = image[0]
        
        # Apply mask
        mask_region = mask.unsqueeze(-1)  # Add channel dimension to match image
        valid_pixels = torch.sum(mask)
        
        if valid_pixels == 0:
            return torch.tensor([0.0, 0.0, 0.0]), 0.0
        
        # Calculate the average RGB value
        average_color = torch.sum(image * mask_region, dim=(0, 1)) / valid_pixels
        
        # Calculate the average saturation
        # Formula: saturation = (max(R,G,B) - min(R,G,B)) / max(R,G,B) [avoid division by zero]
        rgb_min = torch.min(image, dim=2)[0]
        rgb_max = torch.max(image, dim=2)[0]
        
        # Process zero denominator case
        valid_max = torch.maximum(rgb_max, torch.tensor(1e-6))
        saturation = (rgb_max - rgb_min) / valid_max
        
        # Calculate the average saturation of the entire mask area
        average_saturation = torch.sum(saturation * mask) / valid_pixels
        
        # Return RGB color in 0-255 range and saturation in 0-1 range
        return average_color * 255.0, average_saturation.item()

# Node registration
NODE_CLASS_MAPPINGS = {
    "孤海-肤色差值": GhostSeaSkinColorDifference
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海-肤色差值": "Goohai - skin color difference"
}
