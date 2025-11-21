"""
Flask Backend for Adobe-like PDF Editor
REST API for PDF operations
"""
from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_cors import CORS
import os
import base64
import io
import json
import fitz
from werkzeug.utils import secure_filename

from pdf_renderer import PDFRenderer
from text_hit_tester import TextHitTester
from pdf_text_editor import PDFTextEditor

app = Flask(__name__, static_folder='frontend/build', static_url_path='')
CORS(app)

# Configuration
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max file size

# Ensure upload folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Global storage for PDF documents (in production, use session or database)
pdf_documents = {}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/')
def serve_frontend():
    """Serve React frontend"""
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/api/upload', methods=['POST'])
def upload_pdf():
    """Upload a PDF file"""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Load PDF
        try:
            renderer = PDFRenderer(dpi=150)
            total_pages = renderer.load_pdf(filepath)
            
            # Store document info
            doc_id = filename
            pdf_documents[doc_id] = {
                'filepath': filepath,
                'renderer': renderer,
                'total_pages': total_pages,
                'current_page': 0
            }
            
            return jsonify({
                'doc_id': doc_id,
                'total_pages': total_pages,
                'filename': filename
            })
        except Exception as e:
            return jsonify({'error': f'Failed to load PDF: {str(e)}'}), 500
    
    return jsonify({'error': 'Invalid file type'}), 400


def get_or_load_document(doc_id):
    """Get document from cache or load it from disk"""
    if doc_id in pdf_documents:
        return pdf_documents[doc_id]
    
    # Try to load from disk
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], doc_id)
    if os.path.exists(filepath):
        try:
            renderer = PDFRenderer(dpi=150)
            total_pages = renderer.load_pdf(filepath)
            
            doc_info = {
                'filepath': filepath,
                'renderer': renderer,
                'total_pages': total_pages,
                'current_page': 0
            }
            
            pdf_documents[doc_id] = doc_info
            return doc_info
        except Exception as e:
            print(f"Error loading document {doc_id}: {e}")
            return None
    
    return None


@app.route('/api/render/<doc_id>/<int:page_num>', methods=['GET'])
def render_page(doc_id, page_num):
    """Render a specific page as image"""
    doc_info = get_or_load_document(doc_id)
    
    if not doc_info:
        return jsonify({'error': 'Document not found'}), 404
    
    renderer = doc_info['renderer']
    
    try:
        # Get DPI from query params
        dpi = request.args.get('dpi', 150, type=int)
        renderer.set_dpi(dpi)
        
        # Render page
        img = renderer.render_page(page_num)
        
        # Convert to base64
        img_byte_arr = io.BytesIO()
        img.save(img_byte_arr, format='PNG')
        img_byte_arr.seek(0)
        img_base64 = base64.b64encode(img_byte_arr.read()).decode('utf-8')
        
        # Get page dimensions
        width, height = renderer.get_page_dimensions(page_num)
        
        return jsonify({
            'image': f'data:image/png;base64,{img_base64}',
            'width': width,
            'height': height,
            'page_num': page_num
        })
    except Exception as e:
        return jsonify({'error': f'Failed to render page: {str(e)}'}), 500


@app.route('/api/extract-text/<doc_id>/<int:page_num>', methods=['GET'])
def extract_text(doc_id, page_num):
    """Extract text with positions from a page"""
    doc_info = get_or_load_document(doc_id)
    
    if not doc_info:
        return jsonify({'error': 'Document not found'}), 404
    
    renderer = doc_info['renderer']
    
    try:
        page = renderer.document[page_num]
        
        # Extract text with positions
        hit_tester = TextHitTester(renderer.zoom)
        characters = hit_tester.extract_text_with_positions(page)
        
        # Convert to JSON-serializable format
        text_data = []
        for char_info in characters:
            text_data.append({
                'char': char_info['char'],
                'bbox': list(char_info['bbox']),
                'font': char_info['font'],
                'size': char_info['size'],
                'text_block': char_info['text_block'],
                'char_index': char_info['char_index']
            })
        
        return jsonify({
            'characters': text_data,
            'zoom': renderer.zoom
        })
    except Exception as e:
        return jsonify({'error': f'Failed to extract text: {str(e)}'}), 500


@app.route('/api/extract-page-content/<doc_id>/<int:page_num>', methods=['GET'])
def extract_page_content_route(doc_id, page_num):
    """Extract complete page content as editable elements"""
    doc_info = get_or_load_document(doc_id)
    
    if not doc_info:
        return jsonify({'error': 'Document not found'}), 404
    
    renderer = doc_info['renderer']
    
    try:
        page = renderer.document[page_num]
        # Get actual page dimensions in points (72 DPI = 1:1 with PDF coordinates)
        page_rect = page.rect
        width = page_rect.width
        height = page_rect.height
        
        # Extract all content elements
        content = {
            'width': width,
            'height': height,
            'elements': []
        }
        
        # Get drawings (lines, rectangles, shapes)
        drawings = page.get_drawings()
        for idx, drawing in enumerate(drawings):
            try:
                items = drawing.get("items", [])
                if not items:
                    continue
                    
                rect = drawing.get("rect", None)
                if not rect:
                    continue
                    
                # Skip paths that cover the entire page (often background elements)
                page_rect = page.rect
                if (abs(rect.x0 - page_rect.x0) < 1 and abs(rect.y0 - page_rect.y0) < 1 and
                    abs(rect.x1 - page_rect.x1) < 1 and abs(rect.y1 - page_rect.y1) < 1):
                    continue
                
                color = drawing.get("color", None)
                fill = drawing.get("fill", None)
                width_val = drawing.get("width", 1)
                
                # Skip if both stroke and fill are black or undefined (common artifacts)
                # Black fill rectangles without stroke are often rendering artifacts
                if fill and not color:
                    # Check if it's a black filled rectangle
                    if isinstance(fill, (int, float)) and fill == 0:
                        continue
                    elif isinstance(fill, (list, tuple)) and all(c == 0 for c in fill):
                        continue
                
                # Skip if both stroke and fill are undefined or white
                if (not color or color == (1, 1, 1)) and (not fill or fill == (1, 1, 1)):
                    continue
                
                # Build path data
                path_commands = []
                for item in items:
                    if item[0] == "l":  # line
                        path_commands.append(f"M{item[1].x},{item[1].y}L{item[2].x},{item[2].y}")
                    elif item[0] == "re":  # rectangle
                        r = item[1]
                        path_commands.append(f"M{r.x0},{r.y0}L{r.x1},{r.y0}L{r.x1},{r.y1}L{r.x0},{r.y1}Z")
                    elif item[0] == "c":  # curve
                        path_commands.append(f"M{item[1].x},{item[1].y}C{item[2].x},{item[2].y},{item[3].x},{item[3].y},{item[4].x},{item[4].y}")
                
                if path_commands:
                    content['elements'].append({
                        'type': 'path',
                        'id': f'path_{idx}',
                        'path': " ".join(path_commands),
                        'stroke': _rgb_to_hex(color) if color else 'none',
                        'fill': _rgb_to_hex(fill) if fill else 'none',
                        'strokeWidth': width_val,
                        'bbox': [rect.x0, rect.y0, rect.x1, rect.y1]
                    })
            except:
                continue
        
        # Get images
        image_list = page.get_images(full=True)
        for img_idx, img_info in enumerate(image_list):
            xref = img_info[0]
            try:
                import base64
                base_image = renderer.document.extract_image(xref)
                image_bytes = base_image["image"]
                image_ext = base_image["ext"]
                image_base64 = base64.b64encode(image_bytes).decode('utf-8')
                
                img_rects = page.get_image_rects(xref)
                if img_rects:
                    rect = img_rects[0]
                    content['elements'].append({
                        'type': 'image',
                        'id': f'img_{img_idx}',
                        'src': f'data:image/{image_ext};base64,{image_base64}',
                        'bbox': [rect.x0, rect.y0, rect.x1, rect.y1]
                    })
            except:
                continue
        
        # Get text with exact positioning
        text_dict = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_PRESERVE_SPANS)
        
        for block in text_dict.get("blocks", []):
            if block.get("type") == 0:  # Text block
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "")
                        if text.strip():
                            bbox = span.get("bbox", [0, 0, 0, 0])
                            content['elements'].append({
                                'type': 'text',
                                'id': f'text_{len([e for e in content["elements"] if e["type"] == "text"])}',
                                'text': text,
                                'bbox': list(bbox),
                                'origin': list(span.get("origin", [bbox[0], bbox[3]])),
                                'font': span.get("font", ""),
                                'size': span.get("size", 12),
                                'color': _rgb_to_hex(span.get("color", 0)),
                                'flags': span.get("flags", 0)
                            })
        
        return jsonify(content)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Failed to extract content: {str(e)}'}), 500

def _rgb_to_hex(color):
    """Convert PDF color to hex"""
    if isinstance(color, (int, float)):
        val = int(color * 255)
        return f"#{val:02x}{val:02x}{val:02x}"
    elif isinstance(color, (list, tuple)) and len(color) == 3:
        r, g, b = [int(c * 255) for c in color]
        return f"#{r:02x}{g:02x}{b:02x}"
    return "#000000"


@app.route('/api/edit-text/<doc_id>/<int:page_num>', methods=['POST'])
def edit_text(doc_id, page_num):
    """Edit text on a page"""
    doc_info = get_or_load_document(doc_id)
    
    if not doc_info:
        return jsonify({'error': 'Document not found'}), 404
    
    data = request.json
    new_text = data.get('new_text')
    bbox = data.get('bbox')  # [x0, y0, x1, y1]
    font_size = data.get('font_size')
    color = data.get('color')
    flags = data.get('flags', 0)
    formatted_ranges = data.get('formatted_ranges', [])
    
    if new_text is None:
        return jsonify({'error': 'Missing new_text parameter'}), 400
    
    if not bbox:
        return jsonify({'error': 'bbox is required for editing'}), 400
    
    renderer = doc_info['renderer']
    
    try:
        page = renderer.document[page_num]
        text_editor = PDFTextEditor(renderer.document)
        
        # Use the exact bbox provided for position-locked editing
        rect = fitz.Rect(float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
        
        # Check for bold and italic flags
        is_bold = (flags & 0x10) != 0
        is_italic = (flags & 0x2) != 0
        
        print(f"Editing text at exact position: {rect}")
        print(f"New text: '{new_text}'")
        print(f"Font size: {font_size}, Color: {color}, Bold: {is_bold}, Italic: {is_italic}")
        print(f"Formatted ranges: {formatted_ranges}")
        print(f"Raw data received: {data}")
        
        # If there are formatted ranges, use the new method
        if formatted_ranges and len(formatted_ranges) > 0:
            success = text_editor.edit_text_with_formatting(
                page, rect, new_text, formatted_ranges,
                default_font_size=font_size,
                default_color=color,
                default_bold=is_bold,
                default_italic=is_italic
            )
        else:
            success = text_editor.edit_text_at_rect(
                page, rect, new_text,
                override_font_size=font_size,
                override_color=color,
                override_bold=is_bold,
                override_italic=is_italic
            )
        
        if success:
            return jsonify({'success': True, 'message': 'Text edited successfully'})
        else:
            return jsonify({'error': 'Failed to edit text'}), 500
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Error editing text: {str(e)}")
        return jsonify({'error': f'Failed to edit text: {str(e)}'}), 500


@app.route('/api/delete-text/<doc_id>/<int:page_num>', methods=['POST'])
def delete_text(doc_id, page_num):
    """Delete text on a page"""
    doc_info = get_or_load_document(doc_id)
    
    if not doc_info:
        return jsonify({'error': 'Document not found'}), 404
    
    data = request.json
    bbox = data.get('bbox')  # [x0, y0, x1, y1]
    
    if not bbox:
        return jsonify({'error': 'Missing bbox parameter'}), 400
    
    renderer = doc_info['renderer']
    
    try:
        page = renderer.document[page_num]
        
        # Delete text by redacting
        rect = fitz.Rect(bbox[0], bbox[1], bbox[2], bbox[3])
        page.add_redact_annot(rect, fill=(1, 1, 1))
        page.apply_redactions()
        
        return jsonify({'success': True, 'message': 'Text deleted successfully'})
    except Exception as e:
        return jsonify({'error': f'Failed to delete text: {str(e)}'}), 500


@app.route('/api/save/<doc_id>', methods=['POST'])
def save_pdf(doc_id):
    """Save PDF with modifications"""
    doc_info = get_or_load_document(doc_id)
    
    if not doc_info:
        return jsonify({'error': 'Document not found'}), 404
    
    renderer = doc_info['renderer']
    filepath = doc_info['filepath']
    
    try:
        # Check if doc_id has .pdf extension
        if doc_id.endswith('.pdf'):
            output_path = os.path.join(UPLOAD_FOLDER, doc_id.replace('.pdf', '_edited.pdf'))
        else:
            output_path = filepath.replace('.pdf', '_edited.pdf')
        
        # Save the document with all modifications
        renderer.document.save(output_path, garbage=4, deflate=True)
        
        return jsonify({
            'success': True,
            'message': 'PDF saved successfully',
            'output_file': os.path.basename(output_path)
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Failed to save PDF: {str(e)}'}), 500


@app.route('/api/download/<doc_id>', methods=['GET'])
def download_pdf(doc_id):
    """Download the edited PDF"""
    doc_info = get_or_load_document(doc_id)
    
    if not doc_info:
        # Try direct file path
        if doc_id.endswith('.pdf'):
            filepath = os.path.join(UPLOAD_FOLDER, doc_id)
            output_path = os.path.join(UPLOAD_FOLDER, doc_id.replace('.pdf', '_edited.pdf'))
        else:
            filepath = os.path.join(UPLOAD_FOLDER, f'{doc_id}.pdf')
            output_path = os.path.join(UPLOAD_FOLDER, f'{doc_id}_edited.pdf')
            
        if os.path.exists(output_path):
            return send_file(output_path, as_attachment=True, download_name=f'edited_{os.path.basename(filepath)}')
        elif os.path.exists(filepath):
            return send_file(filepath, as_attachment=True, download_name=os.path.basename(filepath))
        return jsonify({'error': 'Document not found'}), 404
    
    filepath = doc_info['filepath']
    
    # Determine output path
    if doc_id.endswith('.pdf'):
        output_path = os.path.join(UPLOAD_FOLDER, doc_id.replace('.pdf', '_edited.pdf'))
    else:
        output_path = filepath.replace('.pdf', '_edited.pdf')
    
    if os.path.exists(output_path):
        return send_file(output_path, as_attachment=True, download_name=f'edited_{os.path.basename(filepath)}')
    else:
        return send_file(filepath, as_attachment=True, download_name=os.path.basename(filepath))


@app.route('/api/info/<doc_id>', methods=['GET'])
def get_pdf_info(doc_id):
    """Get PDF document information"""
    doc_info = get_or_load_document(doc_id)
    
    if not doc_info:
        return jsonify({'error': 'Document not found'}), 404
    
    return jsonify({
        'doc_id': doc_id,
        'total_pages': doc_info['total_pages'],
        'current_page': doc_info['current_page']
    })


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
