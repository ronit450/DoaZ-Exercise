"""
Drawing Diff Engine - Compares two extraction JSONs
Finds: Added, Removed, Modified, Moved entities
"""

import json
import numpy as np
from typing import Dict, List, Tuple, Optional
from pathlib import Path
from difflib import SequenceMatcher
import time


class DrawingDiffer:
    def __init__(self, 
                 text_similarity_threshold: float = 0.75,
                 spatial_threshold_px: int = 100,
                 moved_distance_threshold_px: int = 50):
        """
        Initialize the differ with matching thresholds
        
        Args:
            text_similarity_threshold: Minimum similarity to consider text match (0-1)
            spatial_threshold_px: Maximum distance for spatial matching
            moved_distance_threshold_px: Minimum distance to consider entity "moved"
        """
        self.text_threshold = text_similarity_threshold
        self.spatial_threshold = spatial_threshold_px
        self.moved_threshold = moved_distance_threshold_px
    
    def text_similarity(self, text1: str, text2: str) -> float:
        """Calculate text similarity using sequence matching"""
        return SequenceMatcher(None, text1.lower(), text2.lower()).ratio()
    
    def numeric_similarity(self, val1: Optional[float], val2: Optional[float]) -> float:
        """Calculate similarity based on numeric values"""
        if val1 is None or val2 is None:
            return 0.0
        
        if val1 == 0 and val2 == 0:
            return 1.0
        
        if val1 == 0 or val2 == 0:
            return 0.0
        
        # Calculate percentage difference
        diff = abs(val1 - val2) / max(abs(val1), abs(val2))
        return max(0.0, 1.0 - diff)
    
    def bbox_iou(self, bbox1: List[int], bbox2: List[int]) -> float:
        """Calculate Intersection over Union for bounding boxes"""
        x1_1, y1_1, w1, h1 = bbox1
        x2_1, y2_1 = x1_1 + w1, y1_1 + h1
        
        x1_2, y1_2, w2, h2 = bbox2
        x2_2, y2_2 = x1_2 + w2, y1_2 + h2
        
        # Calculate intersection
        x1_i = max(x1_1, x1_2)
        y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2)
        y2_i = min(y2_1, y2_2)
        
        if x2_i < x1_i or y2_i < y1_i:
            return 0.0
        
        intersection = (x2_i - x1_i) * (y2_i - y1_i)
        
        # Calculate union
        area1 = w1 * h1
        area2 = w2 * h2
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0.0
    
    def bbox_center_distance(self, bbox1: List[int], bbox2: List[int]) -> float:
        """Calculate Euclidean distance between bbox centers"""
        cx1 = bbox1[0] + bbox1[2] / 2
        cy1 = bbox1[1] + bbox1[3] / 2
        
        cx2 = bbox2[0] + bbox2[2] / 2
        cy2 = bbox2[1] + bbox2[3] / 2
        
        return np.sqrt((cx1 - cx2)**2 + (cy1 - cy2)**2)
    
    def calculate_similarity(self, entity1: Dict, entity2: Dict) -> float:
        """
        Calculate overall similarity between two entities
        Combines text similarity, numeric similarity, and spatial proximity
        """
        # Text similarity (weight: 0.5)
        text_sim = self.text_similarity(entity1['text'], entity2['text'])
        
        # Numeric similarity (weight: 0.3)
        num_sim = self.numeric_similarity(
            entity1.get('numeric_value'),
            entity2.get('numeric_value')
        )
        
        # Spatial proximity (weight: 0.2)
        # Convert distance to similarity (closer = more similar)
        distance = self.bbox_center_distance(entity1['bbox_px'], entity2['bbox_px'])
        spatial_sim = max(0.0, 1.0 - (distance / self.spatial_threshold))
        
        # Weighted combination
        total_similarity = (
            0.5 * text_sim +
            0.3 * num_sim +
            0.2 * spatial_sim
        )
        
        return total_similarity
    
    def find_best_match(self, entity: Dict, candidates: List[Dict], used_indices: set) -> Tuple[Optional[int], float]:
        """
        Find the best matching entity from candidates
        Returns: (index, similarity_score) or (None, 0.0)
        """
        best_idx = None
        best_similarity = 0.0
        
        for idx, candidate in enumerate(candidates):
            if idx in used_indices:
                continue
            
            similarity = self.calculate_similarity(entity, candidate)
            
            # Must meet minimum threshold
            if similarity >= self.text_threshold and similarity > best_similarity:
                best_similarity = similarity
                best_idx = idx
        
        return best_idx, best_similarity
    
    def classify_change(self, entity_before: Dict, entity_after: Dict, similarity: float) -> str:
        """
        Classify the type of change between two matched entities
        Returns: 'modified', 'moved', or 'unchanged'
        """
        # Calculate center distance
        distance = self.bbox_center_distance(
            entity_before['bbox_px'],
            entity_after['bbox_px']
        )
        
        # Check if text changed significantly
        text_sim = self.text_similarity(entity_before['text'], entity_after['text'])
        
        # Check if numeric value changed
        num_before = entity_before.get('numeric_value')
        num_after = entity_after.get('numeric_value')
        value_changed = num_before != num_after
        
        # Decision logic
        if distance > self.moved_threshold:
            # Moved: similar text but different location
            if text_sim > 0.85:
                return 'moved'
            else:
                return 'modified'  # Both text and location changed
        else:
            # Same location
            if text_sim < 0.85 or value_changed:
                return 'modified'
            else:
                return 'unchanged'
    
    def compare(self, json_a: Dict, json_b: Dict) -> Dict:
        """
        Main comparison function
        
        Args:
            json_a: Base drawing extraction JSON
            json_b: Revised drawing extraction JSON
        
        Returns:
            Diff JSON with all changes
        """
        start_time = time.time()
        
        print(f"\n{'='*60}")
        print(f"Starting diff comparison")
        print(f"{'='*60}\n")
        
        entities_a = json_a.get('entities', [])
        entities_b = json_b.get('entities', [])
        
        print(f"✓ Drawing A: {len(entities_a)} entities")
        print(f"✓ Drawing B: {len(entities_b)} entities")
        
        changes = []
        used_b_indices = set()
        matched_a_indices = set()
        
        change_id = 1
        
        # Step 1: Match entities from A to B
        print(f"\n✓ Matching entities...")
        for idx_a, entity_a in enumerate(entities_a):
            idx_b, similarity = self.find_best_match(entity_a, entities_b, used_b_indices)
            
            if idx_b is not None:
                # Found a match
                entity_b = entities_b[idx_b]
                used_b_indices.add(idx_b)
                matched_a_indices.add(idx_a)
                
                # Classify the change
                change_type = self.classify_change(entity_a, entity_b, similarity)
                
                if change_type != 'unchanged':
                    change = {
                        "change_id": f"chg_{change_id:04d}",
                        "type": change_type,
                        "entity_ref_before": entity_a['id'],
                        "entity_ref_after": entity_b['id'],
                        "before": {
                            "text": entity_a['text'],
                            "numeric_value": entity_a.get('numeric_value'),
                            "unit": entity_a.get('unit'),
                            "bbox_px": entity_a['bbox_px']
                        },
                        "after": {
                            "text": entity_b['text'],
                            "numeric_value": entity_b.get('numeric_value'),
                            "unit": entity_b.get('unit'),
                            "bbox_px": entity_b['bbox_px']
                        },
                        "similarity": round(similarity, 3)
                    }
                    changes.append(change)
                    change_id += 1
        
        # Step 2: Find removed entities (in A but not matched to B)
        print(f"✓ Finding removed entities...")
        for idx_a, entity_a in enumerate(entities_a):
            if idx_a not in matched_a_indices:
                change = {
                    "change_id": f"chg_{change_id:04d}",
                    "type": "removed",
                    "entity_ref_before": entity_a['id'],
                    "entity_ref_after": None,
                    "before": {
                        "text": entity_a['text'],
                        "numeric_value": entity_a.get('numeric_value'),
                        "unit": entity_a.get('unit'),
                        "bbox_px": entity_a['bbox_px']
                    },
                    "after": None,
                    "similarity": 0.0
                }
                changes.append(change)
                change_id += 1
        
        # Step 3: Find added entities (in B but not matched from A)
        print(f"✓ Finding added entities...")
        for idx_b, entity_b in enumerate(entities_b):
            if idx_b not in used_b_indices:
                change = {
                    "change_id": f"chg_{change_id:04d}",
                    "type": "added",
                    "entity_ref_before": None,
                    "entity_ref_after": entity_b['id'],
                    "before": None,
                    "after": {
                        "text": entity_b['text'],
                        "numeric_value": entity_b.get('numeric_value'),
                        "unit": entity_b.get('unit'),
                        "bbox_px": entity_b['bbox_px']
                    },
                    "similarity": 0.0
                }
                changes.append(change)
                change_id += 1
        
        # Calculate summary
        summary = {
            "added": sum(1 for c in changes if c['type'] == 'added'),
            "removed": sum(1 for c in changes if c['type'] == 'removed'),
            "modified": sum(1 for c in changes if c['type'] == 'modified'),
            "moved": sum(1 for c in changes if c['type'] == 'moved'),
        }
        
        # Build result
        diff_time = (time.time() - start_time) * 1000
        
        result = {
            "base_drawing_id": json_a.get('drawing_id', 'unknown'),
            "revised_drawing_id": json_b.get('drawing_id', 'unknown'),
            "changes": changes,
            "summary": summary,
            "meta": {
                "comparison_time_ms": round(diff_time, 2),
                "thresholds": {
                    "text_similarity": self.text_threshold,
                    "spatial_px": self.spatial_threshold,
                    "moved_distance_px": self.moved_threshold
                }
            }
        }
        
        print(f"\n{'='*60}")
        print(f"✓ Diff complete!")
        print(f"  - Total changes: {len(changes)}")
        print(f"  - Added: {summary['added']}")
        print(f"  - Removed: {summary['removed']}")
        print(f"  - Modified: {summary['modified']}")
        print(f"  - Moved: {summary['moved']}")
        print(f"  - Time: {diff_time:.0f}ms")
        print(f"{'='*60}\n")
        
        return result


def main():
    """Example usage"""
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python differ.py <extraction_A.json> <extraction_B.json>")
        sys.exit(1)
    
    file_a = sys.argv[1]
    file_b = sys.argv[2]
    
    # Load extraction JSONs
    with open(file_a, 'r', encoding='utf-8') as f:
        json_a = json.load(f)
    
    with open(file_b, 'r', encoding='utf-8') as f:
        json_b = json.load(f)
    
    # Create differ
    differ = DrawingDiffer(
        text_similarity_threshold=0.75,
        spatial_threshold_px=100,
        moved_distance_threshold_px=50
    )
    
    # Compare
    diff_result = differ.compare(json_a, json_b)
    
    # Save diff JSON
    output_file = f"diff_{Path(file_a).stem}_vs_{Path(file_b).stem}.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(diff_result, f, indent=2, ensure_ascii=False)
    
    print(f"✓ Saved diff to: {output_file}")
    
    # Print sample changes
    print("\n" + "="*60)
    print("SAMPLE CHANGES (first 10)")
    print("="*60 + "\n")
    
    for change in diff_result['changes'][:10]:
        print(f"[{change['type'].upper()}] {change['change_id']}")
        
        if change['type'] == 'added':
            print(f"  ➕ New: {change['after']['text']}")
        
        elif change['type'] == 'removed':
            print(f"  ➖ Deleted: {change['before']['text']}")
        
        elif change['type'] == 'modified':
            print(f"  🔄 Before: {change['before']['text']}")
            print(f"     After:  {change['after']['text']}")
            print(f"     Similarity: {change['similarity']:.2f}")
        
        elif change['type'] == 'moved':
            print(f"  📍 Text: {change['before']['text']}")
            before_center = (
                change['before']['bbox_px'][0] + change['before']['bbox_px'][2]//2,
                change['before']['bbox_px'][1] + change['before']['bbox_px'][3]//2
            )
            after_center = (
                change['after']['bbox_px'][0] + change['after']['bbox_px'][2]//2,
                change['after']['bbox_px'][1] + change['after']['bbox_px'][3]//2
            )
            print(f"     From: ({before_center[0]}, {before_center[1]})")
            print(f"     To:   ({after_center[0]}, {after_center[1]})")
        
        print()


if __name__ == "__main__":
    main()