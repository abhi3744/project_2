"""
PDF Text Editing Engine
Modifies PDF content streams to edit text in place
"""
import fitz  # PyMuPDF
import re


class PDFTextEditor:
    """Handles PDF content stream manipulation for text editing"""
    
    def __init__(self, document):
        """
        Initialize text editor
        
        Args:
            document: PyMuPDF document object
        """
        self.document = document
        
    def find_text_in_content_stream(self, page, search_text):
        """
        Find text in page content stream
        
        Args:
            page: PyMuPDF page object
            search_text: Text to search for
            
        Returns:
            List of dictionaries with location info
        """
        instances = page.search_for(search_text)
        results = []
        
        for rect in instances:
            results.append({
                "rect": rect,
                "text": search_text
            })
        
        return results
    
    def replace_text(self, page, old_text, new_text, occurrence=None):
        """
        Replace text on a page
        
        Args:
            page: PyMuPDF page object
            old_text: Text to replace
            new_text: New text
            occurrence: Which occurrence to replace (None = all)
            
        Returns:
            Number of replacements made
        """
        # Find all instances of the text
        instances = page.search_for(old_text)
        
        if not instances:
            return 0
        
        count = 0
        
        for i, rect in enumerate(instances):
            # Skip if specific occurrence requested and this isn't it
            if occurrence is not None and i != occurrence:
                continue
            
            # Get text properties at this location
            text_dict = page.get_text("dict", clip=rect)
            
            if not text_dict["blocks"]:
                continue
            
            # Extract font and size from first span
            block = text_dict["blocks"][0]
            if block["type"] != 0:  # Not a text block
                continue
            
            if not block["lines"]:
                continue
            
            line = block["lines"][0]
            if not line["spans"]:
                continue
            
            span = line["spans"][0]
            font_name = span["font"]
            font_size = span["size"]
            color = span.get("color", 0)  # Default to black
            
            # Redact (white out) the old text
            page.add_redact_annot(rect, fill=(1, 1, 1))
            page.apply_redactions()
            
            # Insert new text at the same position
            try:
                # Try to use the same font
                rc = page.insert_text(
                    (rect.x0, rect.y0 + font_size * 0.8),  # Adjust baseline
                    new_text,
                    fontsize=font_size,
                    fontname=font_name,
                    color=(color, color, color) if isinstance(color, (int, float)) else color
                )
                count += 1
            except:
                # Fallback to default font if font not available
                rc = page.insert_text(
                    (rect.x0, rect.y0 + font_size * 0.8),
                    new_text,
                    fontsize=font_size,
                    color=(0, 0, 0)
                )
                count += 1
        
        return count
    
    def delete_text(self, page, text_to_delete, occurrence=None):
        """
        Delete text from page
        
        Args:
            page: PyMuPDF page object
            text_to_delete: Text to delete
            occurrence: Which occurrence to delete (None = all)
            
        Returns:
            Number of deletions made
        """
        instances = page.search_for(text_to_delete)
        
        if not instances:
            return 0
        
        count = 0
        
        for i, rect in enumerate(instances):
            if occurrence is not None and i != occurrence:
                continue
            
            # Redact (white out) the text
            page.add_redact_annot(rect, fill=(1, 1, 1))
            page.apply_redactions()
            count += 1
        
        return count
    
    def insert_text_at_position(self, page, x, y, text, fontsize=12, fontname="helv", color=(0, 0, 0)):
        """
        Insert new text at specific position
        
        Args:
            page: PyMuPDF page object
            x, y: Coordinates (PDF space)
            text: Text to insert
            fontsize: Font size
            fontname: Font name
            color: RGB color tuple
            
        Returns:
            True if successful
        """
        try:
            page.insert_text(
                (x, y),
                text,
                fontsize=fontsize,
                fontname=fontname,
                color=color
            )
            return True
        except Exception as e:
            print(f"Error inserting text: {e}")
            return False
    
    def edit_text_at_rect(self, page, rect, new_text, override_font_size=None, override_color=None, override_bold=False, override_italic=False):
        """
        Replace text within a specific rectangle, maintaining exact position
        
        Args:
            page: PyMuPDF page object
            rect: fitz.Rect object
            new_text: New text to insert
            override_font_size: Optional font size to override
            override_color: Optional color to override (hex string like '#ff0000')
            override_bold: Optional bold flag
            override_italic: Optional italic flag
            
        Returns:
            True if successful
        """
        # Get text with detailed positioning info including baseline
        text_page = page.get_textpage()
        text_dict = page.get_text("dict", clip=rect)
        
        if not text_dict["blocks"]:
            return False
        
        # Extract font, size, and exact positioning from the original text
        block = text_dict["blocks"][0]
        if block["type"] != 0:
            return False
        
        if not block["lines"]:
            return False
        
        line = block["lines"][0]
        if not line["spans"]:
            return False
        
        span = line["spans"][0]
        font_name = span["font"]
        font_size = override_font_size if override_font_size else span["size"]
        color = span.get("color", 0)
        
        # Convert hex color to RGB tuple if override provided
        if override_color:
            if override_color.startswith('#'):
                hex_color = override_color.lstrip('#')
                color = tuple(int(hex_color[i:i+2], 16) / 255.0 for i in (0, 2, 4))
            else:
                color = override_color
        
        # Modify font for bold/italic
        if override_bold or override_italic:
            base_font = font_name.split('-')[0] if '-' in font_name else font_name
            if override_bold and override_italic:
                font_name = f"{base_font}-BoldItalic"
            elif override_bold:
                font_name = f"{base_font}-Bold"
            elif override_italic:
                font_name = f"{base_font}-Italic"
        
        # Get the EXACT baseline position from the original text
        # The origin point from span is the baseline, not the top
        origin = span.get("origin", (rect.x0, rect.y1))
        baseline_x = origin[0]
        baseline_y = origin[1]
        
        # Store these exact coordinates to prevent any drift
        original_baseline_x = baseline_x
        original_baseline_y = baseline_y
        
        # Expand the redaction area horizontally to cover wider text
        # Keep vertical bounds tight to avoid affecting other text
        expanded_rect = fitz.Rect(
            rect.x0 - 5,
            rect.y0 - 2,  # Small vertical padding
            rect.x0 + 500,  # Wide horizontal area
            rect.y1 + 2
        )
        
        # Remove old text
        page.add_redact_annot(expanded_rect, fill=(1, 1, 1))
        page.apply_redactions()
        
        # Insert new text at EXACT SAME BASELINE POSITION
        # Ensure color is a tuple
        if isinstance(color, (int, float)):
            color_tuple = (color, color, color)
        elif isinstance(color, (list, tuple)):
            color_tuple = tuple(color)
        else:
            color_tuple = (0, 0, 0)
        
        try:
            page.insert_text(
                (original_baseline_x, original_baseline_y),
                new_text,
                fontsize=font_size,
                fontname=font_name,
                color=color_tuple
            )
            return True
        except Exception as e:
            print(f"Error inserting text with font {font_name}: {e}")
            # Fallback to default font but maintain same position and formatting
            try:
                page.insert_text(
                    (original_baseline_x, original_baseline_y),
                    new_text,
                    fontsize=font_size,
                    color=color_tuple
                )
                return True
            except:
                # Last resort - use basic font
                page.insert_text(
                    (original_baseline_x, original_baseline_y),
                    new_text,
                    fontsize=font_size,
                    color=(0, 0, 0)
                )
                return True
    
    def edit_text_with_formatting(self, page, rect, full_text, formatted_ranges, 
                                  default_font_size=None, default_color=None, 
                                  default_bold=False, default_italic=False):
        """
        Replace text within a specific rectangle with inline formatting
        
        Args:
            page: PyMuPDF page object
            rect: fitz.Rect object for the text block
            full_text: Complete text string
            formatted_ranges: List of dicts with {start, end, size?, color?, flags?}
            default_font_size: Default font size
            default_color: Default color
            default_bold: Default bold flag
            default_italic: Default italic flag
            
        Returns:
            True if successful
        """
        # Get original text properties
        text_dict = page.get_text("dict", clip=rect)
        
        if not text_dict["blocks"]:
            return False
        
        block = text_dict["blocks"][0]
        if block["type"] != 0 or not block["lines"] or not block["lines"][0]["spans"]:
            return False
        
        span = block["lines"][0]["spans"][0]
        font_name = span["font"]
        base_font_size = default_font_size if default_font_size else span["size"]
        base_color = span.get("color", 0)
        
        # Convert default hex color to RGB tuple if provided
        if default_color and default_color.startswith('#'):
            hex_color = default_color.lstrip('#')
            base_color = tuple(int(hex_color[i:i+2], 16) / 255.0 for i in (0, 2, 4))
        
        # Get baseline position
        origin = span.get("origin", (rect.x0, rect.y1))
        baseline_x = origin[0]
        baseline_y = origin[1]
        
        # Clear the entire text area
        expanded_rect = fitz.Rect(rect.x0 - 5, rect.y0 - 2, rect.x0 + 500, rect.y1 + 2)
        page.add_redact_annot(expanded_rect, fill=(1, 1, 1))
        page.apply_redactions()
        
        # Sort ranges by start position
        sorted_ranges = sorted(formatted_ranges, key=lambda r: r['start'])
        
        # Build segments: [{'text': str, 'size': float, 'color': tuple, 'bold': bool, 'italic': bool}]
        segments = []
        last_index = 0
        
        for range_obj in sorted_ranges:
            start = range_obj['start']
            end = range_obj['end']
            
            # Add unformatted text before this range
            if start > last_index:
                segments.append({
                    'text': full_text[last_index:start],
                    'size': base_font_size,
                    'color': base_color,
                    'bold': default_bold,
                    'italic': default_italic
                })
            
            # Add formatted text
            range_size = range_obj.get('size', base_font_size)
            range_color = base_color
            
            # Convert range color if provided
            if 'color' in range_obj:
                range_color_val = range_obj['color']
                if isinstance(range_color_val, str) and range_color_val.startswith('#'):
                    hex_color = range_color_val.lstrip('#')
                    range_color = tuple(int(hex_color[i:i+2], 16) / 255.0 for i in (0, 2, 4))
                else:
                    range_color = range_color_val
            
            range_flags = range_obj.get('flags', 0)
            range_bold = (range_flags & 0x10) != 0 if 'flags' in range_obj else default_bold
            range_italic = (range_flags & 0x2) != 0 if 'flags' in range_obj else default_italic
            
            segments.append({
                'text': full_text[start:end],
                'size': range_size,
                'color': range_color,
                'bold': range_bold,
                'italic': range_italic
            })
            
            last_index = end
        
        # Add remaining unformatted text
        if last_index < len(full_text):
            segments.append({
                'text': full_text[last_index:],
                'size': base_font_size,
                'color': base_color,
                'bold': default_bold,
                'italic': default_italic
            })
        
        # Insert all segments sequentially
        current_x = baseline_x
        
        for segment in segments:
            if not segment['text']:
                continue
            
            # Determine font name
            segment_font = font_name.split('-')[0] if '-' in font_name else font_name
            if segment['bold'] and segment['italic']:
                segment_font = f"{segment_font}-BoldItalic"
            elif segment['bold']:
                segment_font = f"{segment_font}-Bold"
            elif segment['italic']:
                segment_font = f"{segment_font}-Italic"
            
            # Ensure color is a tuple
            if isinstance(segment['color'], (int, float)):
                color_tuple = (segment['color'], segment['color'], segment['color'])
            elif isinstance(segment['color'], (list, tuple)):
                color_tuple = tuple(segment['color'])
            else:
                color_tuple = (0, 0, 0)
            
            try:
                # Insert this segment
                text_width = page.insert_text(
                    (current_x, baseline_y),
                    segment['text'],
                    fontsize=segment['size'],
                    fontname=segment_font,
                    color=color_tuple
                )
                current_x += text_width
            except Exception as e:
                print(f"Error inserting segment with font {segment_font}: {e}")
                # Fallback to default font
                try:
                    text_width = page.insert_text(
                        (current_x, baseline_y),
                        segment['text'],
                        fontsize=segment['size'],
                        color=color_tuple
                    )
                    current_x += text_width
                except:
                    # Basic fallback
                    text_width = page.insert_text(
                        (current_x, baseline_y),
                        segment['text'],
                        fontsize=segment['size']
                    )
                    current_x += text_width
        
        return True
    
    def get_page_content_stream(self, page):
        """
        Get raw content stream (for debugging)
        
        Args:
            page: PyMuPDF page object
            
        Returns:
            Content stream as bytes
        """
        return page.get_contents()
