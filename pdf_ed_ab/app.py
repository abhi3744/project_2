"""
PDF Editor with Layout Detection using ONNX Model
"""
import streamlit as st
import fitz
import numpy as np
from PIL import Image
import io
from pdf_layout_analyzer import PDFLayoutAnalyzer
from text_extractor import TextExtractor
from pdf_reconstructor import PDFReconstructor


# Page config
st.set_page_config(
    page_title="AI PDF Editor",
    page_icon="📄",
    layout="wide"
)

# Initialize components
@st.cache_resource
def load_analyzer():
    return PDFLayoutAnalyzer(
        model_path='doclayout_yolo_docstructbench_imgsz1024.onnx',
        confidence_threshold=0.25,
        iou_threshold=0.45
    )

def init_session_state():
    """Initialize session state variables"""
    if 'pdf_doc' not in st.session_state:
        st.session_state.pdf_doc = None
    if 'current_page' not in st.session_state:
        st.session_state.current_page = 0
    if 'page_data' not in st.session_state:
        st.session_state.page_data = {}
    if 'modifications' not in st.session_state:
        st.session_state.modifications = {}
    if 'selected_region' not in st.session_state:
        st.session_state.selected_region = None
    if 'uploaded_file_bytes' not in st.session_state:
        st.session_state.uploaded_file_bytes = None

def load_pdf(uploaded_file):
    """Load PDF from uploaded file"""
    pdf_bytes = uploaded_file.read()
    st.session_state.uploaded_file_bytes = pdf_bytes
    pdf_doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    st.session_state.pdf_doc = pdf_doc
    st.session_state.current_page = 0
    st.session_state.page_data = {}
    st.session_state.modifications = {}
    return pdf_doc

def get_page_image(page, dpi=150):
    """Convert PDF page to image"""
    zoom = dpi / 72
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)
    
    img_data = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
        pix.height, pix.width, pix.n
    )
    
    if pix.n == 4:  # RGBA
        img = Image.fromarray(img_data, 'RGBA').convert('RGB')
    else:  # RGB
        img = Image.fromarray(img_data, 'RGB')
    
    return img, np.array(img)

def analyze_page(page_num, analyzer, extractor):
    """Analyze page layout and extract text"""
    if page_num in st.session_state.page_data:
        return st.session_state.page_data[page_num]
    
    page = st.session_state.pdf_doc[page_num]
    pil_img, cv_img = get_page_image(page, dpi=150)
    
    # Detect layout
    detections = analyzer.detect_layout(cv_img)
    
    # Extract text from regions
    regions = extractor.extract_all_regions(page, detections)
    
    # Add to modifications dict if not exists
    if page_num not in st.session_state.modifications:
        st.session_state.modifications[page_num] = []
    
    # Create region data with edit tracking
    for region in regions:
        region['original_text'] = region['text']
        region['edited_text'] = region['text']
        region['is_modified'] = False
    
    page_data = {
        'image': pil_img,
        'cv_image': cv_img,
        'regions': regions,
        'detections': detections
    }
    
    st.session_state.page_data[page_num] = page_data
    st.session_state.modifications[page_num] = regions
    
    return page_data

def draw_regions_on_image(pil_img, regions, selected_id=None):
    """Draw bounding boxes on image"""
    from PIL import ImageDraw, ImageFont
    
    img = pil_img.copy()
    draw = ImageDraw.Draw(img, 'RGBA')
    
    colors = {
        'title': (255, 0, 0, 100),
        'plain text': (0, 255, 0, 100),
        'figure': (255, 165, 0, 100),
        'table': (255, 0, 255, 100),
        'abandon': (128, 128, 128, 100)
    }
    
    for region in regions:
        bbox = region['bbox']
        class_name = region.get('class_name', 'plain text')
        region_id = region['region_id']
        
        color = colors.get(class_name, (0, 0, 255, 100))
        
        # Highlight selected region
        if region_id == selected_id:
            color = (255, 255, 0, 150)
            width = 4
        else:
            width = 2
        
        # Draw rectangle
        outline_color = tuple(list(color[:3]) + [255])
        draw.rectangle(bbox, outline=outline_color, fill=color, width=width)
        
        # Draw label
        label = f"{class_name} ({region_id})"
        draw.text((bbox[0] + 5, bbox[1] + 5), label, fill=(255, 255, 255))
    
    return img

def main():
    init_session_state()
    
    # Header
    st.title("📄 AI-Powered PDF Editor")
    st.markdown("Upload a PDF, detect layout regions, and edit text directly!")
    
    # Sidebar
    with st.sidebar:
        st.header("📤 Upload PDF")
        uploaded_file = st.file_uploader("Choose a PDF file", type=['pdf'])
        
        if uploaded_file is not None:
            if st.session_state.pdf_doc is None:
                with st.spinner("Loading PDF..."):
                    pdf_doc = load_pdf(uploaded_file)
                    st.success(f"✓ Loaded {len(pdf_doc)} pages")
            
            st.divider()
            
            # Page navigation
            st.header("📖 Navigation")
            total_pages = len(st.session_state.pdf_doc)
            
            col1, col2, col3 = st.columns([1, 2, 1])
            
            with col1:
                if st.button("◀️ Prev"):
                    if st.session_state.current_page > 0:
                        st.session_state.current_page -= 1
                        st.rerun()
            
            with col2:
                page_num = st.number_input(
                    "Page",
                    min_value=1,
                    max_value=total_pages,
                    value=st.session_state.current_page + 1,
                    key='page_selector'
                )
                st.session_state.current_page = page_num - 1
            
            with col3:
                if st.button("Next ▶️"):
                    if st.session_state.current_page < total_pages - 1:
                        st.session_state.current_page += 1
                        st.rerun()
            
            st.divider()
            
            # Save and download
            st.header("💾 Export")
            if st.button("📥 Download Edited PDF", width="stretch"):
                if st.session_state.uploaded_file_bytes:
                    with st.spinner("Generating PDF..."):
                        reconstructor = PDFReconstructor()
                        modified_pdf = reconstructor.create_modified_pdf(
                            st.session_state.uploaded_file_bytes,
                            st.session_state.modifications
                        )
                        
                        st.download_button(
                            label="💾 Download PDF",
                            data=modified_pdf,
                            file_name="edited_document.pdf",
                            mime="application/pdf",
                            width="stretch"
                        )
    
    # Main content
    if st.session_state.pdf_doc is not None:
        # Load analyzer and extractor
        analyzer = load_analyzer()
        extractor = TextExtractor()
        
        # Analyze current page
        with st.spinner("Analyzing page layout..."):
            page_data = analyze_page(
                st.session_state.current_page,
                analyzer,
                extractor
            )
        
        # Full-width editor
        st.subheader(f"📄 Page {st.session_state.current_page + 1} - Editor Mode")
        st.caption(f"Detected {len(page_data['regions'])} text regions on this page")
        
        st.divider()
        
        # Display all regions as editable text areas
        if page_data['regions']:
            # Sort regions by vertical position (top to bottom)
            sorted_regions = sorted(page_data['regions'], key=lambda r: r['bbox'][1])
            
            for idx, region in enumerate(sorted_regions):
                # Find original index
                orig_idx = page_data['regions'].index(region)
                
                # Region header with styling
                region_header_col1, region_header_col2, region_header_col3 = st.columns([3, 1, 1])
                
                with region_header_col1:
                    st.markdown(f"### 📝 {region['class_name'].title()} - Region {idx + 1}")
                
                with region_header_col2:
                    if region['is_modified']:
                        st.markdown("**✏️ Modified**")
                    else:
                        st.markdown("**📄 Original**")
                
                with region_header_col3:
                    st.caption(f"Conf: {region['confidence']:.2f}")
                
                # Editable text area for this region
                edited_text = st.text_area(
                    f"Edit {region['class_name']}:",
                    value=region['edited_text'],
                    height=150,
                    key=f"editor_{st.session_state.current_page}_{orig_idx}",
                    label_visibility="collapsed"
                )
                
                # Update if text changed
                if edited_text != region['edited_text']:
                    region['edited_text'] = edited_text
                    region['is_modified'] = (edited_text != region['original_text'])
                    st.session_state.modifications[st.session_state.current_page][orig_idx] = region
                
                # Action buttons for each region
                btn_col1, btn_col2, btn_col3 = st.columns([1, 1, 4])
                
                with btn_col1:
                    if st.button("↩️ Reset", key=f"reset_{st.session_state.current_page}_{orig_idx}"):
                        region['edited_text'] = region['original_text']
                        region['is_modified'] = False
                        st.session_state.modifications[st.session_state.current_page][orig_idx] = region
                        st.rerun()
                
                with btn_col2:
                    if region['is_modified']:
                        if st.button("👁️ Compare", key=f"compare_{st.session_state.current_page}_{orig_idx}"):
                            with st.expander("📊 Original vs Modified", expanded=True):
                                comp_col1, comp_col2 = st.columns(2)
                                with comp_col1:
                                    st.write("**Original:**")
                                    st.text(region['original_text'])
                                with comp_col2:
                                    st.write("**Modified:**")
                                    st.text(region['edited_text'])
                
                st.divider()
            
            # Summary at bottom
            st.divider()
            st.subheader("📊 Page Summary")
            
            modified_count = sum(1 for r in page_data['regions'] if r['is_modified'])
            total_regions = len(page_data['regions'])
            
            col_sum1, col_sum2, col_sum3 = st.columns(3)
            with col_sum1:
                st.metric("Total Regions", total_regions)
            with col_sum2:
                st.metric("Modified", modified_count)
            with col_sum3:
                st.metric("Unchanged", total_regions - modified_count)
        
        else:
            st.info("No text regions detected on this page")
    
    else:
        # Welcome screen
        st.info("👆 Upload a PDF file from the sidebar to get started!")
        
        st.markdown("""
        ### Features:
        - 🤖 AI-powered layout detection using YOLO model
        - 📝 Edit text in detected regions
        - 💾 Download edited PDF
        - 📄 Multi-page support
        - 🎨 Visual region highlighting
        
        ### How to use:
        1. Upload a PDF file using the sidebar
        2. Navigate through pages
        3. Select a text region to edit
        4. Make your changes in the editor
        5. Click "Apply Changes"
        6. Download the edited PDF
        """)


if __name__ == "__main__":
    main()
