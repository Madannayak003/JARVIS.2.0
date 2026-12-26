// --- Three.js 3D Background Scene ---
const container = document.getElementById('canvas-container');

// Scene, Camera, Renderer
const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0x030308, 0.035);

const camera = new THREE.PerspectiveCamera(60, window.innerWidth / window.innerHeight, 0.1, 1000);
camera.position.set(0, 0, 30);

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
container.appendChild(renderer.domElement);

// --- Lighting ---
const ambientLight = new THREE.AmbientLight(0xffffff, 0.5);
scene.add(ambientLight);

const pointLight1 = new THREE.PointLight(0x00f0ff, 2, 50);
pointLight1.position.set(10, 15, 10);
scene.add(pointLight1);

const pointLight2 = new THREE.PointLight(0x7928ca, 3, 50);
pointLight2.position.set(-15, -10, 5);
scene.add(pointLight2);

// --- 3D Geometric Abstract Core ---
const group = new THREE.Group();
scene.add(group);

// Icosahedron Core
const coreGeometry = new THREE.IcosahedronGeometry(8, 1);
const coreMaterial = new THREE.MeshPhysicalMaterial({
    color: 0x0a0a16,
    metalness: 0.9,
    roughness: 0.1,
    wireframe: false,
    transparent: true,
    opacity: 0.8,
    transmission: 0.6,
    ior: 1.5,
});
const coreMesh = new THREE.Mesh(coreGeometry, coreMaterial);
group.add(coreMesh);

// Wireframe Outer Shell
const shellGeometry = new THREE.IcosahedronGeometry(11, 2);
const shellMaterial = new THREE.MeshBasicMaterial({
    color: 0x00f0ff,
    wireframe: true,
    transparent: true,
    opacity: 0.15,
});
const shellMesh = new THREE.Mesh(shellGeometry, shellMaterial);
group.add(shellMesh);

// Orbiting Rings
const rings = [];
for (let i = 0; i < 3; i++) {
    const ringGeo = new THREE.TorusGeometry(14 + i * 3, 0.05, 16, 100);
    const ringMat = new THREE.MeshBasicMaterial({
        color: i === 0 ? 0x00f0ff : i === 1 ? 0x7928ca : 0xff007f,
        transparent: true,
        opacity: 0.4,
    });
    const ring = new THREE.Mesh(ringGeo, ringMat);
    ring.rotation.x = Math.random() * Math.PI;
    ring.rotation.y = Math.random() * Math.PI;
    group.add(ring);
    rings.push({ mesh: ring, speedX: (Math.random() - 0.5) * 0.01, speedY: (Math.random() - 0.5) * 0.01 });
}

// --- Particle Field ---
const particlesCount = 800;
const particleGeometry = new THREE.BufferGeometry();
const particlePositions = new Float32Array(particlesCount * 3);

for (let i = 0; i < particlesCount * 3; i += 3) {
    particlePositions[i] = (Math.random() - 0.5) * 80;
    particlePositions[i + 1] = (Math.random() - 0.5) * 80;
    particlePositions[i + 2] = (Math.random() - 0.5) * 80;
}

particleGeometry.setAttribute('position', new THREE.BufferAttribute(particlePositions, 3));

const particleMaterial = new THREE.PointsMaterial({
    color: 0x00f0ff,
    size: 0.3,
    transparent: true,
    opacity: 0.6,
    blending: THREE.AdditiveBlending,
});

const particles = new THREE.Points(particleGeometry, particleMaterial);
scene.add(particles);

// --- Mouse Interaction Parallax & Tilt ---
let mouseX = 0;
let mouseY = 0;
let targetX = 0;
let targetY = 0;

const windowHalfX = window.innerWidth / 2;
const windowHalfY = window.innerHeight / 2;

document.addEventListener('mousemove', (event) => {
    mouseX = (event.clientX - windowHalfX);
    mouseY = (event.clientY - windowHalfY);
});

// Touch support for mobile
document.addEventListener('touchmove', (event) => {
    if (event.touches.length > 0) {
        mouseX = (event.touches[0].clientX - windowHalfX);
        mouseY = (event.touches[0].clientY - windowHalfY);
    }
}, { passive: true });

// --- Animation Loop ---
const clock = new THREE.Clock();

function animate() {
    requestAnimationFrame(animate);

    const elapsedTime = clock.getElapsedTime();

    // Smooth lerp for mouse movement
    targetX += (mouseX - targetX) * 0.05;
    targetY += (mouseY - targetY) * 0.05;

    // Rotate core and shell based on mouse and time
    group.rotation.y = elapsedTime * 0.1 + (targetX * 0.001);
    group.rotation.x = elapsedTime * 0.05 + (targetY * 0.001);

    // Rotate rings
    rings.forEach((r) => {
        r.mesh.rotation.x += r.speedX;
        r.mesh.rotation.y += r.speedY;
    });

    // Animate particles
    particles.rotation.y = elapsedTime * 0.02;

    // Floating effect for the 3D group
    group.position.y = Math.sin(elapsedTime * 1.5) * 0.5;

    // Subtle camera parallax shift
    camera.position.x += (targetX * 0.005 - camera.position.x) * 0.05;
    camera.position.y += (-targetY * 0.005 - camera.position.y) * 0.05;
    camera.lookAt(scene.position);

    renderer.render(scene, camera);
}

animate();

// --- Window Resize ---
window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
});


// --- UI Interactive Functionality ---
const loginCard = document.getElementById('login-card');
const registerCard = document.getElementById('register-card');
const toRegisterBtn = document.getElementById('to-register');
const toLoginBtn = document.getElementById('to-login');

toRegisterBtn.addEventListener('click', (e) => {
    e.preventDefault();
    loginCard.classList.add('hidden');
    registerCard.classList.add('active');
});

toLoginBtn.addEventListener('click', (e) => {
    e.preventDefault();
    loginCard.classList.remove('hidden');
    registerCard.classList.remove('active');
});

// Form Submissions & Toast Feedback
const loginForm = document.getElementById('login-form');
const registerForm = document.getElementById('register-form');
const toast = document.getElementById('toast');
const toastMessage = document.querySelector('.toast-message');

function showToast(message) {
    toastMessage.textContent = message;
    toast.classList.add('show');
    setTimeout(() => {
        toast.classList.remove('show');
    }, 4000);
}

loginForm.addEventListener('submit', (e) => {
    e.preventDefault();
    showToast('Neural Link Established. Accessing Grid...');
});

registerForm.addEventListener('submit', (e) => {
    e.preventDefault();
    showToast('Identity Generated. Welcome Operative.');
});