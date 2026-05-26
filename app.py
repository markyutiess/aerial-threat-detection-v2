from fastapi import FastAPI, File, UploadFile
from fastapi.responses import HTMLResponse
from ultralytics import YOLO
import cv2
import numpy as np
import base64
import uuid

app = FastAPI()

model = YOLO("best.pt")

html_content = """
<!DOCTYPE html>
<html>
<head>
    <title>Drone Threat Detection System</title>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #1a1a2e;
            color: white;
            margin: 0;
            padding: 20px;
            text-align: center;
        }
        .container {
            max-width: 800px;
            margin: 0 auto;
            background: #16213e;
            padding: 30px;
            border-radius: 15px;
        }
        h1 {
            color: #e94560;
        }
        .upload-area {
            border: 2px dashed #e94560;
            border-radius: 10px;
            padding: 40px;
            margin: 20px 0;
            cursor: pointer;
        }
        .upload-area:hover {
            background: #0f3460;
        }
        img {
            max-width: 100%;
            border-radius: 10px;
            margin-top: 20px;
            border: 2px solid #e94560;
        }
        .preview-img {
            max-width: 100%;
            border-radius: 10px;
            margin-top: 20px;
            border: 2px solid #2ed573;
        }
        .detection-list {
            background: #0f3460;
            border-radius: 10px;
            padding: 15px;
            margin-top: 20px;
            text-align: left;
        }
        .soldier {
            color: #ff4757;
            font-weight: bold;
        }
        .civilian {
            color: #2ed573;
            font-weight: bold;
        }
        button {
            background: #e94560;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 5px;
            cursor: pointer;
            margin-top: 10px;
        }
        button:hover {
            background: #ff6b81;
        }
        .note {
            font-size: 12px;
            opacity: 0.7;
            margin-top: 15px;
        }
        .threshold-note {
            font-size: 11px;
            opacity: 0.5;
            margin-top: 5px;
        }
        .image-container {
            display: flex;
            gap: 20px;
            justify-content: center;
            flex-wrap: wrap;
        }
        .image-box {
            flex: 1;
            min-width: 250px;
        }
        .image-box h4 {
            color: #e94560;
            margin-bottom: 10px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🚁 Aerial Threat Detection System</h1>
        <p>Soldier and Civilian Detection from Drone Imagery</p>
        
        <div class="upload-area" onclick="document.getElementById('fileInput').click()">
            <p>📁 Click here to upload an image</p>
            <input type="file" id="fileInput" accept="image/*" style="display:none">
        </div>
        
        <button onclick="detect()">🔍 Detect Threats</button>
        
        <div class="image-container">
            <div class="image-box">
                <h4>📷 Uploaded Image</h4>
                <img id="previewImage" class="preview-img" style="display:none">
            </div>
            <div class="image-box">
                <h4>🎯 Detection Result</h4>
                <img id="outputImage" style="display:none">
            </div>
        </div>
        
        <div id="result"></div>
        <div class="note">Note: Only soldiers and civilians are displayed in results.</div>
        <div class="threshold-note">⚠️ Only detections with 50%+ confidence are shown</div>
    </div>

    <script>
        let currentFile = null;
        
        document.getElementById('fileInput').addEventListener('change', function(e) {
            const file = e.target.files[0];
            if (file) {
                currentFile = file;
                const reader = new FileReader();
                reader.onload = function(event) {
                    const previewImg = document.getElementById('previewImage');
                    previewImg.src = event.target.result;
                    previewImg.style.display = 'block';
                    document.getElementById('outputImage').style.display = 'none';
                    document.getElementById('result').innerHTML = '<div class="detection-list"><h3>🔍 Click "Detect Threats" to start scanning</h3></div>';
                };
                reader.readAsDataURL(file);
            }
        });
        
        async function detect() {
            if (!currentFile) {
                alert("Please select an image first!");
                return;
            }
            
            document.getElementById('result').innerHTML = '<p>⏳ Processing...</p>';
            
            const formData = new FormData();
            formData.append('file', currentFile);
            
            try {
                const response = await fetch('/detect', { method: 'POST', body: formData });
                const data = await response.json();
                
                // Display result image
                const outputImg = document.getElementById('outputImage');
                outputImg.src = 'data:image/jpeg;base64,' + data.image;
                outputImg.style.display = 'block';
                
                // Display detections
                let html = '<div class="detection-list"><h3>🔍 Detected Objects:</h3>';
                if (data.detections.length === 0) {
                    html += '<p>No soldiers or civilians detected with >50% confidence.</p>';
                }
                data.detections.forEach(d => {
                    html += `<p class="${d.class}">${d.class.toUpperCase()}: ${(d.confidence * 100).toFixed(1)}% confidence</p>`;
                });
                html += '</div>';
                document.getElementById('result').innerHTML = html;
            } catch (error) {
                console.error('Error:', error);
                document.getElementById('result').innerHTML = '<div class="detection-list"><p>Error processing image. Please try again.</p></div>';
            }
        }
    </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def get():
    return html_content

@app.post("/detect")
async def detect(file: UploadFile = File(...)):
    # Read the uploaded image
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if img is None:
        return {"detections": [], "image": ""}
    
    # Run detection
    results = model(img)[0]
    
    # Extract detections (soldier and civilian only) with confidence filter
    detections = []
    for box in results.boxes:
        cls = int(box.cls[0])
        conf = float(box.conf[0])
        
        # Confidence filter - 50% pataas lang ang ipapakita
        if conf >= 0.50:
            # cls: 0 = car, 1 = civilian, 2 = soldier
            if cls == 2:
                detections.append({"class": "soldier", "confidence": conf})
            elif cls == 1:
                detections.append({"class": "civilian", "confidence": conf})
            # cls == 0 (car) is ignored
    
    # Annotate the image
    annotated = results.plot()
    _, buffer = cv2.imencode('.jpg', annotated)
    img_base64 = base64.b64encode(buffer).decode('utf-8')
    
    return {"detections": detections, "image": img_base64}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)