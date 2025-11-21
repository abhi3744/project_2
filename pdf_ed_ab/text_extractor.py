"""
Extract text from PDF regions based on bounding boxes
"""
import fitz
import numpy as np


class TextExtractor:
    """Extract text from PDF pages with position information"""
    
    def __init__(self):
        pass
    
    def extract_text_from_region(self, page, bbox):
        """
        Extract text from a specific region of a PDF page
        
        Args:
            page: fitz.Page object
            bbox: [x1, y1, x2, y2] bounding box
            
        Returns:
            dict with text and formatting info
        """
        x1, y1, x2, y2 = bbox
        rect = fitz.Rect(x1, y1, x2, y2)
        
        # Extract text with position info
        text_dict = page.get_text("dict", clip=rect)
        
        # Collect all text in the region with detailed formatting
        text_blocks = []
        all_spans = []
        font_info = {
            'size': 12,
            'font': 'helv',
            'color': (0, 0, 0),
            'line_height': 1.2
        }
        
        for block in text_dict.get("blocks", []):
            if block.get("type") == 0:  # Text block
                for line in block.get("lines", []):
                    line_text = ""
                    line_spans = []
                    
                    for span in line.get("spans", []):
                        span_text = span.get("text", "")
                        line_text += span_text
                        
                        # Store span details
                        span_info = {
                            'text': span_text,
                            'size': span.get("size", 12),
                            'font': span.get("font", "helv"),
                            'color': span.get("color", 0),
                            'flags': span.get("flags", 0),  # bold, italic flags
                            'origin': span.get("origin", (0, 0))
                        }
                        line_spans.append(span_info)
                        all_spans.append(span_info)
                        
                        # Use first span's font info as base
                        if len(all_spans) == 1:
                            font_info['size'] = span.get("size", 12)
                            font_info['font'] = span.get("font", "helv")
                            color_int = span.get("color", 0)
                            r = (color_int >> 16) & 0xFF
                            g = (color_int >> 8) & 0xFF
                            b = color_int & 0xFF
                            font_info['color'] = (r, g, b)
                    
                    if line_text.strip():
                        text_blocks.append(line_text)
        
        full_text = "\n".join(text_blocks)
        
        # If no text found, try simple extraction
        if not full_text.strip():
            full_text = page.get_text("text", clip=rect).strip()
        
        # Calculate average font size for better rendering
        if all_spans:
            avg_size = sum(s['size'] for s in all_spans) / len(all_spans)
            font_info['size'] = avg_size
        
        return {
            'text': full_text,
            'font_size': font_info['size'],
            'font_name': font_info['font'],
            'color': font_info['color'],
            'bbox': bbox,
            'spans': all_spans  # Keep detailed span info
        }
    
    def extract_all_regions(self, page, detections):
        """
        Extract text from all detected regions
        
        Args:
            page: fitz.Page object
            detections: List of detection dicts with 'bbox' key
            
        Returns:
            List of extracted text info
        """
        results = []
        
        for i, det in enumerate(detections):
            text_info = self.extract_text_from_region(page, det['bbox'])
            text_info['region_id'] = f"region_{i}"
            text_info['class_name'] = det['class_name']
            text_info['confidence'] = det['confidence']
            results.append(text_info)
        
        return results
