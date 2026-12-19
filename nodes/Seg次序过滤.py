import torch
import numpy as np
import cv2
from typing import List, Tuple
from types import SimpleNamespace
import sys

class GoohaiSegOrderFilter:
    @classmethod
    def INPUT_TYPES(s):
        return {
            "required": {
                "priority_rule": ([
                    "area",
                    "width", 
                    "height",
                    "left-right top-bottom",
                    "left-right bottom-top",
                    "top-bottom left-right",
                    "bottom-top left-right"
                ],),
                "direction": (["forward", "reverse"],),
                "start_index": ("INT", {
                    "default": 0,
                    "min": 0,
                    "max": sys.maxsize,
                    "step": 1
                }),
                "filter_count": ("INT", {
                    "default": 1,
                    "min": 0,
                    "max": sys.maxsize,
                    "step": 1
                }),
                "group_threshold": ("INT", {
                    "default": 50,
                    "min": 1,
                    "max": 500,
                    "step": 1,
                    "tooltip": "Percentage: after discard-factor filtering, the mean bounding-rect size of each mask’s largest connected region is computed. Left-right modes use mean width, top-bottom modes use mean height; 50 = 50% of the mean - coordinate gaps beyond that start a new group."
                }),
            },
            "optional": {
                "Seg": ("SEGS",),
                "masks": ("MASK", {"tooltip": "Sorts by each mask’s largest connected region; output keeps the full mask. When Seg is also connected, Seg wins."}),
                "discard_factor": ("FLOAT", {
                    "default": 0.0,
                    "min": 0.0,
                    "max": 5.0,
                    "step": 0.01,
                    "tooltip": "0 disables filtering; a single mask outputs directly. Non-zero first drops masks whose center lies in the outer 1/20 edge band of any canvas side (excluded from the reference calc). By input count: 2-3 inputs keep the mask nearest the canvas center within the center ninth, else the one with the longest edge; 4 inputs keep the 2 nearest center; 5+ keep 3. After excluding small masks whose long edge is under 2/3 of the best candidate’s, mean long edge a is computed. Position is judged by white-region bounding-rect center. Masks whose long edge differs from a by more than factor*a are dropped. 0.5 keeps [0.5a, 1.5a]; larger is looser. If size filtering drops everything, non-edge candidates are restored; if edge exclusion drops everything, the original input is restored."
                }),
                "merge_masks": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "On: merge the filtered masks into one. Off: output mask groups. Seg output always keeps separate segments."
                }),
            },
        }
    
    RETURN_TYPES = ("SEGS", "MASK")
    RETURN_NAMES = ("Seg", "Mask")
    FUNCTION = "filter_segments"
    CATEGORY = "💧Goohai Toolbox/Mask"
    
    def get_segment_area(self, seg) -> float:
        """Compute segment area"""
        if hasattr(seg, 'sort_area'):
            return seg.sort_area
        if hasattr(seg, 'cropped_mask') and seg.cropped_mask is not None:
            mask = seg.cropped_mask
            if isinstance(mask, torch.Tensor):
                if mask.dim() == 3:
                    mask = mask[0]  # keep the legacy Seg area sort rule
                return float(torch.sum(mask > 0.1).item())
            elif isinstance(mask, np.ndarray):
                return float(np.sum(mask > 0.1))
        return 0.0
    
    def get_segment_bbox(self, seg) -> tuple:
        """Get segment bounding-box info"""
        if hasattr(seg, 'bbox'):
            bbox = seg.bbox
            if isinstance(bbox, (list, tuple, np.ndarray, torch.Tensor)) and len(bbox) >= 4:
                return tuple(float(value) for value in bbox[:4])
        return (0, 0, 0, 0)
    
    def get_segment_mask(self, seg) -> torch.Tensor:
        """Get segment mask"""
        if hasattr(seg, 'cropped_mask') and seg.cropped_mask is not None:
            mask = seg.cropped_mask
            if isinstance(mask, torch.Tensor):
                return mask
            elif isinstance(mask, np.ndarray):
                return torch.from_numpy(mask)
        
        # Return a default empty mask
        return torch.zeros((1, 512, 512), dtype=torch.float32)
    
    def get_segment_feature(self, seg, feature_type: str) -> float:
        """Get the feature value of a segment by type"""
        bbox = self.get_segment_bbox(seg)
        if not bbox or len(bbox) < 4:
            return 0.0
        
        x1, y1, x2, y2 = bbox
        width = x2 - x1
        height = y2 - y1
        
        if feature_type == "area":
            return self.get_segment_area(seg)
        elif feature_type == "width":
            return float(width)
        elif feature_type == "height":
            return float(height)
        elif feature_type == "left-right top-bottom":
            # Combined x1+y1 key: sort by x1 first, then y1
            return float(x1) * 10000 + float(y1)
        elif feature_type == "left-right bottom-top":
            # Combined x1+y2 key: sort by x1 first, then y2 (y2 = bottom edge)
            return float(x1) * 10000 + float(y2)
        
        return 0.0
    
    def group_segments_by_x(self, segs_list: List, threshold: float) -> List[List]:
        """Group segments by X1 coordinate"""
        if not segs_list:
            return []
        
        # Sort by X1 first
        sorted_by_x = sorted(segs_list, key=lambda seg: self.get_segment_bbox(seg)[0])
        
        groups = []
        current_group = []
        current_x = None
        
        for seg in sorted_by_x:
            x1, y1, x2, y2 = self.get_segment_bbox(seg)
            
            if current_x is None:
                # First element
                current_group.append(seg)
                current_x = x1
            elif abs(x1 - current_x) <= threshold:
                # X close enough - join current group
                current_group.append(seg)
            else:
                # X gap too large - start new group
                if current_group:
                    groups.append(current_group)
                current_group = [seg]
                current_x = x1
        
        # Append the last group
        if current_group:
            groups.append(current_group)
        
        return groups
    
    def sort_groups_left_right_top_bottom(self, groups: List[List], reverse_order: bool) -> List:
        """Left-right top-bottom sort: groups go left to right, members top to bottom"""
        # Sort groups left-to-right by mean X
        groups_sorted = sorted(groups, key=lambda group: np.mean([self.get_segment_bbox(seg)[0] for seg in group]))
        
        result = []
        for group in groups_sorted:
            # Within group, sort top-to-bottom by Y1 (small Y1 first)
            group_sorted = sorted(group, key=lambda seg: self.get_segment_bbox(seg)[1])
            result.extend(group_sorted)
        
        if reverse_order:
            result = list(reversed(result))
        
        return result
    
    def sort_groups_left_right_bottom_top(self, groups: List[List], reverse_order: bool) -> List:
        """Left-right bottom-top sort: groups go left to right, members bottom to top"""
        # Sort groups left-to-right by mean X
        groups_sorted = sorted(groups, key=lambda group: np.mean([self.get_segment_bbox(seg)[0] for seg in group]))
        
        result = []
        for group in groups_sorted:
            # Within group, sort bottom-to-top by Y2 (large Y2 last)
            group_sorted = sorted(group, key=lambda seg: self.get_segment_bbox(seg)[3], reverse=True)
            result.extend(group_sorted)
        
        if reverse_order:
            result = list(reversed(result))
        
        return result

    def get_largest_component_bbox(self, seg) -> tuple:
        # masks input already has largest-region computed - reuse it; Seg input uses the actual cropped mask.
        if hasattr(seg, 'sort_area'):
            return self.get_segment_bbox(seg)
        mask = self.mask_batch(self.get_segment_mask(seg))
        x1, y1, x2, y2 = seg.crop_region
        if x2 <= x1 or y2 <= y1:
            return self.get_segment_bbox(seg)
        if mask.shape[-2:] != (y2 - y1, x2 - x1):
            mask = torch.nn.functional.interpolate(
                mask.to(dtype=torch.float32).unsqueeze(1), size=(y2 - y1, x2 - x1),
                mode='bilinear', align_corners=False
            ).squeeze(1)
        active = (mask > 0.1).any(dim=0).to(device='cpu', dtype=torch.uint8).numpy()
        count, _, stats, _ = cv2.connectedComponentsWithStats(active, connectivity=8)
        if count <= 1:
            return self.get_segment_bbox(seg)
        component = stats[1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])]
        x, y, width, height = map(int, component[:4])
        return (x1 + x, y1 + y, x1 + x + width, y1 + y + height)

    def sort_top_bottom_left_right(self, segs_list: List, threshold: int, reverse_order: bool,
                                  bottom_first: bool = False) -> List:
        positions = [(seg, self.get_largest_component_bbox(seg)) for seg in segs_list]
        heights = [bbox[3] - bbox[1] for _, bbox in positions
                   if bbox[2] > bbox[0] and bbox[3] > bbox[1]]
        threshold = sum(heights) / len(heights) * threshold / 100 if heights else 0.0
        positions.sort(key=lambda item: item[1][1])
        groups = []
        current_group = []
        top_sum = 0.0
        for seg, bbox in positions:
            top = bbox[1]
            # Compare against the mean top-Y of masks already in the row; beyond threshold starts a new row.
            if current_group and top - top_sum / len(current_group) > threshold:
                groups.append(current_group)
                current_group = []
                top_sum = 0.0
            current_group.append((seg, bbox))
            top_sum += top
        if current_group:
            groups.append(current_group)
        if bottom_first:
            groups.reverse()
        result = [seg for group in groups
                  for seg, _ in sorted(group, key=lambda item: item[1][0])]
        return list(reversed(result)) if reverse_order else result
    
    @staticmethod
    def mask_batch(mask) -> torch.Tensor:
        if isinstance(mask, np.ndarray):
            mask = torch.from_numpy(mask)
        if mask.dim() == 2:
            mask = mask.unsqueeze(0)
        elif mask.dim() == 4:
            if mask.shape[1] == 1:
                mask = mask.squeeze(1)
            elif mask.shape[0] == 1:
                mask = mask.squeeze(0)
        if mask.dim() != 3:
            raise ValueError("Mask must be [H, W] or [B, H, W] format")
        return mask

    def create_full_mask(self, shape, segs, crop_regions, merge=True) -> torch.Tensor:
        h, w = shape
        full_mask = torch.zeros((h, w), dtype=torch.float32)
        mask_batches = []
        for seg, crop_region in zip(segs, crop_regions):
            mask = self.mask_batch(self.get_segment_mask(seg)).to(device='cpu', dtype=torch.float32)
            x1, y1, x2, y2 = crop_region
            crop_h, crop_w = y2 - y1, x2 - x1
            if mask.shape[-2:] != (crop_h, crop_w):
                mask = torch.nn.functional.interpolate(
                    mask.unsqueeze(1), size=(crop_h, crop_w),
                    mode='bilinear', align_corners=False
                ).squeeze(1)
            if merge:
                if y1 >= 0 and y2 <= h and x1 >= 0 and x2 <= w:
                    full_mask[y1:y2, x1:x2] = torch.maximum(
                        full_mask[y1:y2, x1:x2], mask.amax(dim=0)
                    )
            else:
                batch = torch.zeros((mask.shape[0], h, w), dtype=torch.float32)
                if y1 >= 0 and y2 <= h and x1 >= 0 and x2 <= w:
                    batch[:, y1:y2, x1:x2] = mask
                mask_batches.append(batch)
        if merge:
            # Keep the 2D merged-mask output for old workflows.
            return full_mask
        return torch.cat(mask_batches, dim=0) if mask_batches else full_mask.unsqueeze(0)

    def sort_segments(self, segs_list, priority_rule, direction, group_threshold):
        # Sort the segments
        reverse_sort = (direction == "forward")
        
        if priority_rule == "area":
            # Sort by area - forward = largest first
            sorted_segs = sorted(segs_list, key=lambda seg: self.get_segment_feature(seg, "area"), reverse=reverse_sort)
        
        elif priority_rule == "width":
            # Sort by width - forward = largest first
            sorted_segs = sorted(segs_list, key=lambda seg: self.get_segment_feature(seg, "width"), reverse=reverse_sort)
        
        elif priority_rule == "height":
            # Sort by height - forward = largest first
            sorted_segs = sorted(segs_list, key=lambda seg: self.get_segment_feature(seg, "height"), reverse=reverse_sort)
        
        elif priority_rule in ("left-right top-bottom", "left-right bottom-top"):
            bboxes = [self.get_largest_component_bbox(seg) for seg in segs_list]
            widths = [x2 - x1 for x1, y1, x2, y2 in bboxes if x2 > x1 and y2 > y1]
            threshold = sum(widths) / len(widths) * group_threshold / 100 if widths else 0.0
            groups = self.group_segments_by_x(segs_list, threshold)
            if priority_rule == "left-right top-bottom":
                sorted_segs = self.sort_groups_left_right_top_bottom(groups, not reverse_sort)
            else:
                sorted_segs = self.sort_groups_left_right_bottom_top(groups, not reverse_sort)

        elif priority_rule in ("top-bottom left-right", "bottom-top left-right"):
            sorted_segs = self.sort_top_bottom_left_right(
                segs_list, group_threshold, not reverse_sort, bottom_first=(priority_rule == "bottom-top left-right")
            )
        
        else:
            # Default: no sorting
            sorted_segs = segs_list
        
        return sorted_segs

    def get_white_bbox(self, seg, image_shape):
        """Use the actual white region (all connected areas), not the detection or crop box."""
        h, w = image_shape
        x1, y1, x2, y2 = seg.crop_region
        mask = self.mask_batch(self.get_segment_mask(seg))
        if x2 <= x1 or y2 <= y1:
            return (0, 0, 0, 0)
        if mask.shape[-2:] != (y2 - y1, x2 - x1):
            mask = torch.nn.functional.interpolate(
                mask.to(dtype=torch.float32).unsqueeze(1), size=(y2 - y1, x2 - x1),
                mode='bilinear', align_corners=False
            ).squeeze(1)
        left, top = max(0, x1), max(0, y1)
        right, bottom = min(w, x2), min(h, y2)
        if right <= left or bottom <= top:
            return (0, 0, 0, 0)
        active = (mask[:, top-y1:bottom-y1, left-x1:right-x1] > 0.1).any(dim=0)
        x, y, width, height = cv2.boundingRect(active.to(device='cpu', dtype=torch.uint8).numpy())
        if width == 0 or height == 0:
            return (0, 0, 0, 0)
        return (left + x, top + y, left + x + width, top + y + height)

    @staticmethod
    def get_reference_lengths(bboxes, image_shape, input_count):
        h, w = image_shape
        if h <= 0 or w <= 0:
            return []
        candidates = [
            (max(x2 - x1, y2 - y1), (x1 + x2) / (2 * w), (y1 + y2) / (2 * h))
            for x1, y1, x2, y2 in bboxes if x2 > x1 and y2 > y1
        ]
        if not candidates:
            return []
        if input_count <= 3:
            central = [item for item in candidates
                       if 1/3 <= item[1] <= 2/3 and 1/3 <= item[2] <= 2/3]
            if not central:
                return [max(item[0] for item in candidates)]
            candidates = central
            reference_count = 1
        else:
            reference_count = 2 if input_count == 4 else 3
        nearest = sorted(candidates, key=lambda item: ((item[1] - 0.5)**2 + (item[2] - 0.5)**2,
                                                        -item[2]))[:reference_count]
        largest = max(item[0] for item in nearest)
        # Small faces stay out of the reference average so background faces can not drag the baseline and drop the subject.
        return [item[0] for item in nearest if item[0] >= largest * 2 / 3]

    def discard_by_size(self, segments, image_shape, factor):
        if factor == 0 or len(segments) <= 1:
            return segments
        bboxes = [self.get_white_bbox(seg, image_shape) for seg in segments]
        h, w = image_shape
        interior = [(seg, bbox) for seg, bbox in zip(segments, bboxes)
                    if w / 20 < (bbox[0] + bbox[2]) / 2 < w * 19 / 20
                    and h / 20 < (bbox[1] + bbox[3]) / 2 < h * 19 / 20]
        if not interior:
            return segments
        input_count = len(segments)
        segments = [seg for seg, _ in interior]
        bboxes = [bbox for _, bbox in interior]
        lengths = [max(x2 - x1, y2 - y1) for x1, y1, x2, y2 in bboxes]
        reference_lengths = self.get_reference_lengths(bboxes, image_shape, input_count)
        if not reference_lengths:
            return segments
        average = sum(reference_lengths) / len(reference_lengths)
        retained = [seg for seg, length in zip(segments, lengths)
                    if length > 0 and abs(length - average) <= factor * average]
        return retained or segments

    @staticmethod
    def select_segments(sorted_segs, start, count):
        if not sorted_segs:
            return []
        if count == 0:
            # Keep one candidate when the index is out of range, so inputs never select an empty list.
            return sorted_segs[start:] or [sorted_segs[start % len(sorted_segs)]]
        return [sorted_segs[(start + i) % len(sorted_segs)]
                for i in range(min(count, len(sorted_segs)))]

    def filter_masks(self, masks, priority_rule, direction, start_index, filter_count, group_threshold, merge_masks, discard_factor=0.0):
        batch = self.mask_batch(masks)
        h, w = batch.shape[-2:]
        empty_segs = ((h, w), [])
        # A single mask passes through as-is, ignoring index, count and merge settings.
        if batch.shape[0] == 1:
            return (empty_segs, masks)

        segments = []
        for mask in batch:
            active = (mask > 0.1).to(device='cpu', dtype=torch.uint8).numpy()
            count, _, stats, _ = cv2.connectedComponentsWithStats(active, connectivity=8)
            bbox, area = (0, 0, 0, 0), 0
            if count > 1:
                component = stats[1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])]
                x, y, width, height, area = map(int, component)
                bbox = (x, y, x + width, y + height)
            # Only the largest connected region drives sort features; output keeps the original full mask.
            segments.append(SimpleNamespace(cropped_mask=mask, bbox=bbox, sort_area=area,
                                            crop_region=(0, 0, w, h)))
        segments = self.discard_by_size(segments, (h, w), discard_factor)
        if len(segments) <= 1:
            selected = segments
        else:
            sorted_segs = self.sort_segments(segments, priority_rule, direction, group_threshold)
            selected = self.select_segments(sorted_segs, start_index, filter_count)
        if not selected:
            return (empty_segs, batch.new_zeros((1, h, w)))
        result = torch.stack([seg.cropped_mask for seg in selected])
        if merge_masks:
            result = result.amax(dim=0, keepdim=True)
        return (empty_segs, result)

    def filter_segments(self, Seg=None, priority_rule: str = "area", direction: str = "forward",
                        start_index: int = 0, filter_count: int = 1, group_threshold: int = 50,
                        masks=None, merge_masks: bool = True, discard_factor: float = 0.0) -> Tuple[tuple, torch.Tensor]:
        if Seg is None and masks is not None:
            return self.filter_masks(masks, priority_rule, direction, start_index, filter_count, group_threshold, merge_masks, discard_factor)

        if isinstance(Seg, tuple) and len(Seg) == 2:
            image_shape, segs_list = Seg
        else:
            image_shape = (0, 0)
            segs_list = Seg if isinstance(Seg, list) else []
        if not segs_list:
            h, w = image_shape if image_shape != (0, 0) else (512, 512)
            empty_mask = torch.zeros((h, w), dtype=torch.float32)
            return ((image_shape, []), empty_mask if merge_masks else empty_mask.unsqueeze(0))

        segs_list = self.discard_by_size(segs_list, image_shape, discard_factor)
        if len(segs_list) <= 1:
            selected_segs = segs_list
        else:
            sorted_segs = self.sort_segments(segs_list, priority_rule, direction, group_threshold)
            selected_segs = self.select_segments(sorted_segs, start_index, filter_count)
        crop_regions = [seg.crop_region for seg in selected_segs]
        mask = self.create_full_mask(image_shape, selected_segs, crop_regions, merge_masks)
        return ((image_shape, selected_segs), mask)

# Node registration mapping
NODE_CLASS_MAPPINGS = {
    "孤海Seg次序过滤": GoohaiSegOrderFilter
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "孤海Seg次序过滤": "Goohai - Seg Order Filter"
}
