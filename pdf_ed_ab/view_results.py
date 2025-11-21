"""
Simple viewer to display analyzed PDF layout pages
"""
import cv2
import os
import sys


def view_results(results_dir='layout_results'):
    """
    Display layout analysis results page by page
    
    Args:
        results_dir: Directory containing result images
    """
    if not os.path.exists(results_dir):
        print(f"Error: Results directory not found: {results_dir}")
        print("Run pdf_layout_analyzer.py first to analyze the PDF.")
        return
    
    # Get all result images
    image_files = sorted([
        f for f in os.listdir(results_dir) 
        if f.endswith(('.jpg', '.png'))
    ])
    
    if not image_files:
        print(f"No result images found in {results_dir}")
        return
    
    print(f"Found {len(image_files)} analyzed pages")
    print("\nControls:")
    print("  • Press RIGHT ARROW or SPACE to go to next page")
    print("  • Press LEFT ARROW to go to previous page")
    print("  • Press 'q' or ESC to quit")
    print("  • Press 's' to save current view\n")
    
    current_idx = 0
    
    while True:
        # Load current image
        img_path = os.path.join(results_dir, image_files[current_idx])
        image = cv2.imread(img_path)
        
        if image is None:
            print(f"Error loading image: {img_path}")
            current_idx = (current_idx + 1) % len(image_files)
            continue
        
        # Resize if too large
        max_height = 900
        h, w = image.shape[:2]
        if h > max_height:
            scale = max_height / h
            new_w = int(w * scale)
            new_h = int(h * scale)
            image = cv2.resize(image, (new_w, new_h))
        
        # Add page info overlay
        page_info = f"Page {current_idx + 1}/{len(image_files)} - {image_files[current_idx]}"
        cv2.putText(
            image,
            page_info,
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 255),
            2
        )
        cv2.putText(
            image,
            page_info,
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 0, 0),
            1
        )
        
        # Display
        cv2.imshow('PDF Layout Analysis - Press Q to quit', image)
        
        # Wait for key press
        key = cv2.waitKey(0) & 0xFF
        
        if key == ord('q') or key == 27:  # 'q' or ESC
            break
        elif key == 83 or key == 32:  # Right arrow or Space
            current_idx = (current_idx + 1) % len(image_files)
        elif key == 81:  # Left arrow
            current_idx = (current_idx - 1) % len(image_files)
        elif key == ord('s'):
            save_path = f"saved_view_{current_idx + 1}.jpg"
            cv2.imwrite(save_path, cv2.imread(img_path))
            print(f"Saved to {save_path}")
    
    cv2.destroyAllWindows()


if __name__ == '__main__':
    results_dir = 'layout_results'
    
    if len(sys.argv) > 1:
        results_dir = sys.argv[1]
    
    view_results(results_dir)
