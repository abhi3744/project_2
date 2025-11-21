import cv2
import numpy as np
import onnxruntime as ort
import onnx
import ast
import fitz  # PyMuPDF
import os
from pathlib import Path


class PDFLayoutAnalyzer:
    """Analyzes PDF layout using YOLO ONNX model"""
    
    # Colors for visualization (BGR format) - will be dynamically sized based on actual classes
    @property
    def colors(self):
        """Generate colors for each class"""
        colors = []
        for i in range(len(self.class_names)):
            np.random.seed(i)
            color = tuple(map(int, np.random.randint(0, 255, 3)))
            colors.append(color)
        return colors
    
    def __init__(self, model_path, confidence_threshold=0.25, iou_threshold=0.45):
        """
        Initialize the PDF Layout Analyzer
        
        Args:
            model_path: Path to the ONNX model
            confidence_threshold: Minimum confidence for detections
            iou_threshold: IoU threshold for NMS
        """
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.iou_threshold = iou_threshold
        
        # Load ONNX model
        print(f"Loading model from {model_path}...")
        
        # Load model and extract metadata
        model = onnx.load(model_path)
        metadata = {d.key: d.value for d in model.metadata_props}
        self.stride = ast.literal_eval(metadata["stride"])
        names_dict = ast.literal_eval(metadata["names"])
        # Convert dict to list for easy indexing
        self.class_names = [names_dict[i] for i in sorted(names_dict.keys())]
        
        # Create ONNX runtime session
        self.session = ort.InferenceSession(
            model.SerializeToString(),
            providers=['CPUExecutionProvider']
        )
        
        # Model expects 1024x1024 input
        self.img_size = 1024
        
        print(f"Model loaded successfully")
        print(f"Stride: {self.stride}")
        print(f"Classes: {self.class_names}")
        print(f"Image size: {self.img_size}x{self.img_size}")
        
    def resize_and_pad_image(self, image, new_shape):
        """
        Resize and pad the image to the specified size, ensuring dimensions are multiples of stride.
        
        Args:
            image: Input image (BGR)
            new_shape: Target size (integer or (height, width) tuple)
            
        Returns:
            Processed image
        """
        if isinstance(new_shape, int):
            new_shape = (new_shape, new_shape)
        
        h, w = image.shape[:2]
        new_h, new_w = new_shape
        
        # Calculate scaling ratio
        r = min(new_h / h, new_w / w)
        resized_h, resized_w = int(round(h * r)), int(round(w * r))
        
        # Resize image
        image = cv2.resize(
            image,
            (resized_w, resized_h),
            interpolation=cv2.INTER_LINEAR,
        )
        
        # Calculate padding size and align to stride multiple
        pad_w = (new_w - resized_w) % self.stride
        pad_h = (new_h - resized_h) % self.stride
        top, bottom = pad_h // 2, pad_h - pad_h // 2
        left, right = pad_w // 2, pad_w - pad_w // 2
        
        # Add padding
        image = cv2.copyMakeBorder(
            image,
            top,
            bottom,
            left,
            right,
            cv2.BORDER_CONSTANT,
            value=(114, 114, 114),
        )
        
        return image
    
    def scale_boxes(self, img1_shape, boxes, img0_shape):
        """
        Rescales bounding boxes from the shape they were originally specified in
        to the shape of a different image.
        
        Args:
            img1_shape: The shape of the image that the bounding boxes are for (height, width)
            boxes: Bounding boxes in format (x1, y1, x2, y2)
            img0_shape: The shape of the target image (height, width)
            
        Returns:
            Scaled bounding boxes
        """
        # Calculate scaling ratio
        gain = min(img1_shape[0] / img0_shape[0], img1_shape[1] / img0_shape[1])
        
        # Calculate padding size
        pad_x = round((img1_shape[1] - img0_shape[1] * gain) / 2 - 0.1)
        pad_y = round((img1_shape[0] - img0_shape[0] * gain) / 2 - 0.1)
        
        # Remove padding and scale boxes
        boxes[..., :4] = (boxes[..., :4] - [pad_x, pad_y, pad_x, pad_y]) / gain
        return boxes
    
    def detect_layout(self, image):
        """
        Detect layout elements in an image
        
        Args:
            image: OpenCV image (BGR)
            
        Returns:
            List of detections
        """
        orig_h, orig_w = image.shape[:2]
        
        # Preprocess image
        pix = self.resize_and_pad_image(image, new_shape=self.img_size)
        pix = np.transpose(pix, (2, 0, 1))  # HWC to CHW
        pix = pix.astype(np.float32) / 255.0  # Normalize to [0, 1]
        pix = np.expand_dims(pix, axis=0)  # Add batch dimension
        
        new_h, new_w = pix.shape[2:]
        
        # Run inference
        preds = self.session.run(None, {"images": pix})[0]
        
        # Process predictions
        preds = preds[0]  # Remove batch dimension
        
        # Filter by confidence threshold (confidence is in column 4)
        preds = preds[preds[..., 4] > self.confidence_threshold]
        
        if len(preds) == 0:
            return []
        
        # Scale boxes back to original image size
        preds[..., :4] = self.scale_boxes(
            (new_h, new_w),
            preds[..., :4],
            (orig_h, orig_w),
        )
        
        # Extract detections
        detections = []
        for pred in preds:
            x1, y1, x2, y2, conf = pred[:5]
            class_scores = pred[5:]
            class_id = int(np.argmax(class_scores))
            
            detections.append({
                'bbox': [int(x1), int(y1), int(x2), int(y2)],
                'confidence': float(conf),
                'class_id': class_id,
                'class_name': self.class_names[class_id]
            })
        
        # Apply NMS
        if len(detections) > 0:
            boxes = np.array([d['bbox'] for d in detections])
            scores = np.array([d['confidence'] for d in detections])
            
            indices = cv2.dnn.NMSBoxes(
                boxes.tolist(),
                scores.tolist(),
                self.confidence_threshold,
                self.iou_threshold
            )
            
            if len(indices) > 0:
                detections = [detections[i] for i in indices.flatten()]
        
        return detections
    
    def visualize_detections(self, image, detections):
        """
        Draw bounding boxes and labels on image
        
        Args:
            image: OpenCV image (BGR)
            detections: List of detections
            
        Returns:
            Annotated image
        """
        annotated = image.copy()
        
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            class_id = det['class_id']
            class_name = det['class_name']
            confidence = det['confidence']
            
            # Get color for this class
            colors = self.colors
            color = colors[class_id % len(colors)]
            
            # Draw bounding box
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            
            # Prepare label
            label = f"{class_name}: {confidence:.2f}"
            
            # Draw label background
            (label_w, label_h), baseline = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1
            )
            cv2.rectangle(
                annotated,
                (x1, y1 - label_h - baseline - 5),
                (x1 + label_w, y1),
                color,
                -1
            )
            
            # Draw label text
            cv2.putText(
                annotated,
                label,
                (x1, y1 - baseline - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1
            )
        
        return annotated
    
    def analyze_pdf(self, pdf_path, output_dir='output', dpi=200):
        """
        Analyze layout of all pages in a PDF
        
        Args:
            pdf_path: Path to PDF file
            output_dir: Directory to save results
            dpi: DPI for PDF to image conversion
            
        Returns:
            Dictionary with results for each page
        """
        print(f"\nAnalyzing PDF: {pdf_path}")
        print(f"Converting PDF to images at {dpi} DPI...")
        
        # Open PDF with PyMuPDF
        pdf_document = fitz.open(pdf_path)
        num_pages = len(pdf_document)
        
        print(f"Processing {num_pages} pages...")
        
        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        
        results = {}
        
        # Calculate zoom factor from DPI (default is 72 DPI)
        zoom = dpi / 72
        mat = fitz.Matrix(zoom, zoom)
        
        for page_num in range(num_pages):
            print(f"\nProcessing page {page_num + 1}/{num_pages}...")
            
            # Get page and render as image
            page = pdf_document[page_num]
            pix = page.get_pixmap(matrix=mat)
            
            # Convert to numpy array (RGB format)
            img_data = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                pix.height, pix.width, pix.n
            )
            
            # Convert RGB to BGR for OpenCV
            if pix.n == 4:  # RGBA
                image = cv2.cvtColor(img_data, cv2.COLOR_RGBA2BGR)
            else:  # RGB
                image = cv2.cvtColor(img_data, cv2.COLOR_RGB2BGR)
            
            # Detect layout
            detections = self.detect_layout(image)
            
            print(f"Found {len(detections)} layout elements:")
            for det in detections:
                print(f"  - {det['class_name']}: {det['confidence']:.2f}")
            
            # Visualize
            annotated = self.visualize_detections(image, detections)
            
            # Save result
            output_path = os.path.join(output_dir, f'page_{page_num}_layout.jpg')
            cv2.imwrite(output_path, annotated)
            print(f"Saved to: {output_path}")
            
            # Store results
            results[f'page_{page_num + 1}'] = {
                'detections': detections,
                'output_path': output_path
            }
        
        # Close PDF document
        pdf_document.close()
        
        print(f"\n✓ Analysis complete! Results saved to: {output_dir}")
        
        return results


def main():
    """Main function to run the PDF layout analyzer"""
    
    # Configuration
    MODEL_PATH = 'doclayout_yolo_docstructbench_imgsz1024.onnx'
    PDF_PATH = 'sample-report.pdf'
    OUTPUT_DIR = 'layout_results'
    
    # Check if files exist
    if not os.path.exists(MODEL_PATH):
        print(f"Error: Model file not found: {MODEL_PATH}")
        return
    
    if not os.path.exists(PDF_PATH):
        print(f"Error: PDF file not found: {PDF_PATH}")
        return
    
    # Initialize analyzer
    analyzer = PDFLayoutAnalyzer(
        model_path=MODEL_PATH,
        confidence_threshold=0.25,
        iou_threshold=0.45
    )
    
    # Analyze PDF
    results = analyzer.analyze_pdf(
        pdf_path=PDF_PATH,
        output_dir=OUTPUT_DIR,
        dpi=200
    )
    
    # Print summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    for page, data in results.items():
        print(f"\n{page}:")
        detections = data['detections']
        
        # Count by class
        class_counts = {}
        for det in detections:
            class_name = det['class_name']
            class_counts[class_name] = class_counts.get(class_name, 0) + 1
        
        for class_name, count in sorted(class_counts.items()):
            print(f"  {class_name}: {count}")


if __name__ == '__main__':
    main()
