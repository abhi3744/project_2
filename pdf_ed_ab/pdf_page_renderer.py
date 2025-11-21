"""
Extract and render complete PDF page content including text and graphics
"""
import fitz
import re

def extract_page_operations(pdf_path, page_num):
    """
    Extract all drawing operations from PDF page content stream
    Returns operations that can be rendered in HTML/Canvas
    """
    doc = fitz.open(pdf_path)
    page = doc[page_num]
    
    # Get the raw content stream
    content_stream = page.get_text("rawdict")
    
    result = {
        'width': page.rect.width,
        'height': page.rect.height,
        'operations': [],
        'text_objects': [],
        'resources': {
            'fonts': {},
            'images': {}
        }
    }
    
    # Extract fonts information
    fonts = page.get_fonts()
    for font_info in fonts:
        xref, ext, font_type, basefont, name, encoding = font_info[:6]
        result['resources']['fonts'][name] = {
            'name': basefont,
            'type': font_type,
            'encoding': encoding
        }
    
    # Get text with detailed positioning
    blocks = page.get_text("rawdict")
    
    # Parse content stream for all operations
    try:
        # Get the actual content stream bytes
        xref = page.get_contents()[0]
        content_bytes = doc.xref_stream(xref)
        
        # Decode the stream
        content_str = content_bytes.decode('latin-1', errors='ignore')
        
        # Parse operations
        result['operations'] = parse_content_stream(content_str)
        
    except Exception as e:
        print(f"Error parsing content stream: {e}")
    
    # Extract text objects with exact positioning
    text_dict = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_PRESERVE_SPANS)
    
    for block_idx, block in enumerate(text_dict.get("blocks", [])):
        if block.get("type") == 0:  # Text block
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    text = span.get("text", "")
                    if text.strip():
                        result['text_objects'].append({
                            'id': f'text_{page_num}_{len(result["text_objects"])}',
                            'text': text,
                            'bbox': list(span.get("bbox", [0, 0, 0, 0])),
                            'origin': list(span.get("origin", [0, 0])),
                            'font': span.get("font", ""),
                            'size': span.get("size", 12),
                            'color': span.get("color", 0),
                            'flags': span.get("flags", 0)
                        })
    
    # Extract images with positions
    image_list = page.get_images(full=True)
    for img_idx, img_info in enumerate(image_list):
        xref = img_info[0]
        try:
            import base64
            base_image = doc.extract_image(xref)
            image_bytes = base_image["image"]
            image_ext = base_image["ext"]
            image_base64 = base64.b64encode(image_bytes).decode('utf-8')
            
            # Get image position
            img_rects = page.get_image_rects(xref)
            if img_rects:
                rect = img_rects[0]
                result['resources']['images'][f'img_{img_idx}'] = {
                    'data': f'data:image/{image_ext};base64,{image_base64}',
                    'bbox': [rect.x0, rect.y0, rect.x1, rect.y1],
                    'width': rect.width,
                    'height': rect.height
                }
        except Exception as e:
            print(f"Error extracting image: {e}")
    
    doc.close()
    return result


def parse_content_stream(content_str):
    """
    Parse PDF content stream operators
    Returns list of operations: text, graphics, images
    """
    operations = []
    
    # Split by operators
    lines = content_str.split('\n')
    
    current_text_block = None
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        
        # Text positioning and showing operators
        if line.endswith(' BT'):  # Begin text
            current_text_block = {'type': 'text_begin', 'operations': []}
            
        elif line.endswith(' ET'):  # End text
            if current_text_block:
                operations.append(current_text_block)
                current_text_block = None
                
        elif current_text_block:
            # Text matrix
            if ' Tm' in line:
                parts = line.replace(' Tm', '').split()
                if len(parts) >= 6:
                    current_text_block['operations'].append({
                        'op': 'Tm',
                        'matrix': [float(p) for p in parts[:6]]
                    })
            
            # Font selection
            elif ' Tf' in line:
                parts = line.replace(' Tf', '').split()
                if len(parts) >= 2:
                    current_text_block['operations'].append({
                        'op': 'Tf',
                        'font': parts[0],
                        'size': float(parts[1])
                    })
            
            # Text showing
            elif ' Tj' in line or ' TJ' in line:
                op = 'TJ' if ' TJ' in line else 'Tj'
                text_content = line.replace(f' {op}', '')
                current_text_block['operations'].append({
                    'op': op,
                    'text': text_content
                })
            
            # Text leading
            elif ' TL' in line:
                parts = line.replace(' TL', '').split()
                if parts:
                    current_text_block['operations'].append({
                        'op': 'TL',
                        'leading': float(parts[0])
                    })
        
        # Graphics operators
        elif ' m' in line:  # moveto
            parts = line.replace(' m', '').split()
            if len(parts) >= 2:
                operations.append({
                    'type': 'path',
                    'op': 'm',
                    'coords': [float(parts[0]), float(parts[1])]
                })
        
        elif ' l' in line:  # lineto
            parts = line.replace(' l', '').split()
            if len(parts) >= 2:
                operations.append({
                    'type': 'path',
                    'op': 'l',
                    'coords': [float(parts[0]), float(parts[1])]
                })
        
        elif ' re' in line:  # rectangle
            parts = line.replace(' re', '').split()
            if len(parts) >= 4:
                operations.append({
                    'type': 'rect',
                    'op': 're',
                    'coords': [float(p) for p in parts[:4]]
                })
        
        elif line.endswith(' S'):  # stroke
            operations.append({'type': 'stroke', 'op': 'S'})
        
        elif line.endswith(' f') or line.endswith(' F'):  # fill
            operations.append({'type': 'fill', 'op': line[-1]})
    
    return operations
