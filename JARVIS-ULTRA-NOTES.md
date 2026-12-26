# JARVIS PRO — NOTES

---

## 1. NEEDED LINKS

### Humanoid Robot Face

https://sketchfab.com/3d-models/humanoid-robot-face-1532b74a76dc43d18a4fc2c5ba1f2229?utm_source=chatgpt.com

### Three.js — Skinning & Morph Animation

https://threejs.org/examples/webgl_animation_skinning_morph.html?utm_source=chatgpt.com

### Three.js — RobotExpressive GLB

https://github.com/mrdoob/three.js/blob/dev/examples/models/gltf/RobotExpressive/RobotExpressive.glb?utm_source=chatgpt.com

---

## 2. JARVIS PRO TEST COMMANDS

### Email Test

```powershell
python -c "from skills.communication.email import send_email; print(send_email({'recipient':'madannayak23062004@gmail.com','subject':'JARVIS PRO Email Test','body':'This is a test email sent by JARVIS PRO.'}))"
```

### Vision Test

```powershell
python -c "from skills.camera.detector import detector; from core.camera_manager import camera; frame=camera.frame(); print('FRAME:', None if frame is None else frame.shape); detections=detector.detect(frame); print('DETECTIONS:', detections); camera.stop()"
```

---

## 3. ANDROID CONNECT

### Connect a New Android Device

#### 1. Check Device With USB

```powershell
adb devices
```

#### 2. Find Android Device IP

Replace `[DEVICE NAME]` with the actual device name.

```powershell
adb -s [DEVICE NAME] shell ip route
```

Example:

```powershell
adb -s RZ8T5139PRD shell ip route
```

#### 3. Find Windows IP

```powershell
ipconfig
```

---

## 4. ANDROID WIRELESS ADB

### Step 1 — Enable Wireless ADB Through USB

Connect the phone to the PC using USB, then run:

```powershell
adb -s RZ8T5139PRD tcpip 5555
```

### Step 2 — Connect Using Phone Wi-Fi IP

```powershell
adb connect 10.74.95.183:5555
```

### Step 3 — Check Wireless ADB Connection

```powershell
adb devices
```

Expected:

```text
10.235.6.203:5555    device
```

### Restart ADB

```powershell
adb kill-server
adb start-server
adb devices
```

---

## 5. JARVIS PRO — TAILSCALE REMOTE CONNECTION

### Windows PC

1. Start Tailscale.
2. Make sure Tailscale shows **Connected**.
3. Check the Windows Tailscale IP.

### Android Phone

1. Start Tailscale.
2. Make sure Tailscale shows **Connected**.
3. Check the Android Tailscale IP if testing ADB.

---

## 6. REMOTE APK

Use the **Windows Tailscale IP**.

```text
PC Address: 100.115.19.105
Port: 8765
PIN: Your current pairing PIN
```

### Remote APK Connection

```text
Android JARVIS Remote APK
        ↓
Windows Tailscale IP
        ↓
100.115.19.105:8765
```

---

## 7. REMOTE ADB

Use the **Android Tailscale IP**.

```powershell
adb connect 100.109.43.37:5555
```

Then:

```powershell
adb devices
```

---

## 8. IMPORTANT — DO NOT MIX THE TWO IP ADDRESSES

### Windows Tailscale IP

```text
100.115.19.105
        ↓
Android JARVIS Remote APK connects TO THIS
```

### Android Tailscale IP

```text
100.109.43.37
        ↓
Windows ADB connects TO THIS
```

---

## 9. CONNECTION SUMMARY

### Remote APK

```text
Remote APK
    ↓
Windows Tailscale IP
    ↓
100.115.19.105:8765
```

### Remote ADB

```text
Windows ADB
    ↓
Android Tailscale IP
    ↓
100.109.43.37:5555
```

---

## 10. NEXT UPCOMING UPDATES TO JARVIS PRO

- [ ] 
- [ ] 
- [ ] 
- [ ] 
- [ ] 

---