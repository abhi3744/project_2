"""
Text Hit-Testing Module
Maps mouse coordinates to PDF text characters with bounding boxes
"""
import fitz  # PyMuPDF


class TextHitTester:
    """Handles text extraction and coordinate mapping"""
    
    def __init__(self, zoom=1.0):
        """
        Initialize hit tester
        
        Args:
            zoom: Zoom factor for coordinate transformation
        """
        self.zoom = zoom
        self.text_blocks = []
        self.characters = []
        
    def extract_text_with_positions(self, page):
        """
        Extract all text from page with bounding boxes
        
        Args:
            page: PyMuPDF page object
            
        Returns:
            List of character dictionaries with bbox, char, font info
        """
        self.characters = []
        self.text_blocks = []
        
        # Extract text as dictionary with position info
        text_dict = page.get_text("dict")
        
        for block in text_dict["blocks"]:
            if block["type"] == 0:  # Text block
                for line in block["lines"]:
                    for span in line["spans"]:
                        text = span["text"]
                        font = span["font"]
                        size = span["size"]
                        bbox = span["bbox"]
                        
                        # Store text block info
                        block_info = {
                            "text": text,
                            "bbox": bbox,
                            "font": font,
                            "size": size,
                            "chars": []
                        }
                        
                        # Extract individual characters
                        # Approximate character positions within span
                        x0, y0, x1, y1 = bbox
                        char_width = (x1 - x0) / len(text) if len(text) > 0 else 0
                        
                        for i, char in enumerate(text):
                            char_x0 = x0 + i * char_width
                            char_x1 = char_x0 + char_width
                            
                            char_info = {
                                "char": char,
                                "bbox": (char_x0, y0, char_x1, y1),
                                "font": font,
                                "size": size,
                                "span_bbox": bbox,
                                "text_block": text,
                                "char_index": i
                            }
                            
                            self.characters.append(char_info)
                            block_info["chars"].append(char_info)
                        
                        self.text_blocks.append(block_info)
        
        return self.characters
    
    def hit_test(self, x, y):
        """
        Find character at given coordinates
        
        Args:
            x: X coordinate (in display space)
            y: Y coordinate (in display space)
            
        Returns:
            Character info dict or None if no hit
        """
        # Convert display coordinates to PDF coordinates
        pdf_x = x / self.zoom
        pdf_y = y / self.zoom
        
        # Find character at position
        for char_info in self.characters:
            x0, y0, x1, y1 = char_info["bbox"]
            
            if x0 <= pdf_x <= x1 and y0 <= pdf_y <= y1:
                return char_info
        
        return None
    
    def select_text_range(self, start_x, start_y, end_x, end_y):
        """
        Select text within a rectangular region
        
        Args:
            start_x, start_y: Start coordinates
            end_x, end_y: End coordinates
            
        Returns:
            List of selected character info dicts
        """
        # Convert to PDF coordinates
        pdf_x0 = min(start_x, end_x) / self.zoom
        pdf_y0 = min(start_y, end_y) / self.zoom
        pdf_x1 = max(start_x, end_x) / self.zoom
        pdf_y1 = max(start_y, end_y) / self.zoom
        
        selected = []
        
        for char_info in self.characters:
            cx0, cy0, cx1, cy1 = char_info["bbox"]
            cx = (cx0 + cx1) / 2
            cy = (cy0 + cy1) / 2
            
            if pdf_x0 <= cx <= pdf_x1 and pdf_y0 <= cy <= pdf_y1:
                selected.append(char_info)
        
        return selected
    
    def get_text_blocks(self):
        """
        Get all text blocks
        
        Returns:
            List of text block dictionaries
        """
        return self.text_blocks
    
    def set_zoom(self, zoom):
        """Update zoom factor for coordinate transformation"""
        self.zoom = zoom
