# Adobe-like PDF Editor

A professional PDF editor built with PyMuPDF and PyQt5, featuring text selection, editing, and content stream manipulation.

## Features

- **PDF Rendering**: High-quality page rendering at configurable DPI (140-300)
- **Text Selection**: Click and drag to select text with visual feedback
- **Text Editing**: Edit selected text in place with font preservation
- **Text Deletion**: Delete selected text regions
- **Content Stream Manipulation**: Direct PDF content stream editing (BT/ET, Tm, Tf, Tj operators)
- **Multi-page Support**: Navigate between pages with previous/next controls
- **Save Functionality**: Save changes to existing PDF or save as new file
- **Zoom Control**: Adjustable DPI for rendering quality

## Architecture

The editor follows the architectural guidelines for PDF editing:

### 1. PDF Renderer (`pdf_renderer.py`)
- Renders PDF pages to bitmaps at configurable DPI
- Uses PyMuPDF's transformation matrix for zoom
- Converts pages to PIL Images for display

### 2. Text Hit-Testing (`text_hit_tester.py`)
- Extracts text with bounding boxes for each character
- Maps mouse coordinates to PDF text
- Supports rectangular text selection
- Handles coordinate transformation for zoom levels

### 3. PDF Text Editor (`pdf_text_editor.py`)
- Modifies PDF content streams directly
- Replaces text while preserving font properties
- Handles text deletion via redaction
- Recalculates text positioning

### 4. Main Editor GUI (`pdf_editor_app.py`)
- PyQt5-based windowed interface
- Scrollable canvas for PDF display
- Toolbar with editing actions
- Text selection with visual feedback
- Edit and delete dialogs

## Installation

```bash
pip install -r requirements_editor.txt
```

## Usage

Run the PDF editor:

```bash
python pdf_editor_app.py
```

### Basic Workflow

1. **Open PDF**: Click "📂 Open PDF" in toolbar or use File menu
2. **Select Text**: Click and drag over text you want to edit
3. **Edit Text**: Click "✏️ Edit Selected Text" and enter new text
4. **Delete Text**: Click "🗑️ Delete Selected Text" to remove text
5. **Save**: Click "💾 Save PDF" to save changes

### Keyboard Shortcuts

- Navigate pages with Previous/Next buttons
- Adjust DPI using the spinbox in toolbar (72-300)

## Technical Details

### Text Editing Process

1. **Parse**: Extract text and bounding boxes from page
2. **Locate**: Find text block containing selection
3. **Extract Properties**: Get font name, size, and color
4. **Replace**: Redact old text and insert new text
5. **Recalculate**: Adjust text width and positioning
6. **Redraw**: Update content stream

### Supported PDF Features

- Text editing in place
- Font preservation (when available)
- Color preservation
- Multi-line text support
- Character-level positioning

## Requirements

- Python 3.7+
- PyMuPDF (fitz) - PDF processing
- PyQt5 - GUI framework
- Pillow - Image handling
- NumPy - Numerical operations

## Limitations

- Complex text layouts may require manual adjustment
- Some custom fonts may fall back to default fonts
- Image editing not supported (text only)
- Form field editing not included

## License

This project is open source and available for educational purposes.
