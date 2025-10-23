from flask import Flask, render_template, request, jsonify
import subprocess
import logging
import os
from datetime import datetime
from obsws_python import ReqClient
from obsws_python.error import OBSSDKRequestError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('obs_server.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# OBS WebSocket settings
OBS_HOST = "192.168.1.192"  # Update with your PC's IP
OBS_PORT = 4455
OBS_PASSWORD = "qzndsiiqFBOK0SCJ"  # Update with your OBS password
RECORDING_PATH = os.path.expanduser("~/Videos/streams")  # Custom save path

# Initialize OBS WebSocket client
def get_obs_client():
    logger.info(f"Creating OBS client for {OBS_HOST}:{OBS_PORT}")
    return ReqClient(host=OBS_HOST, port=OBS_PORT, password=OBS_PASSWORD)

def get_youtube_stream_url(youtube_url):
    logger.info(f"Extracting stream URL for: {youtube_url}")
    try:
        result = subprocess.run(
            ["yt-dlp", "--get-url", youtube_url],
            #input=youtube_url,
            text=True,
            capture_output=True,
            check=True
        )
        stream_url = result.stdout.strip()
        logger.info(f"Extracted stream URL: {stream_url}")
        return stream_url
    except subprocess.CalledProcessError as e:
        logger.error(f"yt-dlp failed: {e.stderr}")
        return None

@app.route('/')
def index():
    logger.info("Serving index.html")
    return render_template('index.html')

@app.route('/start', methods=['POST'])
def start_recording():
    youtube_url = request.form.get('url')
    logger.info(f"Received start request with URL: {youtube_url}")
    if not youtube_url:
        logger.error("No URL provided in request")
        return jsonify({"error": "No URL provided"}), 400

    # Extract HLS URL
    stream_url = get_youtube_stream_url(youtube_url)
    if not stream_url:
        logger.error("Failed to extract stream URL. Ensure it's a live YouTube stream.")
        return jsonify({"error": "Failed to extract stream URL. Ensure it's a live YouTube stream."}), 400

    try:
        logger.info("Initializing OBS WebSocket client")
        client = get_obs_client()

        # Update VLC input settings
        logger.info(f"Setting VLC input 'StreamInput' to URL: {stream_url}")
        client.set_input_settings(
            name="StreamInput",
            settings={"playlist": [{"value": stream_url}]},
            overlay=True
        )
        logger.info("VLC input updated")

        # Set active scene
        logger.info("Setting current scene to 'StreamCapture'")
        client.set_current_program_scene("Scene")
        logger.info("Scene set to StreamCapture")

        # Start recording
        logger.info("Starting recording")
        response = client.start_record()
        logger.info(f"Recording started. OBS response: {response}")
        return jsonify({"status": f"Recording started: {youtube_url}"})
    except OBSSDKRequestError as e:
        error_msg = f"OBS request error: {e.message} (code: {e.code})"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    except Exception as e:
        logger.error(f"OBS error: {str(e)}")
        return jsonify({"error": f"OBS error: {str(e)}"}), 500

@app.route('/stop', methods=['POST'])
def stop_recording():
    logger.info("Received stop recording request")
    try:
        logger.info("Initializing OBS WebSocket client")
        client = get_obs_client()

        # Stop recording with custom output path
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        custom_path = f"{RECORDING_PATH}/{timestamp}_stream.mkv"
        logger.info(f"Stopping recording, saving to: {custom_path}")
        response = client.stop_record()
        logger.info(f"Recording stopped. OBS response: {response}")
        return jsonify({"status": "Recording stopped", "output_path": custom_path})
    except OBSSDKRequestError as e:
        error_msg = f"OBS request error: {e.message} (code: {e.code})"
        logger.error(error_msg)
        return jsonify({"error": error_msg}), 500
    except Exception as e:
        logger.error(f"OBS error: {str(e)}")
        return jsonify({"error": f"OBS error: {str(e)}"}), 500

if __name__ == '__main__':
    os.makedirs(RECORDING_PATH, exist_ok=True)
    logger.info("Starting Flask server on port 8000")
    app.run(host='0.0.0.0', port=8000, debug=True)
