"""
PDF Renderer Module
Renders PDF pages to bitmaps at configurable DPI
"""
import fitz  # PyMuPDF
from PIL import Image
import io


class PDFRenderer:
    """Handles PDF page rendering to bitmap"""
    
    def __init__(self, dpi=150):
        """
        Initialize renderer with DPI setting
        
        Args:
            dpi: Resolution for rendering (140-300 recommended)
        """
        self.dpi = dpi
        self.zoom = dpi / 72.0  # PDF default is 72 DPI
        self.document = None
        self.current_page = 0
        
    def load_pdf(self, pdf_path):
        """
        Load a PDF file
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Number of pages in the PDF
        """
        self.document = fitz.open(pdf_path)
        self.current_page = 0
        return len(self.document)
    
    def close_pdf(self):
        """Close the currently open PDF"""
        if self.document:
            self.document.close()
            self.document = None
    
    def render_page(self, page_num):
        """
        Render a specific page to bitmap
        
        Args:
            page_num: Page number (0-indexed)
            
        Returns:
            PIL Image object of the rendered page
        """
        if not self.document:
            raise ValueError("No PDF loaded")
        
        if page_num < 0 or page_num >= len(self.document):
            raise ValueError(f"Invalid page number: {page_num}")
        
        page = self.document[page_num]
        self.current_page = page_num
        
        # Create transformation matrix for zoom
        mat = fitz.Matrix(self.zoom, self.zoom)
        
        # Render page to pixmap
        pix = page.get_pixmap(matrix=mat, alpha=False)
        
        # Convert pixmap to PIL Image
        img_data = pix.tobytes("ppm")
        img = Image.open(io.BytesIO(img_data))
        
        return img
    
    def get_page_dimensions(self, page_num):
        """
        Get dimensions of a page at current zoom
        
        Args:
            page_num: Page number (0-indexed)
            
        Returns:
            Tuple of (width, height) in pixels
        """
        if not self.document:
            raise ValueError("No PDF loaded")
        
        page = self.document[page_num]
        rect = page.rect
        
        width = int(rect.width * self.zoom)
        height = int(rect.height * self.zoom)
        
        return (width, height)
    
    def set_dpi(self, dpi):
        """
        Change the rendering DPI
        
        Args:
            dpi: New DPI value
        """
        self.dpi = dpi
        self.zoom = dpi / 72.0
