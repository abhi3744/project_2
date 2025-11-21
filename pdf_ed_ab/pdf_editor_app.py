"""
Adobe-like PDF Editor - Main Application
Complete PDF editor with text selection and editing capabilities
"""
import sys
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QLabel, QScrollArea, 
                             QFileDialog, QInputDialog, QMessageBox, QToolBar,
                             QAction, QSpinBox, QDialog, QLineEdit, QDialogButtonBox)
from PyQt5.QtGui import QPixmap, QImage, QPainter, QPen, QColor, QFont
from PyQt5.QtCore import Qt, QPoint, QRect
import fitz  # PyMuPDF
from PIL import Image
import io

from pdf_renderer import PDFRenderer
from text_hit_tester import TextHitTester
from pdf_text_editor import PDFTextEditor


class EditTextDialog(QDialog):
    """Dialog for editing selected text"""
    
    def __init__(self, old_text, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Text")
        self.setModal(True)
        
        layout = QVBoxLayout()
        
        # Old text label
        layout.addWidget(QLabel(f"Original text: {old_text}"))
        
        # New text input
        layout.addWidget(QLabel("New text:"))
        self.text_edit = QLineEdit()
        self.text_edit.setText(old_text)
        self.text_edit.selectAll()
        layout.addWidget(self.text_edit)
        
        # Buttons
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
        self.setLayout(layout)
        self.text_edit.setFocus()
    
    def get_new_text(self):
        return self.text_edit.text()


class PDFCanvas(QLabel):
    """Custom canvas widget for PDF display and interaction"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_editor = parent
        self.setMouseTracking(True)
        self.selecting = False
        self.selection_start = None
        self.selection_end = None
        self.selected_rect = None
        
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.selecting = True
            self.selection_start = event.pos()
            self.selection_end = event.pos()
            self.update()
    
    def mouseMoveEvent(self, event):
        if self.selecting:
            self.selection_end = event.pos()
            self.update()
    
    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.selecting:
            self.selecting = False
            self.selection_end = event.pos()
            
            # Calculate selection rectangle
            x1 = min(self.selection_start.x(), self.selection_end.x())
            y1 = min(self.selection_start.y(), self.selection_end.y())
            x2 = max(self.selection_start.x(), self.selection_end.x())
            y2 = max(self.selection_start.y(), self.selection_end.y())
            
            if abs(x2 - x1) > 5 and abs(y2 - y1) > 5:  # Minimum selection size
                self.selected_rect = QRect(x1, y1, x2 - x1, y2 - y1)
                if self.parent_editor:
                    self.parent_editor.on_text_selected(x1, y1, x2, y2)
            
            self.update()
    
    def paintEvent(self, event):
        super().paintEvent(event)
        
        if self.selecting and self.selection_start and self.selection_end:
            painter = QPainter(self)
            painter.setPen(QPen(QColor(0, 120, 215), 2, Qt.DashLine))
            painter.setBrush(QColor(0, 120, 215, 30))
            
            x1 = min(self.selection_start.x(), self.selection_end.x())
            y1 = min(self.selection_start.y(), self.selection_end.y())
            width = abs(self.selection_end.x() - self.selection_start.x())
            height = abs(self.selection_end.y() - self.selection_start.y())
            
            painter.drawRect(x1, y1, width, height)
            painter.end()
        elif self.selected_rect:
            painter = QPainter(self)
            painter.setPen(QPen(QColor(0, 120, 215), 2))
            painter.setBrush(QColor(0, 120, 215, 50))
            painter.drawRect(self.selected_rect)
            painter.end()
    
    def clear_selection(self):
        self.selected_rect = None
        self.selection_start = None
        self.selection_end = None
        self.update()


class PDFEditorWindow(QMainWindow):
    """Main PDF Editor Window"""
    
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("Adobe-like PDF Editor")
        self.setGeometry(100, 100, 1200, 800)
        
        # Initialize components
        self.renderer = PDFRenderer(dpi=150)
        self.hit_tester = None
        self.text_editor = None
        self.current_pdf_path = None
        self.current_page = 0
        self.total_pages = 0
        self.selected_text_info = None
        
        # Setup UI
        self.setup_ui()
        
    def setup_ui(self):
        """Setup the user interface"""
        
        # Create central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QVBoxLayout()
        central_widget.setLayout(main_layout)
        
        # Create toolbar
        self.create_toolbar()
        
        # Create status bar
        self.statusBar().showMessage("Ready")
        
        # Create scroll area for PDF display
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setAlignment(Qt.AlignCenter)
        
        # Create canvas for PDF
        self.canvas = PDFCanvas(self)
        self.canvas.setAlignment(Qt.AlignCenter)
        self.canvas.setStyleSheet("background-color: #525252;")
        
        scroll_area.setWidget(self.canvas)
        main_layout.addWidget(scroll_area)
        
        # Bottom control bar
        control_layout = QHBoxLayout()
        
        self.page_label = QLabel("No PDF loaded")
        control_layout.addWidget(self.page_label)
        
        control_layout.addStretch()
        
        self.prev_btn = QPushButton("◄ Previous")
        self.prev_btn.clicked.connect(self.prev_page)
        self.prev_btn.setEnabled(False)
        control_layout.addWidget(self.prev_btn)
        
        self.next_btn = QPushButton("Next ►")
        self.next_btn.clicked.connect(self.next_page)
        self.next_btn.setEnabled(False)
        control_layout.addWidget(self.next_btn)
        
        main_layout.addLayout(control_layout)
        
    def create_toolbar(self):
        """Create application toolbar"""
        toolbar = QToolBar("Main Toolbar")
        self.addToolBar(toolbar)
        
        # Open PDF action
        open_action = QAction("📂 Open PDF", self)
        open_action.triggered.connect(self.open_pdf)
        toolbar.addAction(open_action)
        
        # Save PDF action
        self.save_action = QAction("💾 Save PDF", self)
        self.save_action.triggered.connect(self.save_pdf)
        self.save_action.setEnabled(False)
        toolbar.addAction(self.save_action)
        
        # Save As action
        self.save_as_action = QAction("💾 Save As...", self)
        self.save_as_action.triggered.connect(self.save_pdf_as)
        self.save_as_action.setEnabled(False)
        toolbar.addAction(self.save_as_action)
        
        toolbar.addSeparator()
        
        # Edit text action
        self.edit_action = QAction("✏️ Edit Selected Text", self)
        self.edit_action.triggered.connect(self.edit_selected_text)
        self.edit_action.setEnabled(False)
        toolbar.addAction(self.edit_action)
        
        # Delete text action
        self.delete_action = QAction("🗑️ Delete Selected Text", self)
        self.delete_action.triggered.connect(self.delete_selected_text)
        self.delete_action.setEnabled(False)
        toolbar.addAction(self.delete_action)
        
        toolbar.addSeparator()
        
        # Zoom controls
        toolbar.addWidget(QLabel("  DPI: "))
        self.dpi_spinbox = QSpinBox()
        self.dpi_spinbox.setRange(72, 300)
        self.dpi_spinbox.setValue(150)
        self.dpi_spinbox.setSingleStep(10)
        self.dpi_spinbox.valueChanged.connect(self.change_dpi)
        toolbar.addWidget(self.dpi_spinbox)
        
    def open_pdf(self):
        """Open a PDF file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Open PDF File",
            "",
            "PDF Files (*.pdf)"
        )
        
        if file_path:
            try:
                # Load PDF
                self.total_pages = self.renderer.load_pdf(file_path)
                self.current_pdf_path = file_path
                self.current_page = 0
                
                # Initialize text editor
                self.text_editor = PDFTextEditor(self.renderer.document)
                
                # Initialize hit tester
                self.hit_tester = TextHitTester(self.renderer.zoom)
                
                # Enable controls
                self.save_action.setEnabled(True)
                self.save_as_action.setEnabled(True)
                self.prev_btn.setEnabled(True)
                self.next_btn.setEnabled(True)
                
                # Display first page
                self.display_page(0)
                
                self.statusBar().showMessage(f"Loaded: {file_path}")
                
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to open PDF: {str(e)}")
    
    def display_page(self, page_num):
        """Display a specific page"""
        if page_num < 0 or page_num >= self.total_pages:
            return
        
        try:
            # Render page
            img = self.renderer.render_page(page_num)
            
            # Convert PIL image to QPixmap
            img_byte_arr = io.BytesIO()
            img.save(img_byte_arr, format='PNG')
            img_byte_arr.seek(0)
            
            qimage = QImage.fromData(img_byte_arr.read())
            pixmap = QPixmap.fromImage(qimage)
            
            # Display on canvas
            self.canvas.setPixmap(pixmap)
            self.canvas.clear_selection()
            
            # Extract text positions
            page = self.renderer.document[page_num]
            self.hit_tester.set_zoom(self.renderer.zoom)
            self.hit_tester.extract_text_with_positions(page)
            
            # Update page label
            self.current_page = page_num
            self.page_label.setText(f"Page {page_num + 1} of {self.total_pages}")
            
            # Update button states
            self.prev_btn.setEnabled(page_num > 0)
            self.next_btn.setEnabled(page_num < self.total_pages - 1)
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to display page: {str(e)}")
    
    def prev_page(self):
        """Go to previous page"""
        if self.current_page > 0:
            self.display_page(self.current_page - 1)
    
    def next_page(self):
        """Go to next page"""
        if self.current_page < self.total_pages - 1:
            self.display_page(self.current_page + 1)
    
    def change_dpi(self, dpi):
        """Change rendering DPI"""
        if self.renderer.document:
            self.renderer.set_dpi(dpi)
            self.hit_tester.set_zoom(self.renderer.zoom)
            self.display_page(self.current_page)
    
    def on_text_selected(self, x1, y1, x2, y2):
        """Handle text selection"""
        if not self.hit_tester:
            return
        
        # Get selected characters
        selected_chars = self.hit_tester.select_text_range(x1, y1, x2, y2)
        
        if selected_chars:
            # Extract selected text
            selected_text = ''.join([c["char"] for c in selected_chars])
            
            # Get bounding box in PDF coordinates
            if selected_chars:
                min_x = min(c["bbox"][0] for c in selected_chars)
                min_y = min(c["bbox"][1] for c in selected_chars)
                max_x = max(c["bbox"][2] for c in selected_chars)
                max_y = max(c["bbox"][3] for c in selected_chars)
                
                self.selected_text_info = {
                    "text": selected_text,
                    "rect": fitz.Rect(min_x, min_y, max_x, max_y),
                    "chars": selected_chars
                }
                
                # Enable edit/delete buttons
                self.edit_action.setEnabled(True)
                self.delete_action.setEnabled(True)
                
                self.statusBar().showMessage(f"Selected: '{selected_text}'")
    
    def edit_selected_text(self):
        """Edit the selected text"""
        if not self.selected_text_info:
            return
        
        dialog = EditTextDialog(self.selected_text_info["text"], self)
        
        if dialog.exec_() == QDialog.Accepted:
            new_text = dialog.get_new_text()
            
            if new_text != self.selected_text_info["text"]:
                try:
                    # Get current page
                    page = self.renderer.document[self.current_page]
                    
                    # Replace text
                    success = self.text_editor.edit_text_at_rect(
                        page,
                        self.selected_text_info["rect"],
                        new_text
                    )
                    
                    if success:
                        # Refresh display
                        self.display_page(self.current_page)
                        self.statusBar().showMessage("Text edited successfully")
                    else:
                        QMessageBox.warning(self, "Warning", "Failed to edit text")
                    
                except Exception as e:
                    QMessageBox.critical(self, "Error", f"Failed to edit text: {str(e)}")
            
            # Clear selection
            self.selected_text_info = None
            self.edit_action.setEnabled(False)
            self.delete_action.setEnabled(False)
    
    def delete_selected_text(self):
        """Delete the selected text"""
        if not self.selected_text_info:
            return
        
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Delete selected text: '{self.selected_text_info['text']}'?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                # Get current page
                page = self.renderer.document[self.current_page]
                
                # Delete text by redacting
                page.add_redact_annot(self.selected_text_info["rect"], fill=(1, 1, 1))
                page.apply_redactions()
                
                # Refresh display
                self.display_page(self.current_page)
                self.statusBar().showMessage("Text deleted successfully")
                
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to delete text: {str(e)}")
        
        # Clear selection
        self.selected_text_info = None
        self.edit_action.setEnabled(False)
        self.delete_action.setEnabled(False)
    
    def save_pdf(self):
        """Save PDF to current file"""
        if not self.current_pdf_path or not self.renderer.document:
            return
        
        try:
            self.renderer.document.save(self.current_pdf_path, incremental=True, encryption=fitz.PDF_ENCRYPT_KEEP)
            self.statusBar().showMessage(f"Saved: {self.current_pdf_path}")
            QMessageBox.information(self, "Success", "PDF saved successfully!")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save PDF: {str(e)}")
    
    def save_pdf_as(self):
        """Save PDF as new file"""
        if not self.renderer.document:
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save PDF As",
            "",
            "PDF Files (*.pdf)"
        )
        
        if file_path:
            try:
                self.renderer.document.save(file_path)
                self.current_pdf_path = file_path
                self.statusBar().showMessage(f"Saved as: {file_path}")
                QMessageBox.information(self, "Success", "PDF saved successfully!")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save PDF: {str(e)}")
    
    def closeEvent(self, event):
        """Handle window close event"""
        if self.renderer.document:
            self.renderer.close_pdf()
        event.accept()


def main():
    """Main application entry point"""
    app = QApplication(sys.argv)
    
    # Set application style
    app.setStyle('Fusion')
    
    # Create and show main window
    window = PDFEditorWindow()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
