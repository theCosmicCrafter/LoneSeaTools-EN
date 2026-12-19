import torch

class MaskAlign:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "mask": ("MASK",),
                "horizontal_alignment": ("BOOLEAN", {"default": False}),
                "vertical_alignment": ("BOOLEAN", {"default": False}),
                "merge_bbox": ("BOOLEAN", {"default": False}),
            },
            "optional": {
                "reference_mask": ("MASK",),
            }
        }
    
    RETURN_TYPES = ("MASK",)
    FUNCTION = "align_mask"
    CATEGORY = "💧 Goohai Toolbox/Mask"
    DESCRIPTION = "Goohai - mask alignment"

    def align_mask(self, mask, horizontal_alignment, vertical_align, merge_bbox, reference_mask=None):
        # Process single mask
        if mask.dim() == 3:
            mask = mask[0]
        H, W = mask.shape
        
        # Check if reference mask is valid
        ref_valid = False
        if reference_mask is not None:
            if reference_mask.dim() == 3:
                reference_mask = reference_mask[0]
            ref_valid = torch.any(reference_mask > 0.01)
        
        # Case A: No valid reference mask
        if not ref_valid:
            if not horizontal_alignment and not vertical_align:
                return (mask.unsqueeze(0),)
            
            # Calculate bounding box of original mask
            non_zero = torch.nonzero(mask > 0.01)
            if non_zero.numel() == 0:
                return (mask.unsqueeze(0),)
                
            y_min, x_min = non_zero.min(dim=0)[0]
            y_max, x_max = non_zero.max(dim=0)[0]
            bbox_h = y_max - y_min + 1
            bbox_w = x_max - x_min + 1
            
            # Calculate the target position (using safe cropping)
            target_y = max(0, min(int((H - bbox_h) / 2), H - bbox_h)) if vertical_align else y_min
            target_x = max(0, min(int((W - bbox_w) / 2), W - bbox_w)) if horizontal_alignment else x_min
            
            # Create new mask
            new_mask = torch.zeros((H, W))
            
            # Safely copy mask content to prevent out of bounds
            src_y_start = max(0, y_min)
            src_y_end = min(y_min + bbox_h, H)
            src_x_start = max(0, x_min)
            src_x_end = min(x_min + bbox_w, W)
            
            dst_y_start = max(0, target_y)
            dst_y_end = min(target_y + bbox_h, H)
            dst_x_start = max(0, target_x)
            dst_x_end = min(target_x + bbox_w, W)
            
            # Calculate the actual copy size
            copy_h = min(src_y_end - src_y_start, dst_y_end - dst_y_start)
            copy_w = min(src_x_end - src_x_start, dst_x_end - dst_x_start)
            
            if copy_h > 0 and copy_w > 0:
                new_mask[dst_y_start:dst_y_start+copy_h, dst_x_start:dst_x_start+copy_w] = \
                    mask[src_y_start:src_y_start+copy_h, src_x_start:src_x_start+copy_w]
                
            return (new_mask.unsqueeze(0),)
        
        # Case B: Valid reference mask exists
        # Calculate bounding box of reference mask
        ref_non_zero = torch.nonzero(reference_mask > 0.01)
        if ref_non_zero.numel() == 0:
            return (mask.unsqueeze(0),)
            
        ref_y_min, ref_x_min = ref_non_zero.min(dim=0)[0]
        ref_y_max, ref_x_max = ref_non_zero.max(dim=0)[0]
        ref_center_y = int((ref_y_min + ref_y_max) / 2)
        ref_center_x = int((ref_x_min + ref_x_max) / 2)
        
        # Calculate bounding box of original mask
        non_zero = torch.nonzero(mask > 0.01)
        if non_zero.numel() == 0:
            if merge_bbox:
                # Create bounding box for reference mask
                merged_mask = torch.zeros((H, W))
                merged_mask[ref_y_min:ref_y_max+1, ref_x_min:ref_x_max+1] = 1
                return (merged_mask.unsqueeze(0),)
            return (mask.unsqueeze(0),)
            
        y_min, x_min = non_zero.min(dim=0)[0]
        y_max, x_max = non_zero.max(dim=0)[0]
        bbox_h = y_max - y_min + 1
        bbox_w = x_max - x_min + 1
        
        # Calculate the target position (using safe cropping)
        target_y = ref_center_y - int(bbox_h/2) if vertical_align else y_min
        target_x = ref_center_x - int(bbox_w/2) if horizontal_alignment else x_min
        
        # Create aligned mask
        aligned_mask = torch.zeros((H, W))
        
        # Safely copy mask content to prevent out of bounds
        src_y_start = max(0, y_min)
        src_y_end = min(y_min + bbox_h, H)
        src_x_start = max(0, x_min)
        src_x_end = min(x_min + bbox_w, W)
        
        dst_y_start = max(0, target_y)
        dst_y_end = min(target_y + bbox_h, H)
        dst_x_start = max(0, target_x)
        dst_x_end = min(target_x + bbox_w, W)
        
        # Calculate the actual copy size
        copy_h = min(src_y_end - src_y_start, dst_y_end - dst_y_start)
        copy_w = min(src_x_end - src_x_start, dst_x_end - dst_x_start)
        
        if copy_h > 0 and copy_w > 0:
            aligned_mask[dst_y_start:dst_y_start+copy_h, dst_x_start:dst_x_start+copy_w] = \
                mask[src_y_start:src_y_start+copy_h, src_x_start:src_x_start+copy_w]
        
        # Process merged BBOX
        if merge_bbox:
            # Calculate merged bounding box
            all_y = torch.cat([ref_non_zero[:, 0], torch.nonzero(aligned_mask > 0.01)[:, 0]]).clamp(0, H-1)
            all_x = torch.cat([ref_non_zero[:, 1], torch.nonzero(aligned_mask > 0.01)[:, 1]]).clamp(0, W-1)
            
            if all_y.numel() == 0 or all_x.numel() == 0:
                merged_mask = torch.zeros((H, W))
            else:
                min_y = all_y.min()
                max_y = all_y.max()
                min_x = all_x.min()
                max_x = all_x.max()
                
                # Create rectangular mask
                merged_mask = torch.zeros((H, W))
                merged_mask[min_y:max_y+1, min_x:max_x+1] = 1
            return (merged_mask.unsqueeze(0),)
        
        return (aligned_mask.unsqueeze(0),)

# Node registration
NODE_CLASS_MAPPINGS = {
    "孤海-遮罩对齐": MaskAlign
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海-遮罩对齐": "Goohai - Mask Alignment v2"
}
