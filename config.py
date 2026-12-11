# Modules
	# General
import math
import time
from pathlib import Path
from typing	 import Optional

	# Vision
import cv2
import cv2.aruco as aruco
import numpy	 as np
from maix import app, camera, display, image, nn, touchscreen, tracker



# Configs
CALIBRATION_FILE = Path(__file__).with_name("camera_calibration.npz")
# MODEL_PATH		 = Path(__file__).parent / "fastener-models" / "yolo26n-fasteners04" / "model_11705.mud"
MODEL_PATH		 = Path(__file__).parent / "fastener-models" / "yolo26n-fasteners05" / "model_12748.mud"

	# Camera
CAMERA_WIDTH  = 640
CAMERA_HEIGHT = 480
CAMERA_FPS	  = 30

	# ChArUco
CHARUCO_WIDTH	= 7
CHARUCO_HEIGHT	= 5
SQUARE_LENGTH	= 0.03
MARKER_LENGTH	= 0.8 * SQUARE_LENGTH
MIN_CALIBRATION_VIEWS = 10
MAX_CALIBRATION_VIEWS = 50

	# Distance Estimation
CAMERA_TILT_DEG = 0.0
CAMERA_HEIGHT_M = 0.04
CONFIDENCE_THRESHOLD = 0.1
IOU_THRESHOLD		 = 0.45
ANNOTATION_COLOR	 = (255, 0, 0)
DISPLAY_TEXT_COLOR	 = (0, 180, 0)
FONT_SCALE = 0.7

	# Ethernet telemetry
TELEMETRY_HOST	= "10.96.240.100"	# IPv4 address of the computer running the Ethernet reader.
# TELEMETRY_HOST = "192.168.1.18"	# Example for a Wi-Fi or LAN Ethernet connection.
TELEMETRY_PORT	= 9000
COMMAND_PORT	= 9001