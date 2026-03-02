import cv2
from detection.detection_utils import SafetyDetector

print("="*60)
print("TESTING TRAINED MINESAFE MODEL")
print("="*60)

print("\nLoading trained model...")
detector = SafetyDetector()

print("\nModel loaded successfully!")
print("\nOpening camera...")

cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("ERROR: Cannot access camera")
    exit()

print("Camera opened!")
print("\n" + "="*60)
print("INSTRUCTIONS:")
print("- Stand in front of camera")
print("- Model will detect YOU and any equipment you're wearing")
print("- Press 'Q' to quit")
print("="*60 + "\n")

frame_count = 0

while True:
    ret, frame = cap.read()
    
    if not ret:
        break
    
    equipment_status, annotated_frame = detector.detect_equipment(frame)
    
    person_detected = equipment_status.get('person', {}).get('detected', False)
    
    final_frame = detector.draw_status_overlay(
        annotated_frame,
        person_detected,
        equipment_status
    )
    
    cv2.imshow('MineSafe Equipment Detection', final_frame)
    
    frame_count += 1
    if frame_count % 60 == 0:
        print(f"\nFrame {frame_count} Detection Status:")
        print(f"  Person: {'Detected' if person_detected else 'Not detected'}")
        
        helmet_det = equipment_status.get('helmet', {}).get('detected', False)
        helmet_conf = equipment_status.get('helmet', {}).get('confidence', 0.0)
        print(f"  Helmet: {'Detected' if helmet_det else 'Not detected'} ({helmet_conf:.2f})")
        
        vest_det = equipment_status.get('vest', {}).get('detected', False)
        vest_conf = equipment_status.get('vest', {}).get('confidence', 0.0)
        print(f"  Vest: {'Detected' if vest_det else 'Not detected'} ({vest_conf:.2f})")
        
        goggles_det = equipment_status.get('goggles', {}).get('detected', False)
        goggles_conf = equipment_status.get('goggles', {}).get('confidence', 0.0)
        print(f"  Goggles: {'Detected' if goggles_det else 'Not detected'} ({goggles_conf:.2f})")
        
        gloves_det = equipment_status.get('gloves', {}).get('detected', False)
        gloves_conf = equipment_status.get('gloves', {}).get('confidence', 0.0)
        print(f"  Gloves: {'Detected' if gloves_det else 'Not detected'} ({gloves_conf:.2f})")
        
        boots_det = equipment_status.get('boots', {}).get('detected', False)
        boots_conf = equipment_status.get('boots', {}).get('confidence', 0.0)
        print(f"  Boots: {'Detected' if boots_det else 'Not detected'} ({boots_conf:.2f})")
        
        violations = equipment_status.get('violations', [])
        if violations:
            print(f"  Violations: {', '.join(violations)}")
    
    key = cv2.waitKey(1) & 0xFF
    if key == ord('q') or key == ord('Q'):
        break

cap.release()
cv2.destroyAllWindows()

print("\n" + "="*60)
print("Test complete")
print("="*60)