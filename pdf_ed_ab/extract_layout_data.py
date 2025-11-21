"""
Utility script to extract structured layout data from PDF analysis results
"""
import json
import os
from pdf_layout_analyzer import PDFLayoutAnalyzer


def extract_layout_json(pdf_path, output_json='layout_structure.json'):
    """
    Extract layout structure and save as JSON
    
    Args:
        pdf_path: Path to PDF file
        output_json: Output JSON file path
    """
    # Initialize analyzer
    analyzer = PDFLayoutAnalyzer(
        model_path='doclayout_yolo_docstructbench_imgsz1024.onnx',
        confidence_threshold=0.25,
        iou_threshold=0.45
    )
    
    # Analyze PDF (no visualization output)
    print(f"Analyzing {pdf_path}...")
    results = analyzer.analyze_pdf(pdf_path, output_dir='temp_results', dpi=150)
    
    # Convert to structured JSON
    layout_data = {
        'pdf_file': pdf_path,
        'total_pages': len(results),
        'pages': []
    }
    
    for page_key in sorted(results.keys()):
        page_data = results[page_key]
        detections = page_data['detections']
        
        # Sort detections by vertical position (top to bottom)
        sorted_detections = sorted(detections, key=lambda x: x['bbox'][1])
        
        page_info = {
            'page_number': int(page_key.split('_')[1]),
            'total_elements': len(detections),
            'elements': []
        }
        
        # Group by element type
        element_counts = {}
        
        for det in sorted_detections:
            class_name = det['class_name']
            element_counts[class_name] = element_counts.get(class_name, 0) + 1
            
            element = {
                'type': class_name,
                'confidence': round(det['confidence'], 3),
                'bounding_box': {
                    'x1': det['bbox'][0],
                    'y1': det['bbox'][1],
                    'x2': det['bbox'][2],
                    'y2': det['bbox'][3],
                    'width': det['bbox'][2] - det['bbox'][0],
                    'height': det['bbox'][3] - det['bbox'][1]
                },
                'position': {
                    'top': det['bbox'][1],
                    'left': det['bbox'][0]
                }
            }
            page_info['elements'].append(element)
        
        page_info['element_counts'] = element_counts
        layout_data['pages'].append(page_info)
    
    # Save to JSON
    with open(output_json, 'w', encoding='utf-8') as f:
        json.dump(layout_data, f, indent=2)
    
    print(f"\n✓ Layout structure saved to: {output_json}")
    
    # Print summary
    print("\n" + "="*60)
    print("LAYOUT SUMMARY")
    print("="*60)
    
    all_element_counts = {}
    for page in layout_data['pages']:
        for elem_type, count in page['element_counts'].items():
            all_element_counts[elem_type] = all_element_counts.get(elem_type, 0) + count
    
    print(f"\nTotal Pages: {layout_data['total_pages']}")
    print(f"\nElement Distribution:")
    for elem_type, count in sorted(all_element_counts.items(), key=lambda x: x[1], reverse=True):
        print(f"  {elem_type}: {count}")
    
    return layout_data


def generate_layout_report(json_file='layout_structure.json', output_file='layout_report.txt'):
    """
    Generate a human-readable layout report from JSON
    
    Args:
        json_file: Input JSON file
        output_file: Output text report file
    """
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("="*70 + "\n")
        f.write(f"PDF LAYOUT ANALYSIS REPORT\n")
        f.write("="*70 + "\n\n")
        f.write(f"Document: {data['pdf_file']}\n")
        f.write(f"Total Pages: {data['total_pages']}\n\n")
        
        for page in data['pages']:
            f.write("-"*70 + "\n")
            f.write(f"PAGE {page['page_number']}\n")
            f.write("-"*70 + "\n")
            f.write(f"Total Elements: {page['total_elements']}\n\n")
            
            f.write("Element Counts:\n")
            for elem_type, count in sorted(page['element_counts'].items()):
                f.write(f"  • {elem_type}: {count}\n")
            
            f.write("\nElements (top to bottom):\n")
            for idx, elem in enumerate(page['elements'], 1):
                f.write(f"\n  {idx}. {elem['type'].upper()}\n")
                f.write(f"     Confidence: {elem['confidence']:.2%}\n")
                f.write(f"     Position: (x={elem['position']['left']}, y={elem['position']['top']})\n")
                f.write(f"     Size: {elem['bounding_box']['width']}x{elem['bounding_box']['height']}px\n")
            
            f.write("\n")
    
    print(f"✓ Layout report saved to: {output_file}")


if __name__ == '__main__':
    # Extract layout as JSON
    layout_data = extract_layout_json('sample-report.pdf')
    
    # Generate text report
    generate_layout_report()
    
    print("\nDone! Check the following files:")
    print("  • layout_structure.json - Structured layout data")
    print("  • layout_report.txt - Human-readable report")
    print("  • layout_results/ - Annotated images")
