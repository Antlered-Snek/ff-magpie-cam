# Modules
	# General
import math
import time
from pathlib import Path
from typing	 import Optional
import socket

	# Vision
import cv2
import cv2.aruco as aruco
import numpy	 as np
try:	from maix import app, camera, display, image, nn, touchscreen, tracker
except: pass

	# YAML
import yaml
with open(Path(__file__).with_name("mqtt_config.yaml"), 'r') as f:
    mqtt_credentials = yaml.load(f, Loader=yaml.SafeLoader)


# Configs
	# File Paths
CALIBRATION_FILE = Path(__file__).parents[1] / "calibration" / "camera_calibration.npz"
MODEL_PATH		 = Path(__file__).parents[1] / "fastener-models" / "yolo26n-fasteners05" / "model_12748.mud"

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
CAMERA_TILT_DEG		 = 0.0	# Toggleable remotely
CAMERA_HEIGHT_M		 = 0.04	# Toggleable remotely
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

	# MQTT Credentials
STREAMING	= False			# Toggleable remotely
HIVEMQ_HOST	= mqtt_credentials.get('HIVEMQ_HOST')
HIVEMQ_PORT	= mqtt_credentials.get('HIVEMQ_PORT')
USERNAME	= mqtt_credentials.get('USERNAME')
PASSWORD	= mqtt_credentials.get('PASSWORD')
CLIENT_ID	= "ff-magpie-cam"
TOPIC		= "robot/vision"
MQTT_INTERVAL = 0.040			# 40ms (25FPS)