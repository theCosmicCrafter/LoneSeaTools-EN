import torch
import numpy as np
import comfy

class AlignMaskCenter:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "subject_mask": ("MASK",),
                "reference_mask": ("MASK",),
            }
        }

    RETURN_TYPES = ("MASK",)
    RETURN_NAMES = ("Align Mask",)
    FUNCTION = "align"
    CATEGORY = "💧 Goohai Toolbox/Mask"

    def align(self, subject_mask, reference_mask):
        # Validity check
        if subject_mask.shape != reference_mask.shape:
            return (subject_mask,)
        
        # Convert to numpy array
        ref_mask = reference_mask.cpu().numpy()[0]
        sub_mask = subject_mask.cpu().numpy()[0]
        
        # Check for all-black case
        if np.max(ref_mask) == 0 or np.max(sub_mask) == 0:
            return (subject_mask,)

        # Get horizontal center of reference mask
        ref_cols = np.where(ref_mask > 0)[1]
        if len(ref_cols) == 0:
            return (subject_mask,)
        target_center = (np.min(ref_cols) + np.max(ref_cols)) // 2

        # Get original region of subject mask
        sub_rows = np.where(sub_mask > 0)[0]
        sub_cols = np.where(sub_mask > 0)[1]
        if len(sub_cols) == 0:
            return (subject_mask,)
        
        y1, y2 = np.min(sub_rows), np.max(sub_rows)
        orig_x1, orig_x2 = np.min(sub_cols), np.max(sub_cols)
        orig_width = orig_x2 - orig_x1
        w = sub_mask.shape[1]

        # Calculate the offset amount that needs to be moved
        current_center = (orig_x1 + orig_x2) // 2
        delta = target_center - current_center

        # Error tolerance check
        if abs(delta) < orig_width * 0.05:
            return (subject_mask,)

        # New boundary calculation (core correction logic)
        new_x1 = orig_x1 + delta
        new_x2 = orig_x2 + delta
        
        # Left side out-of-bounds handling
        if new_x1 < 0:
            overflow = -new_x1
            new_x1 = 0
            new_x2 = orig_x2 + delta - overflow  # right side shrinks leftward
            if new_x2 < 0:  # Double protection
                new_x2 = 0

        # Right boundary overflow handling
        if new_x2 >= w:
            overflow = new_x2 - (w-1)
            new_x2 = w-1
            new_x1 = orig_x1 + delta + overflow  # left side shrinks rightward
            if new_x1 >= w:  # Double protection
                new_x1 = w-1

        # Final boundary constraint
        final_x1 = max(0, int(new_x1))
        final_x2 = min(w-1, int(new_x2))
        
        # Rebuild mask (maintain vertical range)
        aligned_mask = np.zeros_like(sub_mask)
        if final_x1 <= final_x2:  # Valid region check
            aligned_mask[y1:y2+1, final_x1:final_x2+1] = 1

        return (torch.from_numpy(aligned_mask).unsqueeze(0).to(subject_mask.device),)

# Node registration
NODE_CLASS_MAPPINGS = {
    "AlignMaskCenter_孤海": AlignMaskCenter
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "AlignMaskCenter_孤海": "Goohai - Mask Center Alignment"
}
