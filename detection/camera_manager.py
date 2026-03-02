import cv2
import time
import threading


class CameraManager:
    """
    Singleton camera manager — optimised for low-latency live video.

    KEY CHANGES vs original
    ───────────────────────
    FIX 1  Background capture thread
           camera.read() now runs in a daemon thread that loops as fast as
           the camera produces frames. generate_frames() always gets the
           freshest frame without ever blocking on I/O.

    FIX 2  Buffer flushed to 1
           CAP_PROP_BUFFERSIZE = 1 tells OpenCV to keep only the most recent
           frame in its internal queue. Without this, you always read frames
           that are several render cycles old.

    FIX 3  Safe release ordering
           is_running is only set False AFTER the background thread has been
           joined and the camera has been released, preventing a race where
           generate_frames() reads from a None camera.
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.camera               = None
        self.current_source       = 0

        # Latest raw frame — updated by background thread, read by generate_frames
        self._latest_frame        = None
        self._frame_lock          = threading.Lock()

        # Equipment status — written by generate_frames, read by status endpoint
        self._equipment_status    = None
        self._status_lock         = threading.Lock()

        # Background capture thread
        self._capture_thread      = None
        self._capture_running     = False

        self.is_running           = False
        self._initialized         = True

    # ─────────────────────────────────────────────
    # PUBLIC API
    # ─────────────────────────────────────────────

    def start(self, source=None):
        """
        Start camera. source = 0 (laptop webcam) or URL string (phone).
        Calling start() while already running with the same source is a no-op.
        """
        if source is not None and source != self.current_source:
            # New source requested — tear down cleanly first
            self.release()
            self.current_source = source

        if self.is_running:
            return True

        print(f"[Camera] Opening: {self.current_source}")
        cap = cv2.VideoCapture(self.current_source)

        # FIX 2: flush the OS frame buffer to 1 so we always get latest frame
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        # Fallback for laptop: try index 1 if index 0 fails
        if not cap.isOpened() and self.current_source == 0:
            print("[Camera] Index 0 failed, trying index 1...")
            cap = cv2.VideoCapture(1)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        if not cap.isOpened():
            print(f"[Camera] ERROR: Could not open camera: {self.current_source}")
            return False

        self.camera           = cap
        self.is_running       = True
        self._capture_running = True

        # FIX 1: launch the background capture thread
        self._capture_thread = threading.Thread(
            target=self._capture_loop,
            daemon=True,
            name="CameraCapture"
        )
        self._capture_thread.start()

        print(f"[Camera] Started: {self.current_source}")
        return True

    def read_frame(self):
        """
        Return (True, frame) with the freshest available frame, or (False, None).
        Non-blocking — never waits on camera I/O.
        """
        with self._frame_lock:
            if self._latest_frame is None:
                return False, None
            return True, self._latest_frame.copy()

    def set_equipment_status(self, status):
        """Store the latest YOLO detection result (called from generate_frames)."""
        with self._status_lock:
            self._equipment_status = status

    def get_equipment_status(self):
        """Return the latest YOLO detection result (called from status endpoint)."""
        with self._status_lock:
            return self._equipment_status

    def release(self):
        """
        FIX 3: safe teardown — stop the thread first, then release the camera,
        then clear state. Order matters: clearing is_running last prevents
        generate_frames() from reading a None camera mid-loop.
        """
        self._capture_running = False

        if self._capture_thread is not None:
            self._capture_thread.join(timeout=2.0)
            self._capture_thread = None

        if self.camera is not None:
            self.camera.release()
            self.camera = None

        self.is_running        = False
        self._latest_frame     = None
        self._equipment_status = None
        print("[Camera] Released")

    # ─────────────────────────────────────────────
    # BACKGROUND CAPTURE LOOP (runs in daemon thread)
    # ─────────────────────────────────────────────

    def _capture_loop(self):
        """
        Continuously reads frames from the camera as fast as it produces them.
        Stores only the latest frame so generate_frames() never reads stale data.
        """
        while self._capture_running:
            if self.camera is None:
                time.sleep(0.05)
                continue

            ok, frame = self.camera.read()
            if ok and frame is not None:
                with self._frame_lock:
                    self._latest_frame = frame
            else:
                # Camera dropped a frame or disconnected — brief pause before retry
                time.sleep(0.01)


# Module-level singleton — import this everywhere
camera_manager = CameraManager()