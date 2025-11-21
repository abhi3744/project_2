"""
Reconstruct PDF with edited text
"""
import fitz
import io


class PDFReconstructor:
    """Create modified PDF with edited text"""
    
    def __init__(self):
        pass
    
    def create_modified_pdf(self, original_pdf_bytes, modifications):
        """
        Create a new PDF with modifications applied
        
        Args:
            original_pdf_bytes: Original PDF as bytes
            modifications: Dict mapping {page_num: [region_edits]}
                where region_edits = {'bbox': [...], 'text': str, 'font_size': float, ...}
        
        Returns:
            bytes of modified PDF
        """
        # Load original PDF
        pdf_doc = fitz.open(stream=original_pdf_bytes, filetype="pdf")
        
        # Apply modifications to each page
        for page_num, regions in modifications.items():
            if page_num >= len(pdf_doc):
                continue
                
            page = pdf_doc[page_num]
            
            for region in regions:
                if not region.get('is_modified', False):
                    continue
                
                bbox = region['bbox']
                new_text = region['edited_text']
                font_size = region.get('font_size', 12)
                color = region.get('color', (0, 0, 0))
                
                # Remove original text by drawing white rectangle
                rect = fitz.Rect(bbox)
                page.draw_rect(rect, color=(1, 1, 1), fill=(1, 1, 1))
                
                # Insert new text
                self._insert_text(page, new_text, bbox, font_size, color)
        
        # Save to bytes
        output_bytes = pdf_doc.tobytes()
        pdf_doc.close()
        
        return output_bytes
    
    def _insert_text(self, page, text, bbox, font_size, color):
        """
        Insert text into a region with word wrapping and proper positioning
        
        Args:
            page: fitz.Page object
            text: Text to insert
            bbox: [x1, y1, x2, y2] bounding box
            font_size: Font size
            color: RGB tuple (0-255)
        """
        x1, y1, x2, y2 = bbox
        rect = fitz.Rect(x1, y1, x2, y2)
        
        # Normalize color to 0-1 range
        color_normalized = tuple(c / 255.0 for c in color)
        
        # Try to preserve original positioning
        try:
            # Use insert_textbox for better layout preservation
            rc = page.insert_textbox(
                rect,
                text,
                fontsize=font_size,
                color=color_normalized,
                align=fitz.TEXT_ALIGN_LEFT,
                fontname="helv",  # Use standard font
                lineheight=1.2
            )
            
            # If text doesn't fit, try smaller font
            if rc < 0:
                smaller_size = font_size * 0.9
                rc = page.insert_textbox(
                    rect,
                    text,
                    fontsize=smaller_size,
                    color=color_normalized,
                    align=fitz.TEXT_ALIGN_LEFT,
                    fontname="helv",
                    lineheight=1.2
                )
            
        except Exception as e:
            # Fallback: Use TextWriter for manual placement
            try:
                tw = fitz.TextWriter(page.rect)
                
                # Split text into lines manually
                lines = text.split('\n')
                line_height = font_size * 1.2
                y_pos = y1 + font_size
                
                for line in lines:
                    if y_pos + font_size > y2:
                        break  # Text exceeds bbox
                    
                    # Word wrap each line
                    words = line.split()
                    current_line = []
                    
                    for word in words:
                        test_line = " ".join(current_line + [word])
                        # Estimate width
                        estimated_width = len(test_line) * font_size * 0.55
                        
                        if estimated_width < (x2 - x1 - 4):
                            current_line.append(word)
                        else:
                            if current_line:
                                tw.append(
                                    (x1 + 2, y_pos),
                                    " ".join(current_line),
                                    fontsize=font_size,
                                    color=color_normalized
                                )
                                y_pos += line_height
                                current_line = [word]
                            else:
                                tw.append(
                                    (x1 + 2, y_pos),
                                    word,
                                    fontsize=font_size,
                                    color=color_normalized
                                )
                                y_pos += line_height
                    
                    if current_line:
                        tw.append(
                            (x1 + 2, y_pos),
                            " ".join(current_line),
                            fontsize=font_size,
                            color=color_normalized
                        )
                        y_pos += line_height
                
                tw.write_text(page)
                
            except Exception as e2:
                print(f"Error inserting text: {e2}")
