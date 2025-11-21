import React, { useState, useRef } from 'react';
import axios from 'axios';
import './App.css';

function App() {
  const [docId, setDocId] = useState(null);
  const [totalPages, setTotalPages] = useState(0);
  const [currentPage, setCurrentPage] = useState(0);
  const [elements, setElements] = useState([]);
  const [pageWidth, setPageWidth] = useState(612);
  const [pageHeight, setPageHeight] = useState(792);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState('');
  const [hasChanges, setHasChanges] = useState(false);
  const [zoom, setZoom] = useState(1.0);
  const [selectedElement, setSelectedElement] = useState(null);
  const [showFormatToolbar, setShowFormatToolbar] = useState(false);
  const [selectedRange, setSelectedRange] = useState(null);
  const [inlineFormats, setInlineFormats] = useState({});
  
  const fileInputRef = useRef(null);

  // Upload PDF
  const handleFileUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    setLoading(true);
    setMessage('Uploading PDF...');

    try {
      const response = await axios.post('/api/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      setDocId(response.data.doc_id);
      setTotalPages(response.data.total_pages);
      setCurrentPage(0);
      setMessage(`Loaded: ${response.data.filename}`);
      
      // Load first page
      loadPage(response.data.doc_id, 0);
    } catch (error) {
      setMessage(`Error: ${error.response?.data?.error || error.message}`);
    } finally {
      setLoading(false);
    }
  };

  // Load page content (all elements)
  const loadPage = async (doc, pageNum) => {
    if (!doc) return;

    setLoading(true);
    setMessage(`Loading page ${pageNum + 1}...`);
    setHasChanges(false);

    try {
      const response = await axios.get(`/api/extract-page-content/${doc}/${pageNum}`);
      
      setElements(response.data.elements || []);
      setPageWidth(response.data.width);
      setPageHeight(response.data.height);

      setCurrentPage(pageNum);
      setMessage(`Page ${pageNum + 1} of ${totalPages} - Click on text to edit`);
    } catch (error) {
      setMessage(`Error: ${error.response?.data?.error || error.message}`);
    } finally {
      setLoading(false);
    }
  };

  // Handle text changes
  const handleTextChange = (elementId, newText) => {
    console.log('Text changed:', elementId, 'New text:', newText);
    const updatedElements = elements.map(el => {
      if (el.id === elementId && el.type === 'text') {
        return { ...el, text: newText, modified: true };
      }
      return el;
    });
    setElements(updatedElements);
    setHasChanges(true);
  };

  // Handle formatting changes
  const handleFormatChange = async (elementId, formatKey, value) => {
    if (selectedRange && selectedRange.elementId === elementId && selectedRange.start !== selectedRange.end) {
      // Apply formatting to selected text portion
      const element = elements.find(el => el.id === elementId);
      if (element) {
        // Get or initialize the formattedRanges array
        const formattedRanges = element.formattedRanges || [];
        
        // Check if there's an existing range that overlaps
        let rangeUpdated = false;
        const updatedRanges = formattedRanges.map(range => {
          if (range.start === selectedRange.start && range.end === selectedRange.end) {
            rangeUpdated = true;
            return { ...range, [formatKey]: value };
          }
          return range;
        });
        
        // If no existing range, add a new one
        if (!rangeUpdated) {
          updatedRanges.push({
            start: selectedRange.start,
            end: selectedRange.end,
            [formatKey]: value
          });
        }
        
        // Update the element
        const updatedElements = elements.map(el => {
          if (el.id === elementId) {
            return { ...el, formattedRanges: updatedRanges, modified: true };
          }
          return el;
        });
        
        setElements(updatedElements);
        setHasChanges(true);
        
        // Auto-save after a short delay
        setTimeout(() => saveChanges(elementId), 100);
      }
    } else {
      // Apply formatting to entire element
      const updatedElements = elements.map(el => {
        if (el.id === elementId && el.type === 'text') {
          return { ...el, [formatKey]: value, modified: true };
        }
        return el;
      });
      setElements(updatedElements);
      setHasChanges(true);
      
      // Auto-save formatting changes immediately
      setTimeout(() => saveChanges(elementId), 100);
    }
  };

  // Generate formatted HTML for contentEditable
  const generateFormattedHTML = (element) => {
    if (!element.formattedRanges || element.formattedRanges.length === 0) {
      return element.text;
    }
    
    const text = element.text;
    const ranges = [...element.formattedRanges].sort((a, b) => a.start - b.start);
    let html = '';
    let lastIndex = 0;
    
    ranges.forEach(range => {
      // Add unformatted text before this range
      if (range.start > lastIndex) {
        html += text.substring(lastIndex, range.start);
      }
      
      // Add formatted text
      const formattedText = text.substring(range.start, range.end);
      let style = '';
      
      if (range.size) style += `font-size: ${range.size}px; `;
      if (range.color) style += `color: ${range.color}; `;
      if (range.flags !== undefined) {
        if (range.flags & 0x10) style += 'font-weight: bold; ';
        if (range.flags & 0x2) style += 'font-style: italic; ';
      }
      
      html += `<span style="${style}">${formattedText}</span>`;
      lastIndex = range.end;
    });
    
    // Add any remaining unformatted text
    if (lastIndex < text.length) {
      html += text.substring(lastIndex);
    }
    
    return html;
  };

  // Handle element selection
  const handleElementFocus = (elementId) => {
    setSelectedElement(elementId);
    setShowFormatToolbar(true);
  };

  // Handle text selection within element
  const handleTextSelection = (elementId) => {
    const selection = window.getSelection();
    if (selection.rangeCount > 0) {
      const range = selection.getRangeAt(0);
      const selectedText = range.toString();
      
      if (selectedText.length > 0) {
        // Get the full text of the element
        const element = elements.find(el => el.id === elementId);
        if (element) {
          const fullText = element.text;
          const start = range.startOffset;
          const end = range.endOffset;
          
          setSelectedRange({ elementId, start, end });
          setShowFormatToolbar(true);
        }
      } else {
        // No text selected, clear selection range but keep toolbar if element is focused
        setSelectedRange(null);
      }
    }
  };

  // Handle element blur
  const handleElementBlur = (elementId) => {
    saveChanges(elementId);
    // Don't hide toolbar immediately - give time for toolbar clicks
    setTimeout(() => {
      // Only hide if no element is focused
      if (document.activeElement.tagName !== 'INPUT' || document.activeElement.type !== 'text') {
        setShowFormatToolbar(false);
        setSelectedElement(null);
      }
    }, 150);
  };

  // Auto-save text changes
  const saveChanges = async (elementId) => {
    const element = elements.find(el => el.id === elementId);
    if (!element || !element.modified || element.type !== 'text') return;

    console.log('Saving text:', element.text, 'for element:', elementId);

    try {
      // Send formatted ranges if they exist, backend will handle them
      await axios.post(`/api/edit-text/${docId}/${currentPage}`, {
        bbox: element.bbox,
        new_text: element.text,
        font_size: element.size,
        color: element.color,
        flags: element.flags || 0,
        formatted_ranges: element.formattedRanges || []
      });

      const updatedElements = elements.map(el => {
        if (el.id === elementId) {
          return { ...el, modified: false };
        }
        return el;
      });
      setElements(updatedElements);
      
      const stillHasChanges = updatedElements.some(el => el.type === 'text' && el.modified);
      setHasChanges(stillHasChanges);
      
      if (!stillHasChanges) {
        setMessage(`Page ${currentPage + 1} saved`);
      }
    } catch (error) {
      setMessage(`Error saving: ${error.response?.data?.error || error.message}`);
    }
  };



  // Save PDF
  const handleSavePDF = async () => {
    if (!docId) return;

    setLoading(true);
    setMessage('Saving PDF...');

    try {
      const response = await axios.post(`/api/save/${docId}`);
      setMessage(response.data.message);
      
      // Download
      window.open(`/api/download/${docId}`, '_blank');
    } catch (error) {
      setMessage(`Error: ${error.response?.data?.error || error.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="App">
      {/* Header */}
      <header className="header">
        <h1>📄 Text-Based PDF Editor</h1>
        <div className="header-controls">
          <input
            type="file"
            ref={fileInputRef}
            onChange={handleFileUpload}
            accept=".pdf"
            style={{ display: 'none' }}
          />
          <button onClick={() => fileInputRef.current.click()} className="btn btn-primary">
            📂 Open PDF
          </button>
          {docId && (
            <>
              <button onClick={handleSavePDF} className="btn btn-success">
                💾 Download Edited PDF
              </button>
              <div style={{ marginLeft: '20px', color: 'white', display: 'flex', alignItems: 'center' }}>
                Zoom: 
                <button onClick={() => setZoom(z => Math.max(0.5, z - 0.25))} className="btn btn-sm" style={{marginLeft: '5px'}}>-</button>
                <span style={{margin: '0 10px'}}>{Math.round(zoom * 100)}%</span>
                <button onClick={() => setZoom(z => Math.min(3, z + 0.25))} className="btn btn-sm">+</button>
              </div>
            </>
          )}
        </div>
      </header>

      {/* Instructions */}
      {docId && (
        <div className="toolbar">
          <div className="instructions">
            💡 <strong>Text-Based Editor:</strong> Click on any text block to edit it directly. 
            Changes save automatically when you click outside. {hasChanges && <span style={{color: '#ff6b6b'}}>⚠️ Unsaved changes</span>}
          </div>
          
          {/* Formatting Toolbar */}
          {showFormatToolbar && selectedElement && (() => {
            const element = elements.find(el => el.id === selectedElement);
            if (!element) return null;
            
            const hasSelection = selectedRange && selectedRange.elementId === selectedElement;
            
            return (
              <div 
                className="format-toolbar" 
                onMouseDown={(e) => e.preventDefault()}
                style={{
                  display: 'flex',
                  gap: '15px',
                  alignItems: 'center',
                  padding: '10px',
                  background: '#f8f9fa',
                  borderTop: '1px solid #dee2e6',
                  flexWrap: 'wrap'
                }}>
                {hasSelection && (
                  <span style={{color: '#0066cc', fontWeight: 'bold', fontSize: '12px'}}>
                    Formatting Selection
                  </span>
                )}
                <label style={{display: 'flex', alignItems: 'center', gap: '5px'}}>
                  <strong>Font Size:</strong>
                  <input
                    type="number"
                    value={Math.round(element.size)}
                    onChange={(e) => handleFormatChange(selectedElement, 'size', parseFloat(e.target.value))}
                    style={{ width: '60px', padding: '4px' }}
                    min="8"
                    max="72"
                  />
                </label>
                
                <label style={{display: 'flex', alignItems: 'center', gap: '5px'}}>
                  <strong>Color:</strong>
                  <input
                    type="color"
                    value={element.color || '#000000'}
                    onChange={(e) => handleFormatChange(selectedElement, 'color', e.target.value)}
                    style={{ width: '50px', height: '30px' }}
                  />
                </label>
                
                <label style={{display: 'flex', alignItems: 'center', gap: '5px'}}>
                  <input
                    type="checkbox"
                    checked={(element.flags & 0x10) !== 0}
                    onChange={(e) => {
                      const newFlags = e.target.checked ? (element.flags | 0x10) : (element.flags & ~0x10);
                      handleFormatChange(selectedElement, 'flags', newFlags);
                    }}
                  />
                  <strong>Bold</strong>
                </label>
                
                <label style={{display: 'flex', alignItems: 'center', gap: '5px'}}>
                  <input
                    type="checkbox"
                    checked={(element.flags & 0x2) !== 0}
                    onChange={(e) => {
                      const newFlags = e.target.checked ? (element.flags | 0x2) : (element.flags & ~0x2);
                      handleFormatChange(selectedElement, 'flags', newFlags);
                    }}
                  />
                  <strong>Italic</strong>
                </label>
              </div>
            );
          })()}
        </div>
      )}

      {/* Main Content */}
      <main className="main-content" style={{ background: '#e5e5e5', overflowY: 'auto' }}>
        {!docId ? (
          <div className="welcome">
            <h2>Welcome to Text-Based PDF Editor</h2>
            <p>Click "Open PDF" to get started</p>
            <p>Features:</p>
            <ul>
              <li>✓ View PDF as editable text blocks</li>
              <li>✓ Click any text to edit directly</li>
              <li>✓ Auto-save changes</li>
              <li>✓ Maintain original formatting and position</li>
              <li>✓ Download edited PDF</li>
            </ul>
          </div>
        ) : (
          <div className="pdf-text-editor">
            {/* PDF Page Container */}
            <div 
              className="pdf-page"
              style={{
                width: `${pageWidth * zoom}px`,
                height: `${pageHeight * zoom}px`,
                maxWidth: `${pageWidth * zoom}px`,
                background: 'white',
                margin: '20px auto',
                boxShadow: '0 4px 20px rgba(0,0,0,0.3)',
                position: 'relative',
                overflow: 'hidden',
                boxSizing: 'border-box'
              }}
            >
              {/* SVG Layer for paths/shapes */}
              <svg
                width={pageWidth * zoom}
                height={pageHeight * zoom}
                style={{
                  position: 'absolute',
                  top: 0,
                  left: 0,
                  pointerEvents: 'none',
                  zIndex: 1
                }}
              >
                {elements.filter(el => el.type === 'path').map(path => (
                  <path
                    key={path.id}
                    d={path.path}
                    stroke={path.stroke}
                    fill={path.fill}
                    strokeWidth={path.strokeWidth * zoom}
                    transform={`scale(${zoom})`}
                    style={{ transformOrigin: '0 0' }}
                  />
                ))}
              </svg>
              
              {/* Images */}
              {elements.filter(el => el.type === 'image').map(img => (
                <img
                  key={img.id}
                  src={img.src}
                  alt="PDF Image"
                  style={{
                    position: 'absolute',
                    left: `${img.bbox[0] * zoom}px`,
                    top: `${img.bbox[1] * zoom}px`,
                    width: `${(img.bbox[2] - img.bbox[0]) * zoom}px`,
                    height: `${(img.bbox[3] - img.bbox[1]) * zoom}px`,
                    zIndex: 2
                  }}
                />
              ))}
              
              {/* Editable Text Elements - MS Word style with inline formatting */}
              {elements.filter(el => el.type === 'text').map((element) => (
                <div
                  key={element.id}
                  contentEditable
                  suppressContentEditableWarning
                  onInput={(e) => handleTextChange(element.id, e.currentTarget.textContent)}
                  onMouseUp={() => handleTextSelection(element.id)}
                  onKeyUp={() => handleTextSelection(element.id)}
                  onFocus={() => handleElementFocus(element.id)}
                  onBlur={() => handleElementBlur(element.id)}
                  style={{
                    position: 'absolute',
                    left: `${element.bbox[0] * zoom}px`,
                    top: `${element.bbox[1] * zoom}px`,
                    minWidth: `${Math.max(100, element.text.length * element.size * zoom * 0.6)}px`,
                    fontSize: `${element.size * zoom}px`,
                    fontFamily: element.font || 'Arial',
                    color: element.color || '#000000',
                    fontWeight: (element.flags & 0x10) ? 'bold' : 'normal',
                    fontStyle: (element.flags & 0x2) ? 'italic' : 'normal',
                    cursor: 'text',
                    outline: 'none',
                    border: element.modified ? '1px solid #0066cc' : '1px solid transparent',
                    background: element.modified ? 'rgba(173, 216, 230, 0.2)' : 'transparent',
                    padding: '2px 4px',
                    margin: '0',
                    lineHeight: '1.2',
                    zIndex: 10,
                    direction: 'ltr',
                    textAlign: 'left',
                    whiteSpace: 'pre'
                  }}
                  onMouseEnter={(e) => {
                    if (!element.modified) {
                      e.currentTarget.style.background = 'rgba(255, 255, 0, 0.1)';
                    }
                  }}
                  onMouseLeave={(e) => {
                    if (!element.modified) {
                      e.currentTarget.style.background = 'transparent';
                    }
                  }}
                  dangerouslySetInnerHTML={{ __html: generateFormattedHTML(element) }}
                />
              ))}
            </div>
          </div>
        )}
      </main>

      {/* Footer / Status Bar */}
      {docId && (
        <footer className="footer">
          <div className="page-controls">
            <button 
              onClick={() => loadPage(docId, currentPage - 1)}
              disabled={currentPage === 0 || loading}
              className="btn btn-sm"
            >
              ◄ Previous
            </button>
            <span className="page-info">
              Page {currentPage + 1} of {totalPages}
            </span>
            <button 
              onClick={() => loadPage(docId, currentPage + 1)}
              disabled={currentPage >= totalPages - 1 || loading}
              className="btn btn-sm"
            >
              Next ►
            </button>
          </div>
          <div className="status-message">
            {loading ? '⏳ ' : ''}{message}
          </div>
        </footer>
      )}

    </div>
  );
}

export default App;
