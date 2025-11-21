#!/usr/bin/env python
"""
Quick Start Script for Adobe-like PDF Editor
"""

print("""
╔═══════════════════════════════════════════════════════════════╗
║          Adobe-like PDF Editor - Quick Start Guide          ║
╚═══════════════════════════════════════════════════════════════╝

Step 1: Install Dependencies
-----------------------------
Run: pip install -r requirements_editor.txt

Step 2: Launch the Editor
-----------------------------
Run: python pdf_editor_app.py

Step 3: Using the Editor
-----------------------------
1. Click "📂 Open PDF" to load a PDF file
2. Click and drag to select text
3. Click "✏️ Edit Selected Text" to modify text
4. Click "🗑️ Delete Selected Text" to remove text
5. Click "💾 Save PDF" to save changes

Features:
-----------------------------
✓ High-quality PDF rendering (configurable DPI)
✓ Text selection with bounding box detection
✓ In-place text editing with font preservation
✓ Content stream manipulation (BT/ET, Tm, Tf, Tj)
✓ Multi-page navigation
✓ Save and Save As functionality

Architecture Components:
-----------------------------
• pdf_renderer.py       - Renders PDF pages to bitmap
• text_hit_tester.py    - Maps mouse clicks to text
• pdf_text_editor.py    - Edits PDF content streams
• pdf_editor_app.py     - Main GUI application

For more details, see PDF_EDITOR_README.md
""")

if __name__ == "__main__":
    import sys
    
    # Check if user wants to run the editor
    if len(sys.argv) > 1 and sys.argv[1] == "--run":
        print("\nLaunching PDF Editor...")
        import subprocess
        subprocess.run([sys.executable, "pdf_editor_app.py"])
    else:
        print("\nTip: Run 'python QUICKSTART_EDITOR.py --run' to launch the editor directly")
