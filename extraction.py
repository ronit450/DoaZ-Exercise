"""
Improved Drawing Extraction Script with Noise Filtering
Accepts: PDF, PNG, JPG
Output: JSON with dimensions and annotations
"""

import cv2
import numpy as np
import pytesseract
import re
import json
from pathlib import Path
from pdf2image import convert_from_path
from PIL import Image
import time
from typing import List, Dict, Optional, Tuple

# Windows: Set Tesseract path
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

class DrawingExtractor:
    def __init__(self):
        # Try PSM 11 for sparse text (better for drawings)
        self.tesseract_config = r'--oem 3 --psm 11'
        
        # Common engineering symbols
        self.symbol_map = {
            'ø': 'Ø', 'Φ': 'Ø', 'φ': 'Ø',
            '©': 'Ø',  # Sometimes misread
        }
        
        # Dimension patterns (regex)
        self.dimension_patterns = [
            (r'Ø\s*(\d+\.?\d*)\s*(mm|in)?', 'diameter'),  # Ø150, Ø150mm
            (r'(\d+\.?\d*)\s*[xX×]\s*(\d+\.?\d*)\s*(mm|in)?', 'rectangle'),  # 100x50
            (r'R\s*(\d+\.?\d*)\s*(mm|in)?', 'radius'),  # R50
            (r'(\d+\.?\d*)\s*°', 'angle'),  # 45°
            (r'±\s*(\d+\.?\d*)', 'tolerance'),  # ±0.5
            (r'(\d+\.?\d*)\s*(mm|in)(?!\w)', 'linear'),  # 150mm
        ]
        
        # Title block patterns
        self.title_patterns = {
            'drawing_no': r'(?:DWG|DRAWING|DRG)\s*(?:NO|NUMBER|#)[\.:]*\s*([A-Z0-9\-]+)',
            'scale': r'SCALE\s*[:=]?\s*(\d+[:/]\d+)',
            'revision': r'REV(?:ISION)?[\.:]*\s*([A-Z0-9]+)',
            'sheet': r'SH(?:EE)?T\s*(?:NO)?[\.:]*\s*(\d+[/]\d+)',
            'tag_number': r'TAG\s*(?:NO)?[\.:]*\s*([A-Z0-9\-]+)',
        }
        
        # Noise filters
        self.noise_chars = set(['|', '-', '=', '_', '/', '\\', ':', ';', '.', ',', '"', "'"])
    
    def load_image(self, file_path: str) -> Tuple[np.ndarray, Dict]:
        """Load image from PNG/JPG/PDF"""
        path = Path(file_path)
        
        if path.suffix.lower() == '.pdf':
            # Convert first page of PDF to image at higher DPI
            images = convert_from_path(file_path, dpi=300, first_page=1, last_page=1)
            img = cv2.cvtColor(np.array(images[0]), cv2.COLOR_RGB2BGR)
            print(f"✓ Loaded PDF (converted to image): {img.shape}")
        else:
            img = cv2.imread(file_path)
            if img is None:
                raise ValueError(f"Could not load image: {file_path}")
            print(f"✓ Loaded image: {img.shape}")
        
        metadata = {
            "width": img.shape[1],
            "height": img.shape[0],
            "source": str(path)
        }
        
        return img, metadata
    
    def preprocess_image(self, img: np.ndarray) -> np.ndarray:
        """Preprocess image for better OCR"""
        # Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Increase contrast
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        enhanced = clahe.apply(gray)
        
        # Denoise slightly
        denoised = cv2.fastNlMeansDenoising(enhanced, None, h=10)
        
        # Binary threshold
        _, thresh = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Invert if text is white on black
        if np.mean(thresh) < 127:
            thresh = cv2.bitwise_not(thresh)
        
        print(f"✓ Preprocessed image")
        return thresh
    
    def extract_title_block(self, img: np.ndarray, original_img: np.ndarray) -> Dict:
        """Extract metadata from title block (usually bottom-right)"""
        print("✓ Extracting title block metadata...")
        
        h, w = img.shape[:2]
        
        # Title block is usually in bottom 15% and right 40% of drawing
        title_region = img[int(h*0.85):h, int(w*0.6):w]
        
        # Run OCR with higher confidence threshold for title block
        config = r'--oem 3 --psm 6'
        text = pytesseract.image_to_string(title_region, config=config)
        
        metadata = {}
        
        # Try to extract each pattern
        for key, pattern in self.title_patterns.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                metadata[key] = match.group(1)
                print(f"  - Found {key}: {match.group(1)}")
        
        return metadata
    
    def is_noise(self, text: str, confidence: float) -> bool:
        """Check if text is likely noise"""
        # Remove whitespace for checking
        clean = text.strip()
        
        # Empty or single char with low confidence
        if len(clean) <= 1 and confidence < 0.6:
            return True
        
        # Only noise characters
        if len(clean) <= 2 and all(c in self.noise_chars for c in clean):
            return True
        
        # Very low confidence and short
        if len(clean) <= 3 and confidence < 0.5:
            return True
        
        # Single repeated character
        if len(clean) <= 3 and len(set(clean)) == 1:
            return True
        
        return False
    
    def run_full_ocr(self, img: np.ndarray) -> List[Dict]:
        """Run OCR on entire image and get bounding boxes"""
        print("✓ Running full page OCR...")
        
        # Get detailed OCR data
        data = pytesseract.image_to_data(img, config=self.tesseract_config, output_type=pytesseract.Output.DICT)
        
        # Group words into text blocks
        text_blocks = []
        n_boxes = len(data['text'])
        
        for i in range(n_boxes):
            text = data['text'][i].strip()
            conf = int(data['conf'][i])
            
            # Filter out empty
            if not text or conf < 0:
                continue
            
            confidence = conf / 100.0
            
            # Filter noise
            if self.is_noise(text, confidence):
                continue
            
            x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
            
            text_blocks.append({
                'text': text,
                'bbox': (x, y, w, h),
                'confidence': confidence
            })
        
        print(f"✓ Found {len(text_blocks)} valid text blocks (after filtering)")
        return text_blocks
    
    def merge_nearby_blocks(self, blocks: List[Dict], distance_threshold: int = 100) -> List[Dict]:
        """Merge text blocks that are close together"""
        if not blocks:
            return []
        
        # Sort by vertical position, then horizontal
        blocks = sorted(blocks, key=lambda b: (b['bbox'][1], b['bbox'][0]))
        
        merged = []
        current_group = [blocks[0]]
        
        for block in blocks[1:]:
            last = current_group[-1]
            
            # Check if blocks are on roughly the same line and close horizontally
            y_diff = abs(block['bbox'][1] - last['bbox'][1])
            x_diff = block['bbox'][0] - (last['bbox'][0] + last['bbox'][2])
            
            # More lenient merging for engineering drawings
            if y_diff < 30 and 0 < x_diff < distance_threshold:
                # Merge
                current_group.append(block)
            else:
                # Finalize current group
                if current_group:
                    merged_block = self._merge_group(current_group)
                    # Only add if not noise after merging
                    if not self.is_noise(merged_block['text'], merged_block['confidence']):
                        merged.append(merged_block)
                current_group = [block]
        
        # Don't forget last group
        if current_group:
            merged_block = self._merge_group(current_group)
            if not self.is_noise(merged_block['text'], merged_block['confidence']):
                merged.append(merged_block)
        
        print(f"✓ Merged to {len(merged)} entities")
        return merged
    
    def _merge_group(self, group: List[Dict]) -> Dict:
        """Merge a group of blocks into one entity"""
        # Combine text
        text = ' '.join(b['text'] for b in group)
        
        # Calculate bounding box that encompasses all
        x_min = min(b['bbox'][0] for b in group)
        y_min = min(b['bbox'][1] for b in group)
        x_max = max(b['bbox'][0] + b['bbox'][2] for b in group)
        y_max = max(b['bbox'][1] + b['bbox'][3] for b in group)
        
        # Average confidence
        avg_conf = np.mean([b['confidence'] for b in group])
        
        return {
            'text': text,
            'bbox': (x_min, y_min, x_max - x_min, y_max - y_min),
            'confidence': avg_conf
        }
    
    def normalize_text(self, text: str) -> str:
        """Normalize symbols and whitespace"""
        # Replace symbol variants
        for old, new in self.symbol_map.items():
            text = text.replace(old, new)
        
        # Normalize whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    def extract_scale(self, text: str) -> Optional[str]:
        """Try to extract scale notation"""
        match = re.search(r'(?:SCALE|Scale|scale)[:\s]*(\d+[:/]\d+)', text, re.IGNORECASE)
        if match:
            return match.group(1)
        return None
    
    def parse_entity(self, text: str, bbox: Tuple[int, int, int, int], confidence: float) -> Dict:
        """Parse text into structured entity"""
        text = self.normalize_text(text)
        
        entity = {
            "text": text,
            "bbox_px": list(bbox),
            "numeric_value": None,
            "unit": None,
            "tolerance": None,
            "type": "annotation",
            "confidence": round(confidence, 2)
        }
        
        # Try to match dimension patterns
        for pattern, dim_type in self.dimension_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                entity["type"] = "dimension"
                groups = match.groups()
                
                try:
                    if dim_type == 'diameter':
                        entity["numeric_value"] = float(groups[0])
                        entity["unit"] = groups[1] if len(groups) > 1 and groups[1] else "mm"
                    
                    elif dim_type == 'rectangle':
                        entity["numeric_value"] = float(groups[0])
                        entity["unit"] = groups[2] if len(groups) > 2 and groups[2] else "mm"
                        entity["text"] = f"{groups[0]}×{groups[1]}"
                    
                    elif dim_type == 'radius':
                        entity["numeric_value"] = float(groups[0])
                        entity["unit"] = groups[1] if len(groups) > 1 and groups[1] else "mm"
                    
                    elif dim_type == 'angle':
                        entity["numeric_value"] = float(groups[0])
                        entity["unit"] = "degrees"
                    
                    elif dim_type == 'tolerance':
                        entity["tolerance"] = f"±{groups[0]}"
                        entity["numeric_value"] = float(groups[0])
                    
                    elif dim_type == 'linear':
                        entity["numeric_value"] = float(groups[0])
                        entity["unit"] = groups[1] if len(groups) > 1 and groups[1] else None
                
                except (ValueError, IndexError):
                    pass
                
                break
        
        return entity
    
    def extract(self, file_path: str) -> Dict:
        """Main extraction pipeline"""
        start_time = time.time()
        
        print(f"\n{'='*60}")
        print(f"Starting extraction: {file_path}")
        print(f"{'='*60}\n")
        
        # 1. Load image
        img, metadata = self.load_image(file_path)
        
        # 2. Preprocess
        preprocessed = self.preprocess_image(img)
        
        # 3. Extract title block metadata
        title_block = self.extract_title_block(preprocessed, img)
        
        # 4. Run full page OCR
        text_blocks = self.run_full_ocr(preprocessed)
        
        # 5. Merge nearby blocks
        merged_blocks = self.merge_nearby_blocks(text_blocks)
        
        # 6. Parse entities
        entities = []
        scale_note = title_block.get('scale', None)
        
        for idx, block in enumerate(merged_blocks):
            entity = self.parse_entity(block['text'], block['bbox'], block['confidence'])
            entity["id"] = f"ent_{idx+1:04d}"
            entities.append(entity)
            
            # Try to extract scale if not found in title block
            if not scale_note:
                scale_note = self.extract_scale(block['text'])
        
        # 7. Build output JSON
        extraction_time = (time.time() - start_time) * 1000  # ms
        
        result = {
            "drawing_id": title_block.get('drawing_no', Path(file_path).stem),
            "page": 1,
            "image_size_px": {
                "width": metadata["width"],
                "height": metadata["height"]
            },
            "scale_note": scale_note,
            "title_block": title_block,  # Include all title block metadata
            "entities": entities,
            "meta": {
                "extraction_time_ms": round(extraction_time, 2),
                "engine_versions": {
                    "ocr": str(pytesseract.get_tesseract_version()),
                    "detector": f"opencv-{cv2.__version__}"
                }
            }
        }
        
        print(f"\n{'='*60}")
        print(f"✓ Extraction complete!")
        print(f"  - Title Block:")
        for key, val in title_block.items():
            print(f"    • {key}: {val}")
        print(f"  - Entities found: {len(entities)}")
        print(f"  - Dimensions: {sum(1 for e in entities if e['type'] == 'dimension')}")
        print(f"  - Annotations: {sum(1 for e in entities if e['type'] == 'annotation')}")
        print(f"  - Time: {extraction_time:.0f}ms")
        print(f"{'='*60}\n")
        
        return result


def main():
    """Example usage"""
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python extract.py <drawing_file.pdf|png|jpg>")
        sys.exit(1)
    
    file_path = sys.argv[1]
    
    # Create extractor
    extractor = DrawingExtractor()
    
    # Extract
    result = extractor.extract(file_path)
    
    # Save to JSON
    output_file = Path(file_path).stem + "_extraction.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    
    print(f"✓ Saved to: {output_file}")
    
    # Print key findings
    print("\n" + "="*60)
    print("KEY FINDINGS")
    print("="*60)
    
    # Drawing info
    if result.get('title_block'):
        print("\n📋 DRAWING INFO:")
        for key, val in result['title_block'].items():
            print(f"   {key.replace('_', ' ').title()}: {val}")
    
    # Dimensions
    dimensions = [e for e in result['entities'] if e['type'] == 'dimension']
    if dimensions:
        print(f"\n📏 DIMENSIONS ({len(dimensions)} found):")
        for dim in dimensions[:15]:  # Show first 15
            val = f"{dim['numeric_value']}{dim['unit']}" if dim['numeric_value'] and dim['unit'] else dim['text']
            print(f"   • {val} (conf: {dim['confidence']:.2f})")
    
    # Key annotations (high confidence, longer text)
    annotations = [e for e in result['entities'] 
                   if e['type'] == 'annotation' 
                   and e['confidence'] > 0.8 
                   and len(e['text']) > 5]
    if annotations:
        print(f"\n📝 KEY ANNOTATIONS ({len(annotations)} found):")
        for ann in sorted(annotations, key=lambda x: -x['confidence'])[:15]:
            print(f"   • {ann['text'][:50]} (conf: {ann['confidence']:.2f})")


if __name__ == "__main__":
    main()