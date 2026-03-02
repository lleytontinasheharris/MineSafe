import cv2
from detection.detection_utils import SafetyDetector

print("🎥 Starting camera with person detection...")
print("This will take a few seconds to load the AI model...")
print("Press 'Q' to quit")
print("-" * 50)

# Initialize detector
print("Loading YOLO model...")
detector = SafetyDetector()
print("✅ Model loaded!")

# Open camera
print("Opening camera...")
cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("❌ Cannot access camera at index 0")
    print("Trying index 1...")
    cap = cv2.VideoCapture(1)
    
    if not cap.isOpened():
        print("❌ Cannot access any camera")
        exit()

print("✅ Camera opened successfully!")
print("\nStand in front of the camera...")
print("You should see a copper-colored box around you when detected")
print("-" * 50)

frame_count = 0

while True:
    # Read frame
    ret, frame = cap.read()
    
    if not ret:
        print("❌ Cannot read frame")
        break
    
    # Detect person
    person_detected, annotated_frame = detector.detect_person(frame)
    
    # Draw status overlay
    final_frame = detector.draw_status_overlay(
        annotated_frame,
        person_detected
    )
    
    # Show frame
    cv2.imshow('MineSafe - Person Detection Test', final_frame)
    
    # Print status every 30 frames
    frame_count += 1
    if frame_count % 30 == 0:
        status = "✅ Person in frame" if person_detected else "⚠️ No person detected"
        print(f"Frame {frame_count}: {status}")
    
    # Check for key press
    key = cv2.waitKey(1) & 0xFF
    
    if key == ord('q') or key == ord('Q'):
        print("\nExiting...")
        break

# Cleanup
cap.release()
cv2.destroyAllWindows()
print("✅ Test complete!")