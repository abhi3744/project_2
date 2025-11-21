"""
Extract all content (text, graphics, images) from PDF pages
"""
import fitz
import base64
from io import BytesIO

def extract_page_content(pdf_path, page_num):
    """
    Extract all content from a PDF page including text, paths, and images
    Returns a structured representation that can be rendered in HTML
    """
    doc = fitz.open(pdf_path)
    page = doc[page_num]
    
    content = {
        'width': page.rect.width,
        'height': page.rect.height,
        'text_blocks': [],
        'paths': [],
        'images': []
    }
    
    # Extract text blocks with positioning
    try:
        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_PRESERVE_SPANS)
        
        for block_idx, block in enumerate(blocks.get("blocks", [])):
            if block.get("type") == 0:  # Text block
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "")
                        if text.strip():  # Only include non-empty text
                            content['text_blocks'].append({
                                'id': f'text_{page_num}_{block_idx}_{len(content["text_blocks"])}',
                                'text': text,
                                'bbox': list(span.get("bbox", [0, 0, 0, 0])),
                                'origin': list(span.get("origin", [0, 0])),
                                'font': span.get("font", ""),
                                'size': span.get("size", 12),
                                'color': span.get("color", 0)
                            })
    except Exception as e:
        print(f"Error extracting text: {e}")
    
    # Extract vector graphics (paths)
    try:
        drawings = page.get_drawings()
        for idx, drawing in enumerate(drawings):
            try:
                path_data = []
                
                # Convert drawing items to SVG path commands
                for item in drawing.get("items", []):
                    try:
                        if item[0] == "l":  # line
                            path_data.append(f"M {item[1].x} {item[1].y} L {item[2].x} {item[2].y}")
                        elif item[0] == "re":  # rectangle
                            rect = item[1]
                            path_data.append(f"M {rect.x0} {rect.y0} L {rect.x1} {rect.y0} L {rect.x1} {rect.y1} L {rect.x0} {rect.y1} Z")
                        elif item[0] == "c":  # curve
                            path_data.append(f"M {item[1].x} {item[1].y} C {item[2].x} {item[2].y} {item[3].x} {item[3].y} {item[4].x} {item[4].y}")
                        elif item[0] == "qu":  # quad curve
                            path_data.append(f"M {item[1].x} {item[1].y} Q {item[2].x} {item[2].y} {item[3].x} {item[3].y}")
                    except (AttributeError, IndexError, KeyError) as e:
                        continue
                
                if path_data:
                    # Get stroke and fill colors
                    stroke_color = drawing.get("color", None)
                    fill_color = drawing.get("fill", None)
                    width = drawing.get("width", 1)
                    rect = drawing.get("rect", None)
                    
                    content['paths'].append({
                        'id': f'path_{page_num}_{idx}',
                        'path': " ".join(path_data),
                        'stroke': _color_to_rgb(stroke_color) if stroke_color else "none",
                        'fill': _color_to_rgb(fill_color) if fill_color else "none",
                        'stroke_width': width,
                        'rect': [rect.x0, rect.y0, rect.x1, rect.y1] if rect else [0, 0, 0, 0]
                    })
            except Exception as e:
                print(f"Error processing drawing {idx}: {e}")
                continue
    except Exception as e:
        print(f"Error extracting drawings: {e}")
    
    # Extract images
    image_list = page.get_images()
    for img_idx, img_info in enumerate(image_list):
        xref = img_info[0]
        try:
            base_image = doc.extract_image(xref)
            image_bytes = base_image["image"]
            image_ext = base_image["ext"]
            
            # Convert to base64 for embedding
            image_base64 = base64.b64encode(image_bytes).decode('utf-8')
            
            # Get image position on page
            img_rects = page.get_image_rects(xref)
            if img_rects:
                rect = img_rects[0]
                content['images'].append({
                    'id': f'img_{page_num}_{img_idx}',
                    'data': f'data:image/{image_ext};base64,{image_base64}',
                    'bbox': [rect.x0, rect.y0, rect.x1, rect.y1],
                    'width': rect.width,
                    'height': rect.height
                })
        except Exception as e:
            print(f"Error extracting image {xref}: {e}")
            continue
    
    doc.close()
    return content

def _color_to_rgb(color):
    """Convert PDF color (0-1 float or tuple) to RGB hex string"""
    if isinstance(color, (int, float)):
        # Grayscale
        val = int(color * 255)
        return f"rgb({val},{val},{val})"
    elif isinstance(color, (list, tuple)) and len(color) == 3:
        # RGB
        r, g, b = [int(c * 255) for c in color]
        return f"rgb({r},{g},{b})"
    return "black"
