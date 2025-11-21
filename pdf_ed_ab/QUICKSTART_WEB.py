#!/usr/bin/env python
"""
Quick Start Script for Web-Based PDF Editor
"""

print("""
╔═══════════════════════════════════════════════════════════════╗
║       Adobe-like PDF Editor - Web Version Quick Start       ║
╚═══════════════════════════════════════════════════════════════╝

🚀 INSTALLATION
────────────────────────────────────────────────────────────────

Step 1: Install Python Dependencies
    pip install -r flask_requirements.txt

Step 2: Install Frontend Dependencies
    cd frontend
    npm install
    cd ..


🎮 RUNNING THE APPLICATION
────────────────────────────────────────────────────────────────

OPTION A: Development Mode (Recommended)
─────────────────────────────────────────

Terminal 1 - Backend:
    python app_flask.py
    (Runs on http://localhost:5000)

Terminal 2 - Frontend:
    cd frontend
    npm start
    (Opens http://localhost:3000)


OPTION B: Production Mode
──────────────────────────

Step 1: Build Frontend
    cd frontend
    npm run build
    cd ..

Step 2: Run Application
    python app_flask.py
    (Open http://localhost:5000)


📖 USING THE EDITOR
────────────────────────────────────────────────────────────────

1. Click "📂 Open PDF" to upload a PDF file
2. Click and drag to select text on the page
3. Click "✏️ Edit Text" to modify selected text
4. Click "🗑️ Delete Text" to remove text
5. Use DPI dropdown for quality adjustment (72-300)
6. Navigate pages with Previous/Next buttons
7. Click "💾 Save PDF" to download edited version


✨ FEATURES
────────────────────────────────────────────────────────────────

✓ Modern web-based interface (React + Flask)
✓ No desktop installation required
✓ High-quality PDF rendering
✓ Visual text selection with mouse
✓ In-place text editing with font preservation
✓ Text deletion
✓ Multi-page navigation
✓ Adjustable DPI (72-300)
✓ Download edited PDFs
✓ Responsive design


🏗️ ARCHITECTURE
────────────────────────────────────────────────────────────────

Backend (Flask):
• app_flask.py         - REST API server
• pdf_renderer.py      - Renders PDF to bitmap
• text_hit_tester.py   - Maps mouse to text
• pdf_text_editor.py   - Edits content streams

Frontend (React):
• App.js               - Main UI component
• App.css              - Modern styling
• Canvas-based PDF display
• Mouse-based text selection


📡 API ENDPOINTS
────────────────────────────────────────────────────────────────

POST   /api/upload                - Upload PDF
GET    /api/render/:id/:page      - Render page
GET    /api/extract-text/:id/:page - Extract text positions
POST   /api/edit-text/:id/:page   - Edit text
POST   /api/delete-text/:id/:page - Delete text
POST   /api/save/:id              - Save PDF
GET    /api/download/:id          - Download PDF


🐛 TROUBLESHOOTING
────────────────────────────────────────────────────────────────

Port 5000 already in use:
    netstat -ano | findstr :5000
    taskkill /PID <PID> /F

Frontend won't start:
    cd frontend
    rm -rf node_modules
    npm install

PDF won't load:
    • Check file is valid PDF
    • Max file size: 50MB
    • Check browser console


For detailed documentation, see WEB_EDITOR_README.md
""")

if __name__ == "__main__":
    import sys
    import subprocess
    import os
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "--backend":
            print("\n🚀 Starting Flask backend...")
            subprocess.run([sys.executable, "app_flask.py"])
        elif sys.argv[1] == "--frontend":
            print("\n🚀 Starting React frontend...")
            os.chdir("frontend")
            subprocess.run(["npm", "start"], shell=True)
        elif sys.argv[1] == "--install":
            print("\n📦 Installing dependencies...")
            print("\n1. Installing Python packages...")
            subprocess.run([sys.executable, "-m", "pip", "install", "-r", "flask_requirements.txt"])
            print("\n2. Installing Node packages...")
            os.chdir("frontend")
            subprocess.run(["npm", "install"], shell=True)
            print("\n✅ Installation complete!")
    else:
        print("\nUsage:")
        print("  python QUICKSTART_WEB.py --install   : Install all dependencies")
        print("  python QUICKSTART_WEB.py --backend   : Start Flask backend")
        print("  python QUICKSTART_WEB.py --frontend  : Start React frontend")
