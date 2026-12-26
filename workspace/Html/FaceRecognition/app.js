/**
 * FaceVision AI - Advanced Face Recognition & Telemetry Suite
 * Utilizing face-api.js (TinyFaceDetector, FaceLandmark68Net, FaceRecognitionNet, AgeGenderNet, FaceExpressionNet)
 */

// Model weights CDN URL
const MODEL_URL = 'https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.12/model/';

// DOM Elements
const webcam = document.getElementById('webcam');
const overlay = document.getElementById('overlay');
const loadingOverlay = document.getElementById('loading-overlay');
const loadingText = document.getElementById('loading-text');
const modelStatus = document.getElementById('model-status');
const fpsCounter = document.getElementById('fps-counter');

// Controls & Toggles
const btnToggleCam = document.getElementById('btn-toggle-cam');
const btnSnapshot = document.getElementById('btn-snapshot');
const imageUpload = document.getElementById('image-upload');
const toggleExpressions = document.getElementById('toggle-expressions');
const toggleAgeGender = document.getElementById('toggle-age-gender');
const toggleLandmarks = document.getElementById('toggle-landmarks');
const toggleRecognition = document.getElementById('toggle-recognition');

// Analytics & DB Elements
const facesTelemetryList = document.getElementById('faces-telemetry-list');
const faceCountSpan = document.getElementById('face-count');
const dbCountSpan = document.getElementById('db-count');
const emotionBars = document.getElementById('emotion-bars');
const enrollNameInput = document.getElementById('enroll-name');
const btnEnroll = document.getElementById('btn-enroll');
const enrolledProfilesContainer = document.getElementById('enrolled-profiles');
const btnExportDb = document.getElementById('btn-export-db');
const importDbFile = document.getElementById('import-db-file');
const btnClearDb = document.getElementById('btn-clear-db');

// Modal Elements
const snapshotModal = document.getElementById('snapshot-modal');
const modalClose = document.getElementById('modal-close');
const modalDismiss = document.getElementById('modal-dismiss');
const snapshotCanvas = document.getElementById('snapshot-canvas');
const snapshotInfo = document.getElementById('snapshot-info');
const downloadLink = document.getElementById('download-link');

// Tabs
document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById(btn.dataset.tab).classList.add('active');
    });
});

// App State
let isModelLoaded = false;
let isCameraActive = true;
let faceMatcher = null;
let labeledFaceDescriptors = [];
let processingFrame = false;
let lastTime = performance.now();
let frameCount = 0;
let fps = 0;
let animationFrameId = null;
let currentDetections = [];
let currentImageSource = null; // Used when analyzing uploaded image

// LocalStorage Database Keys
const DB_STORAGE_KEY = 'facevision_enrolled_profiles_v1';

// Initialize Application
async function init() {
    try {
        updateLoadingText('Loading Tiny Face Detector...');
        await faceapi.nets.tinyFaceDetector.loadFromUri(MODEL_URL);

        updateLoadingText('Loading Face Landmarks Model...');
        await faceapi.nets.faceLandmark68Net.loadFromUri(MODEL_URL);

        updateLoadingText('Loading Face Recognition Model...');
        await faceapi.nets.faceRecognitionNet.loadFromUri(MODEL_URL);

        updateLoadingText('Loading Age & Gender Model...');
        await faceapi.nets.ageGenderNet.loadFromUri(MODEL_URL);

        updateLoadingText('Loading Expression Model...');
        await faceapi.nets.faceExpressionNet.loadFromUri(MODEL_URL);

        isModelLoaded = true;
        modelStatus.innerHTML = '<span class="pulse-dot"></span> AI Ready';
        modelStatus.classList.add('ready');
        loadingOverlay.classList.add('hidden');

        loadStoredProfiles();
        startWebcam();
    } catch (error) {
        console.error('Initialization error:', error);
        updateLoadingText('Failed to load AI models. Please check connection & refresh.');
    }
}

function updateLoadingText(text) {
    if (loadingText) loadingText.textContent = text;
}

// Webcam Controls
async function startWebcam() {
    try {
        const stream = await navigator.mediaDevices.getUserMedia({
            video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' }
        });
        webcam.srcObject = stream;
        isCameraActive = true;
        btnToggleCam.innerHTML = '<i class="fa-solid fa-video-slash"></i> Stop Camera';
        btnToggleCam.classList.remove('btn-secondary');
        btnToggleCam.classList.add('btn-primary');
        
        webcam.onloadedmetadata = () => {
            adjustCanvasSize();
            detectLoop();
        };
    } catch (err) {
        console.error('Webcam error:', err);
        alert('Could not access webcam. Please allow camera permissions.');
    }
}

function stopWebcam() {
    if (webcam.srcObject) {
        const stream = webcam.srcObject;
        stream.getTracks().forEach(track => track.stop());
        webcam.srcObject = null;
    }
    isCameraActive = false;
    if (animationFrameId) cancelAnimationFrame(animationFrameId);
    btnToggleCam.innerHTML = '<i class="fa-solid fa-video"></i> Start Camera';
    btnToggleCam.classList.remove('btn-primary');
    btnToggleCam.classList.add('btn-secondary');
}

btnToggleCam.addEventListener('click', () => {
    currentImageSource = null; // Clear uploaded image if switching back to cam
    if (isCameraActive) {
        stopWebcam();
    } else {
        startWebcam();
    }
});

function adjustCanvasSize() {
    const displaySize = { width: webcam.videoWidth || 640, height: webcam.videoHeight || 480 };
    overlay.width = displaySize.width;
    overlay.height = displaySize.height;
}

// Main Detection Loop
async function detectLoop() {
    if (!isCameraActive || !isModelLoaded) return;

    const now = performance.now();
    frameCount++;
    if (now - lastTime >= 1000) {
        fps = Math.round((frameCount * 1000) / (now - lastTime));
        fpsCounter.textContent = `FPS: ${fps}`;
        frameCount = 0;
        lastTime = now;
    }

    if (webcam.paused || webcam.ended) {
        animationFrameId = requestAnimationFrame(detectLoop);
        return;
    }

    const displaySize = { width: webcam.videoWidth, height: webcam.videoHeight };
    if (displaySize.width === 0 || displaySize.height === 0) {
        animationFrameId = requestAnimationFrame(detectLoop);
        return;
    }

    if (overlay.width !== displaySize.width || overlay.height !== displaySize.height) {
        adjustCanvasSize();
    }

    // Configure options for TinyFaceDetector
    const useTinyModel = true;
    const scoreThreshold = 0.5;
    const options = new faceapi.TinyFaceDetectorOptions({ inputSize: 320, scoreThreshold });

    let detector = faceapi.detectAllFaces(webcam, options);

    if (toggleLandmarks.checked) detector = detector.withFaceLandmarks(useTinyModel);
    if (toggleExpressions.checked) detector = detector.withFaceExpressions();
    if (toggleAgeGender.checked) detector = detector.withAgeAndGender();
    if (toggleRecognition.checked) detector = detector.withFaceDescriptors();

    const detections = await detector;
    const resizedDetections = faceapi.resizeResults(detections, displaySize);
    currentDetections = resizedDetections;

    const ctx = overlay.getContext('2d');
    ctx.clearRect(0, 0, overlay.width, overlay.height);

    // Draw standard bounding boxes & telemetry
    drawDetections(resizedDetections, ctx);
    updateTelemetryUI(resizedDetections);

    animationFrameId = requestAnimationFrame(detectLoop);
}

// Draw Detections Custom Renderer
function drawDetections(detections, ctx) {
    detections.forEach(det => {
        const box = det.detection.box;
        let label = 'Unknown';
        let boxColor = '#3b82f6';

        if (det.descriptor && faceMatcher) {
            const match = faceMatcher.findBestMatch(det.descriptor);
            if (match.label !== 'unknown') {
                label = `${match.label} (${Math.round((1 - match.distance) * 100)}%)`;
                boxColor = '#10b981';
            }
        }

        if (det.age && det.gender) {
            const genderFormatted = det.gender.charAt(0).toUpperCase() + det.gender.slice(1);
            label += ` | ${Math.round(det.age)}y, ${genderFormatted}`;
        }

        // Draw bounding box with rounded aesthetic corners
        ctx.strokeStyle = boxColor;
        ctx.lineWidth = 2;
        ctx.strokeRect(box.x, box.y, box.width, box.height);

        // Draw background for label
        ctx.fillStyle = boxColor;
        ctx.font = '12px Inter, sans-serif';
        const textWidth = ctx.measureText(label).width;
        ctx.fillRect(box.x, box.y - 24, textWidth + 12, 24);

        ctx.fillStyle = '#ffffff';
        ctx.fillText(label, box.x + 6, box.y - 8);

        // Draw Landmarks if enabled
        if (toggleLandmarks.checked && det.landmarks) {
            faceapi.draw.drawFaceLandmarks(overlay, det.landmarks, {
                drawLines: true,
                color: 'rgba(59, 130, 246, 0.5)'
            });
        }
    });
}

// Telemetry & UI Updates
function updateTelemetryUI(detections) {
    faceCountSpan.textContent = detections.length;

    if (detections.length === 0) {
        facesTelemetryList.innerHTML = `<p class="placeholder-text">No faces detected in current frame.</p>`;
        resetEmotionBars();
        return;
    }

    let html = '';
    let aggregatedEmotions = { happy: 0, neutral: 0, sad: 0, angry: 0, surprised: 0, disgusted: 0, fearful: 0 };

    detections.forEach((det, index) => {
        let name = 'Unidentified Face';
        let confidence = '';
        if (det.descriptor && faceMatcher) {
            const match = faceMatcher.findBestMatch(det.descriptor);
            if (match.label !== 'unknown') {
                name = match.label;
                confidence = `${Math.round((1 - match.distance) * 100)}% match`;
            }
        }

        let ageGenderStr = '';
        if (det.age && det.gender) {
            ageGenderStr = `${Math.round(det.age)} yrs, ${det.gender}`;
        }

        let topExpression = 'Neutral';
        if (det.expressions) {
            const sortedExp = Object.entries(det.expressions).sort((a, b) => b[1] - a[1]);
            topExpression = `${sortedExp[0][0]} (${Math.round(sortedExp[0][1] * 100)}%)`;

            // Accumulate for overall chart
            if (index === 0) {
                aggregatedEmotions = det.expressions;
            }
        }

        html += `
            <div class="face-item">
                <div class="face-item-header">
                    <span><i class="fa-solid fa-user"></i> ${name}</span>
                    <span style="color: var(--success);">${confidence}</span>
                </div>
                <div class="face-item-details">
                    <span>${ageGenderStr}</span>
                    <span>Expr: ${topExpression}</span>
                </div>
            </div>
        `;
    });

    facesTelemetryList.innerHTML = html;
    updateEmotionBars(aggregatedEmotions);
}

function updateEmotionBars(expressions) {
    const rows = emotionBars.querySelectorAll('.emotion-row');
    const mapping = {
        'Happy': expressions.happy || 0,
        'Neutral': expressions.neutral || 0,
        'Sad': expressions.sad || 0,
        'Angry': expressions.angry || 0,
        'Surprised': expressions.surprised || 0,
        'Disgusted': expressions.disgusted || 0,
        'Fearful': expressions.fearful || 0,
    };

    rows.forEach(row => {
        const label = row.querySelector('.emotion-label').textContent;
        const val = mapping[label] || 0;
        const percentage = Math.round(val * 100);
        row.querySelector('.progress-fill').style.width = `${percentage}%`;
        row.querySelector('.emotion-val').textContent = `${percentage}%`;
    });
}

function resetEmotionBars() {
    const rows = emotionBars.querySelectorAll('.emotion-row');
    rows.forEach(row => {
        row.querySelector('.progress-fill').style.width = '0%';
        row.querySelector('.emotion-val').textContent = '0%';
    });
}

// Face Enrollment & Database Management
btnEnroll.addEventListener('click', async () => {
    const name = enrollNameInput.value.trim();
    if (!name) {
        alert('Please enter a name for this identity.');
        return;
    }

    if (currentDetections.length === 0) {
        alert('No face detected in current frame to enroll!');
        return;
    }

    // Take the first detected face in frame
    const detection = currentDetections[0];
    if (!detection.descriptor) {
        alert('Face recognition descriptor not available. Ensure recognition toggle is on.');
        return;
    }

    const descriptorArray = Array.from(detection.descriptor);
    
    // Save to LocalStorage DB
    let storedDb = JSON.parse(localStorage.getItem(DB_STORAGE_KEY) || '[]');
    
    // Check if user already exists, append descriptor
    let existingUser = storedDb.find(item => item.name.toLowerCase() === name.toLowerCase());
    if (existingUser) {
        existingUser.descriptors.push(descriptorArray);
    } else {
        storedDb.push({
            name: name,
            descriptors: [descriptorArray]
        });
    }

    localStorage.setItem(DB_STORAGE_KEY, JSON.stringify(storedDb));
    enrollNameInput.value = '';
    alert(`Successfully enrolled "${name}"!`);
    loadStoredProfiles();
});

function loadStoredProfiles() {
    const storedDb = JSON.parse(localStorage.getItem(DB_STORAGE_KEY) || '[]');
    dbCountSpan.textContent = storedDb.length;

    if (storedDb.length === 0) {
        enrolledProfilesContainer.innerHTML = `<p class="placeholder-text">No identities registered yet.</p>';`;
        faceMatcher = null;
        return;
    }

    let html = '';
    labeledFaceDescriptors = storedDb.map(profile => {
        const float32Descriptors = profile.descriptors.map(d => new Float32Array(d));
        return new faceapi.LabeledFaceDescriptors(profile.name, float32Descriptors);
    });

    // Initialize FaceMatcher with 0.55 distance threshold
    faceMatcher = new faceapi.FaceMatcher(labeledFaceDescriptors, 0.55);

    storedDb.forEach((profile, index) => {
        const initial = profile.name.charAt(0).toUpperCase();
        html += `
            <div class="profile-card">
                <div class="profile-info">
                    <div class="profile-avatar">${initial}</div>
                    <div>
                        <div style="font-weight:600;">${profile.name}</div>
                        <div style="font-size:0.75rem; color:var(--text-muted);">${profile.descriptors.length} sample(s)</div>
                    </div>
                </div>
                <button class="profile-delete" onclick="deleteProfile(${index})" title="Delete Profile">
                    <i class="fa-solid fa-trash"></i>
                </button>
            </div>
        `;
    });

    enrolledProfilesContainer.innerHTML = html;
}

window.deleteProfile = function(index) {
    let storedDb = JSON.parse(localStorage.getItem(DB_STORAGE_KEY) || '[]');
    const removed = storedDb.splice(index, 1);
    localStorage.setItem(DB_STORAGE_KEY, JSON.stringify(storedDb));
    loadStoredProfiles();
    alert(`Removed profile: ${removed[0].name}`);
};

btnExportDb.addEventListener('click', () => {
    const storedDb = localStorage.getItem(DB_STORAGE_KEY) || '[]';
    const blob = new Blob([storedDb], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `facevision_db_${new Date().toISOString().slice(0,10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
});

importDbFile.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = function(event) {
        try {
            const importedDb = JSON.parse(event.target.result);
            if (Array.isArray(importedDb)) {
                localStorage.setItem(DB_STORAGE_KEY, JSON.stringify(importedDb));
                loadStoredProfiles();
                alert('Face database successfully imported!');
            } else {
                alert('Invalid database file format.');
            }
        } catch (err) {
            console.error(err);
            alert('Failed to parse JSON database file.');
        }
    };
    reader.readAsText(file);
});

btnClearDb.addEventListener('click', () => {
    if (confirm('Are you sure you want to clear all enrolled faces? This action cannot be undone.')) {
        localStorage.removeItem(DB_STORAGE_KEY);
        loadStoredProfiles();
        alert('Face database cleared.');
    }
});

/* Image Upload & Snapshot Capture Handlers */
imageUpload.addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    if (isCameraActive) stopWebcam();

    const imgURL = URL.createObjectURL(file);
    const img = await faceapi.fetchImage(imgURL);

    webcam.style.display = 'none';
    
    // Create a temporary container / canvas render for uploaded image
    const container = document.getElementById('viewfinder-container');
    let imgElement = document.getElementById('uploaded-img-preview');
    if (!imgElement) {
        imgElement = document.createElement('img');
        imgElement.id = 'uploaded-img-preview';
        imgElement.style.position = 'absolute';
        imgElement.style.top = '0';
        imgElement.style.left = '0';
        imgElement.style.width = '100%';
        imgElement.style.height = '100%';
        imgElement.style.objectFit = 'contain';
        container.insertBefore(imgElement, overlay);
    }
    imgElement.src = imgURL;

    overlay.width = img.width;
    overlay.height = img.height;

    const options = new faceapi.TinyFaceDetectorOptions({ inputSize: 512, scoreThreshold: 0.5 });
    let detector = faceapi.detectAllFaces(img, options)
        .withFaceLandmarks(true)
        .withFaceExpressions()
        .withAgeAndGender()
        .withFaceDescriptors();

    const detections = await detector;
    const displaySize = { width: img.width, height: img.height };
    const resizedDetections = faceapi.resizeResults(detections, displaySize);
    currentDetections = resizedDetections;

    const ctx = overlay.getContext('2d');
    ctx.clearRect(0, 0, overlay.width, overlay.height);
    drawDetections(resizedDetections, ctx);
    updateTelemetryUI(resizedDetections);
});

// Snapshot functionality
btnSnapshot.addEventListener('click', () => {
    if (!isCameraActive && !webcam.srcObject) {
        alert('Please start camera or upload an image to capture a snapshot.');
        return;
    }

    const canvasCtx = snapshotCanvas.getContext('2d');
    snapshotCanvas.width = webcam.videoWidth || 640;
    snapshotCanvas.height = webcam.videoHeight || 480;

    // Draw video frame
    canvasCtx.drawImage(webcam, 0, 0, snapshotCanvas.width, snapshotCanvas.height);
    // Draw overlay canvas on top
    canvasCtx.drawImage(overlay, 0, 0, snapshotCanvas.width, snapshotCanvas.height);

    const dataURL = snapshotCanvas.toDataURL('image/png');
    downloadLink.href = dataURL;

    snapshotInfo.textContent = `Captured frame: ${currentDetections.length} face(s) detected.`;
    snapshotModal.classList.add('active');
});

modalClose.addEventListener('click', () => snapshotModal.classList.remove('active'));
modalDismiss.addEventListener('click', () => snapshotModal.classList.remove('active'));

// Run Initialization on Load
window.addEventListener('DOMContentLoaded', init);