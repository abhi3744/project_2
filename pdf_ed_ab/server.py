"""
Flask backend for PDF Editor
"""
from flask import Flask, request, jsonify, send_file, render_template
from flask_cors import CORS
import fitz
import numpy as np
import base64
import io
import os
from pdf_layout_analyzer import PDFLayoutAnalyzer
from text_extractor import TextExtractor
from pdf_reconstructor import PDFReconstructor

app = Flask(__name__)
CORS(app)

# Global storage for uploaded PDFs
pdf_storage = {}
analyzer = None
extractor = TextExtractor()
reconstructor = PDFReconstructor()


def init_analyzer():
    global analyzer
    if analyzer is None:
        analyzer = PDFLayoutAnalyzer(
            model_path='doclayout_yolo_docstructbench_imgsz1024.onnx',
            confidence_threshold=0.25,
            iou_threshold=0.45
        )
    return analyzer


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_pdf():
    """Upload and process PDF"""
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    # Read PDF
    pdf_bytes = file.read()
    pdf_doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    
    # Store in memory
    session_id = 'current_pdf'
    pdf_storage[session_id] = {
        'bytes': pdf_bytes,
        'doc': pdf_doc,
        'total_pages': len(pdf_doc),
        'modifications': {}
    }
    
    return jsonify({
        'success': True,
        'total_pages': len(pdf_doc),
        'session_id': session_id
    })


@app.route('/page/<int:page_num>', methods=['GET'])
def get_page(page_num):
    """Get page content with detected regions"""
    session_id = 'current_pdf'
    
    if session_id not in pdf_storage:
        return jsonify({'error': 'No PDF loaded'}), 400
    
    pdf_data = pdf_storage[session_id]
    pdf_doc = pdf_data['doc']
    
    if page_num >= len(pdf_doc):
        return jsonify({'error': 'Invalid page number'}), 400
    
    # Get page
    page = pdf_doc[page_num]
    
    # Convert to image for display - use same zoom factor
    zoom = 2.0  # High resolution - IMPORTANT: This matches the frontend scaling
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)
    
    # Convert to base64 for web display
    img_data = pix.tobytes("png")
    img_base64 = base64.b64encode(img_data).decode('utf-8')
    
    # Get page dimensions
    page_width = pix.width
    page_height = pix.height
    
    # Detect layout
    img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
        pix.height, pix.width, pix.n
    )
    
    if pix.n == 4:  # RGBA
        import cv2
        img_array = cv2.cvtColor(img_array, cv2.COLOR_RGBA2BGR)
    else:
        import cv2
        img_array = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
    
    analyzer = init_analyzer()
    detections = analyzer.detect_layout(img_array)
    
    # Scale detections to match zoom factor (model works on zoomed image)
    # Bounding boxes are already in zoomed coordinates, which is what we want
    
    # Extract text from detected regions (using original page coordinates)
    scaled_regions = []
    for det in detections:
        # Scale bbox back to original page size for text extraction
        orig_bbox = [
            det['bbox'][0] / zoom,
            det['bbox'][1] / zoom,
            det['bbox'][2] / zoom,
            det['bbox'][3] / zoom
        ]
        
        # Create modified detection with original bbox
        orig_det = det.copy()
        orig_det['bbox'] = orig_bbox
        scaled_regions.append(orig_det)
    
    regions = extractor.extract_all_regions(page, scaled_regions)
    
    # Now scale the regions back to display coordinates (zoom * 2.0)
    for region in regions:
        region['bbox'] = [
            region['bbox'][0] * zoom,
            region['bbox'][1] * zoom,
            region['bbox'][2] * zoom,
            region['bbox'][3] * zoom
        ]
    
    # Get all text blocks on the page for fallback detection
    page_text_blocks = page.get_text("blocks")
    detected_bboxes = [
        [r['bbox'][0] / zoom, r['bbox'][1] / zoom, r['bbox'][2] / zoom, r['bbox'][3] / zoom] 
        for r in regions
    ]
    
    # Find text blocks that weren't detected by the model
    def bbox_overlap(bbox1, bbox2):
        x1_1, y1_1, x2_1, y2_1 = bbox1
        x1_2, y1_2, x2_2, y2_2 = bbox2[:4]
        
        # Calculate overlap area
        x_overlap = max(0, min(x2_1, x2_2) - max(x1_1, x1_2))
        y_overlap = max(0, min(y2_1, y2_2) - max(y1_1, y1_2))
        overlap_area = x_overlap * y_overlap
        
        # Calculate bbox1 area
        bbox1_area = (x2_1 - x1_1) * (y2_1 - y1_1)
        
        # Return True if more than 50% overlap
        return overlap_area > (bbox1_area * 0.5) if bbox1_area > 0 else False
    
    # Add undetected text blocks as fallback regions
    fallback_id = len(regions)
    for block in page_text_blocks:
        if len(block) >= 5:  # Valid text block
            block_bbox = list(block[:4])
            block_text = block[4]
            
            # Skip if already detected
            if any(bbox_overlap(block_bbox, detected_bbox) for detected_bbox in detected_bboxes):
                continue
            
            # Skip if too small or empty
            if not block_text.strip() or (block_bbox[2] - block_bbox[0]) < 20:
                continue
            
            # Extract detailed info for this fallback region
            fallback_info = extractor.extract_text_from_region(page, block_bbox)
            fallback_info['region_id'] = f"region_{fallback_id}"
            fallback_info['class_name'] = 'plain text'
            fallback_info['confidence'] = 0.5
            
            # Scale to display coordinates
            fallback_info['bbox'] = [
                fallback_info['bbox'][0] * zoom,
                fallback_info['bbox'][1] * zoom,
                fallback_info['bbox'][2] * zoom,
                fallback_info['bbox'][3] * zoom
            ]
            
            regions.append(fallback_info)
            fallback_id += 1
    
    # Format regions for frontend
    formatted_regions = []
    for region in regions:
        formatted_regions.append({
            'id': region['region_id'],
            'bbox': region['bbox'],
            'text': region['text'],
            'font_size': region['font_size'],
            'font_name': region['font_name'],
            'color': region['color'],
            'class_name': region['class_name'],
            'confidence': region['confidence']
        })
    
    # Store modifications structure
    if page_num not in pdf_data['modifications']:
        pdf_data['modifications'][page_num] = regions
    
    return jsonify({
        'success': True,
        'page_num': page_num,
        'image': img_base64,
        'width': page_width,
        'height': page_height,
        'regions': formatted_regions
    })


@app.route('/update_region', methods=['POST'])
def update_region():
    """Update text in a region"""
    data = request.json
    session_id = 'current_pdf'
    
    if session_id not in pdf_storage:
        return jsonify({'error': 'No PDF loaded'}), 400
    
    page_num = data['page_num']
    region_id = data['region_id']
    new_text = data['text']
    
    pdf_data = pdf_storage[session_id]
    
    # Find and update the region
    if page_num in pdf_data['modifications']:
        for region in pdf_data['modifications'][page_num]:
            if region['region_id'] == region_id:
                region['edited_text'] = new_text
                region['is_modified'] = True
                break
    
    return jsonify({'success': True})


@app.route('/download', methods=['GET'])
def download_pdf():
    """Download modified PDF"""
    session_id = 'current_pdf'
    
    if session_id not in pdf_storage:
        return jsonify({'error': 'No PDF loaded'}), 400
    
    pdf_data = pdf_storage[session_id]
    
    # Create modified PDF
    modified_pdf_bytes = reconstructor.create_modified_pdf(
        pdf_data['bytes'],
        pdf_data['modifications']
    )
    
    # Send file
    return send_file(
        io.BytesIO(modified_pdf_bytes),
        mimetype='application/pdf',
        as_attachment=True,
        download_name='edited_document.pdf'
    )


if __name__ == '__main__':
    app.run(debug=True, port=5000)
