import cv2
import os
import numpy as np
from ultralytics import YOLO


# ─────────────────────────────────────────────
# TUNING KNOBS
# ─────────────────────────────────────────────
INFER_SIZE     = 640   # full resolution — keep at 640 for accuracy
JPEG_QUALITY   = 75    # used by generate_frames in views.py

# Global minimum — model won't even return boxes below this
CONF_THRESHOLD = 0.25

# Per-item acceptance threshold — applied AFTER model returns results.
# Boots are hard to detect (bottom of frame, often cut off) so they get
# a lower bar. Everything else stays at the original 0.45.
ITEM_THRESHOLDS = {
    'helmet':  0.45,
    'vest':    0.45,
    'goggles': 0.40,   # slightly lower — goggles are small
    'gloves':  0.40,   # slightly lower — gloves are small
    'boots':   0.25,   # significantly lower — boots are often partially visible
}

# Second-pass boot detection on the bottom crop of the frame
BOOTS_CROP_RATIO    = 0.40   # use bottom 40% of frame
BOOTS_CROP_CONF     = 0.20   # even lower threshold for the zoomed crop
BOOTS_CROP_ENABLED  = True   # set False to disable if it causes false positives


class SafetyDetector:
    """
    Safety equipment detector using YOLOv8.

    CHANGES vs previous version
    ───────────────────────────
    FIX 1  Per-item confidence thresholds
           Boots and other small items now have lower acceptance thresholds
           so weak-but-real detections aren't silently discarded.

    FIX 2  Bottom-crop boost for boots
           A second YOLO pass runs on the bottom 40% of the frame at an
           even lower confidence threshold. This gives the model a zoomed-in
           view of the floor region where boots always appear, catching
           detections that the full-frame pass missed entirely.

    FIX 3  'Person' class normalised to lowercase
           Model returns 'Person' (capital P) but code compared against
           'person' (lowercase) — reliable person detection now.
    """

    def __init__(self, model_path=None):
        if model_path is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            model_path  = os.path.join(current_dir, 'minesafe_model.pt')

        self.model = YOLO(model_path)
        print(f"[Detector] Model loaded: {model_path}")

        self.class_names = {
            0:  'helmet',
            1:  'gloves',
            2:  'vest',
            3:  'boots',
            4:  'goggles',
            5:  'none',
            6:  'person',    # normalised — model may return 'Person'
            7:  'no_helmet',
            8:  'no_goggle',
            9:  'no_gloves',
            10: 'no_boots',
        }

        self.required_equipment = ['helmet', 'vest', 'goggles', 'gloves', 'boots']

        self.colors = {
            'person':    (116, 165, 212),
            'helmet':    (0, 255, 0),
            'vest':      (0, 165, 255),
            'goggles':   (255, 0, 255),
            'gloves':    (255, 255, 0),
            'boots':     (128, 0, 128),
            'violation': (0, 0, 255),
            'detected':  (0, 255, 0),
            'missing':   (0, 0, 255),
        }

    # ─────────────────────────────────────────────
    # MAIN DETECTION
    # ─────────────────────────────────────────────

    def detect_equipment(self, frame):
        """
        Detect all safety equipment and persons.

        Pass 1: full frame at CONF_THRESHOLD (0.25 global floor).
        Pass 2: bottom-crop for boots at BOOTS_CROP_CONF (0.20).
        Per-item thresholds applied when committing to equipment_status.

        Returns
        -------
        equipment_status : dict
        annotated_frame  : np.ndarray
        """
        equipment_status = {
            'helmet':  {'detected': False, 'confidence': 0.0},
            'vest':    {'detected': False, 'confidence': 0.0},
            'goggles': {'detected': False, 'confidence': 0.0},
            'gloves':  {'detected': False, 'confidence': 0.0},
            'boots':   {'detected': False, 'confidence': 0.0},
            'person':  {'detected': False, 'confidence': 0.0},
        }
        violations      = []
        annotated_frame = frame.copy()

        # ── PASS 1: full frame ────────────────────────────────────────────
        results = self.model(
            frame,
            imgsz=INFER_SIZE,
            conf=CONF_THRESHOLD,
            verbose=False,
        )

        for result in results:
            for box in result.boxes:
                class_id   = int(box.cls[0])
                confidence = float(box.conf[0])

                # Normalise class name to lowercase
                raw_name   = self.class_names.get(class_id, 'unknown')
                class_name = raw_name.lower()

                x1, y1, x2, y2 = map(int, box.xyxy[0])

                if class_name in self.required_equipment:
                    threshold = ITEM_THRESHOLDS.get(class_name, 0.45)
                    if confidence >= threshold:
                        if confidence > equipment_status[class_name]['confidence']:
                            equipment_status[class_name]['detected']   = True
                            equipment_status[class_name]['confidence'] = confidence
                        color = self.colors.get(class_name, (255, 255, 255))
                        cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
                        self._draw_label(
                            annotated_frame,
                            f"{class_name.title()} {confidence:.0%}",
                            x1, y1, color,
                        )

                elif class_name.startswith('no_'):
                    violation_type = class_name.replace('no_', '')
                    if confidence >= ITEM_THRESHOLDS.get(violation_type, 0.45):
                        violations.append(violation_type)
                        cv2.rectangle(annotated_frame, (x1, y1), (x2, y2),
                                      self.colors['violation'], 2)
                        self._draw_label(
                            annotated_frame,
                            f"Missing {violation_type}",
                            x1, y1, self.colors['violation'],
                        )

                elif class_name == 'person':
                    if confidence >= 0.40:
                        if confidence > equipment_status['person']['confidence']:
                            equipment_status['person']['detected']   = True
                            equipment_status['person']['confidence'] = confidence
                        cv2.rectangle(annotated_frame, (x1, y1), (x2, y2),
                                      self.colors['person'], 2)
                        self._draw_label(
                            annotated_frame,
                            f"Person {confidence:.0%}",
                            x1, y1, self.colors['person'],
                        )

        # ── PASS 2: bottom-crop boots boost ──────────────────────────────
        if BOOTS_CROP_ENABLED and not equipment_status['boots']['detected']:
            boots_conf = self._detect_boots_in_crop(frame, annotated_frame)
            if boots_conf is not None:
                equipment_status['boots']['detected']   = True
                equipment_status['boots']['confidence'] = boots_conf

        equipment_status['violations'] = violations
        return equipment_status, annotated_frame

    # ─────────────────────────────────────────────
    # BOOTS CROP BOOST
    # ─────────────────────────────────────────────

    def _detect_boots_in_crop(self, frame, annotated_frame):
        """
        Run a second YOLO pass on the bottom BOOTS_CROP_RATIO of the frame.
        Returns the best boots confidence found, or None if not detected.
        Draws a box on annotated_frame if boots are found.
        """
        h, w = frame.shape[:2]
        crop_y = int(h * (1.0 - BOOTS_CROP_RATIO))
        crop   = frame[crop_y:h, 0:w]

        if crop.size == 0:
            return None

        # Upscale crop slightly so small boots appear larger to YOLO
        scale  = 1.5
        crop_h = int(crop.shape[0] * scale)
        crop_w = int(crop.shape[1] * scale)
        crop_resized = cv2.resize(crop, (crop_w, crop_h))

        try:
            results = self.model(
                crop_resized,
                imgsz=INFER_SIZE,
                conf=BOOTS_CROP_CONF,
                verbose=False,
            )
        except Exception:
            return None

        best_conf = None
        for result in results:
            for box in result.boxes:
                class_id   = int(box.cls[0])
                confidence = float(box.conf[0])
                raw_name   = self.class_names.get(class_id, 'unknown').lower()

                if raw_name == 'boots' and confidence >= BOOTS_CROP_CONF:
                    if best_conf is None or confidence > best_conf:
                        best_conf = confidence

                    # Map box coordinates back to original frame space
                    bx1, by1, bx2, by2 = map(int, box.xyxy[0])
                    ox1 = int(bx1 / scale)
                    ox2 = int(bx2 / scale)
                    oy1 = crop_y + int(by1 / scale)
                    oy2 = crop_y + int(by2 / scale)

                    color = self.colors['boots']
                    cv2.rectangle(annotated_frame, (ox1, oy1), (ox2, oy2), color, 2)
                    self._draw_label(
                        annotated_frame,
                        f"Boots {confidence:.0%}*",   # * = crop-detected
                        ox1, oy1, color,
                    )

        return best_conf

    # ─────────────────────────────────────────────
    # PERSON DETECTION (delegates to detect_equipment)
    # ─────────────────────────────────────────────

    def detect_person(self, frame):
        equipment_status, annotated_frame = self.detect_equipment(frame)
        return equipment_status['person']['detected'], annotated_frame

    # ─────────────────────────────────────────────
    # OVERLAY
    # ─────────────────────────────────────────────

    def draw_status_overlay(self, frame, person_detected, equipment_status=None):
        """Draw a small HUD in the top-left corner of the frame."""
        overlay = frame.copy()
        cv2.rectangle(overlay, (10, 10), (300, 100), (23, 33, 42), -1)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)

        status_text  = "Person Detected" if person_detected else "No Person Detected"
        status_color = self.colors['detected'] if person_detected else self.colors['missing']
        cv2.putText(frame, status_text, (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, status_color, 2)
        cv2.putText(frame, "MineSafe Live", (20, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (116, 165, 212), 1)
        return frame

    # ─────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────

    @staticmethod
    def _draw_label(frame, text, x1, y1, color):
        (lw, lh), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
        top = max(y1 - lh - 8, 0)
        cv2.rectangle(frame, (x1, top), (x1 + lw + 8, y1), color, -1)
        cv2.putText(frame, text, (x1 + 4, y1 - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2)