import torch
import numpy as np
import cv2
from comfy.model_management import get_torch_device
import copy

class MaskCornerFixer:
    def __init__(self):
        self.device = get_torch_device()

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "mask": ("MASK",),
                "trim_percent": ("FLOAT", {"default": 0.15, "min": 0.01, "max": 0.4, "step": 0.01}),
            }
        }
    
    RETURN_TYPES = ("MASK",)
    FUNCTION = "fix_mask_corners"
    CATEGORY = "💧 Goohai Toolbox/Mask"
    DESCRIPTION = "Round mask corners, keep four edges unchanged and restore corners"

    def fix_mask_corners(self, mask, trim_percent=0.15):
        # Ensure only the first image in the batch is processed
        mask_np = mask.cpu().numpy()
        if len(mask_np.shape) == 3:
            mask_np = mask_np[0]
        
        # Binarization processing
        _, binary = cv2.threshold((mask_np * 255).astype(np.uint8), 128, 255, cv2.THRESH_BINARY)
        
        # Find largest contour
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        largest_contour = max(contours, key=cv2.contourArea)
        
        # Get convex hull
        convex_hull = cv2.convexHull(largest_contour)
        
        # Polygon approximation to get approximate quadrilateral
        epsilon = 0.01 * cv2.arcLength(convex_hull, True)
        approx = cv2.approxPolyDP(convex_hull, epsilon, True)
        
        # Ensure there are four vertices
        if len(approx) != 4:
            # If no exact four points, try approximation with different precisions
            epsilon_values = [0.005, 0.01, 0.02, 0.03, 0.05]
            for e in epsilon_values:
                approx = cv2.approxPolyDP(convex_hull, e * cv2.arcLength(convex_hull, True), True)
                if len(approx) == 4:
                    break
            if len(approx) != 4:
                # Still not four points, use original convex hull vertices
                approx = convex_hull
                
        # Get contour points
        contour_points = largest_contour.reshape(-1, 2)
        
        # If approx length exceeds 4, take the first 4 points
        approx_points = approx.reshape(-1, 2)[:4]
        
        # Sort vertices (clockwise or counter-clockwise)
        approx_points = self.sort_vertices(approx_points)
        
        # Split contour into four segments
        segments = self.split_contour_at_vertices(contour_points, approx_points)
        
        # Initialize line list
        lines = []
        
        # Process each line segment
        for segment in segments:
            # Trim endpoints (remove rounded corner parts)
            n_points = len(segment)
            if n_points < 5:  # If too few points, use all
                selected_points = segment
            else:
                trim = max(1, int(n_points * trim_percent))  # At least trim 1 point
                selected_points = segment[trim:-trim]
            
            # Add an extra dimension to points to fit the input format of fitLine
            segment_points = selected_points.reshape(-1, 1, 2).astype(np.float32)
            
            # Fit line using RANSAC
            line = cv2.fitLine(segment_points, cv2.DIST_L2, 0, 0.01, 0.01)
            lines.append(line)
        
        # Calculate four intersection points of four lines
        intersection_points = []
        for i in range(len(lines)):
            line1 = lines[i]
            line2 = lines[(i + 1) % len(lines)]
            p = self.line_intersection(line1, line2)
            intersection_points.append(p)
        
        # Create new quadrilateral
        polygon_points = np.array(intersection_points, dtype=np.int32).reshape(-1, 1, 2)
        
        # Create new mask
        fixed_mask = np.zeros_like(binary)
        cv2.fillPoly(fixed_mask, [polygon_points], 255)
        
        # Back to tensor
        fixed_mask_tensor = torch.from_numpy(fixed_mask.astype(np.float32) / 255.0).unsqueeze(0)
        return (fixed_mask_tensor,)

    def sort_vertices(self, points):
        """Sort vertices (clockwise or counter-clockwise)"""
        # Calculate center point
        center = np.mean(points, axis=0)
        
        # Calculate the polar angle of each point relative to the center
        diff = points - center
        angles = np.arctan2(diff[:, 1], diff[:, 0])
        
        # Sort by angle
        sorted_indices = np.argsort(angles)
        sorted_points = points[sorted_indices]
        
        return sorted_points
    
    def split_contour_at_vertices(self, contour_points, approx_points):
        """Split contour into four segments at approximate vertices"""
        # Find index of each vertex in the contour
        indices = []
        for point in approx_points:
            # Find nearest contour point
            distances = np.linalg.norm(contour_points - point, axis=1)
            closest_index = np.argmin(distances)
            indices.append(closest_index)
        
        # Sort indices
        indices = sorted(indices)
        
        # Split contour
        segments = []
        n_points = len(contour_points)
        
        for i in range(4):
            start_idx = indices[i]
            end_idx = indices[(i + 1) % 4]
            
            if i < 3:
                if end_idx > start_idx:
                    segment = contour_points[start_idx:end_idx + 1]
                else:
                    segment = np.concatenate((contour_points[start_idx:], contour_points[:end_idx + 1]))
            else:  # Last segment (from last vertex to first vertex)
                segment = np.concatenate((contour_points[start_idx:], contour_points[:end_idx + 1]))
            
            segments.append(segment)
        
        return segments
    
    def line_intersection(self, line1, line2):
        """Calculate Intersection of Two Lines (Using fitLine Format)"""
        # Extract line parameters: vx, vy, x0, y0
        vx1, vy1, x1, y1 = line1[0], line1[1], line1[2], line1[3]
        vx2, vy2, x2, y2 = line2[0], line2[1], line2[2], line2[3]
        
        # Calculate intersection points
        d = vx1 * vy2 - vy1 * vx2
        if abs(d) < 1e-10:  # Handle parallel lines
            return (0, 0)
        
        t = ((x2 - x1) * vy2 - (y2 - y1) * vx2) / d
        x = x1 + t * vx1
        y = y1 + t * vy1
        
        return (int(x), int(y))

# Register node
NODE_CLASS_MAPPINGS = {
    "MaskCornerFixer": MaskCornerFixer
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "MaskCornerFixer": "Goohai - Remove Mask Rounded Corners"
}
