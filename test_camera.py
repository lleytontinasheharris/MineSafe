import cv2

print("🎥 Testing camera access...")

# Try to open camera
cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("❌ Cannot access camera")
    print("Trying camera index 1...")
    cap = cv2.VideoCapture(1)

if cap.isOpened():
    print("✅ Camera opened successfully!")
    
    # Capture one frame
    ret, frame = cap.read()
    
    if ret:
        print(f"✅ Frame captured! Size: {frame.shape}")
        print("Press any key in the camera window to close...")
        
        # Show the frame
        cv2.imshow('Camera Test', frame)
        cv2.waitKey(0)
        cv2.destroyAllWindows()
    else:
        print("❌ Could not capture frame")
else:
    print("❌ Camera not accessible")

cap.release()
print("Test complete!")