// --- THREE.JS BACKGROUND & HERO 3D SCENE ---

const container = document.getElementById('canvas-container');

// Scene, Camera, Renderer
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(60, window.innerWidth / window.innerHeight, 0.1, 1000);
camera.position.z = 5;

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
container.appendChild(renderer.domElement);

// Lighting
const ambientLight = new THREE.AmbientLight(0xffffff, 0.8);
scene.add(ambientLight);

const pointLight1 = new THREE.PointLight(0x6366F1, 3, 50);
pointLight1.position.set(5, 5, 5);
scene.add(pointLight1);

const pointLight2 = new THREE.PointLight(0x818CF8, 2, 50);
pointLight2.position.set(-5, -5, -5);
scene.add(pointLight2);

// Create Floating Particles / Stars in Background
const particlesCount = 700;
const particleGeometry = new THREE.BufferGeometry();
const particlePositions = new Float32Array(particlesCount * 3);

for (let i = 0; i < particlesCount * 3; i++) {
    particlePositions[i] = (Math.random() - 0.5) * 30;
}

particleGeometry.setAttribute('position', new THREE.BufferAttribute(particlePositions, 3));
const particleMaterial = new THREE.PointsMaterial({
    size: 0.04,
    color: 0x818CF8,
    transparent: true,
    opacity: 0.6
});
const particles = new THREE.Points(particleGeometry, particleMaterial);
scene.add(particles);

// Create Hero 3D Interactive Object (Icosahedron / TorusKnot combo)
const group = new THREE.Group();
scene.add(group);

const geometry = new THREE.TorusKnotGeometry(1.2, 0.35, 128, 32);
const material = new THREE.MeshPhysicalMaterial({
    color: 0x6366F1,
    roughness: 0.2,
    metalness: 0.8,
    clearcoat: 1.0,
    clearcoatRoughness: 0.1,
    wireframe: false
});

const torusKnot = new THREE.Mesh(geometry, material);
group.add(torusKnot);

// Add glowing inner wireframe sphere
const wireGeometry = new THREE.IcosahedronGeometry(1.8, 2);
const wireMaterial = new THREE.MeshBasicMaterial({
    color: 0x818CF8,
    wireframe: true,
    transparent: true,
    opacity: 0.15
});
const wireSphere = new THREE.Mesh(wireGeometry, wireMaterial);
group.add(wireSphere);

// Position 3D object slightly to the right on large screens
function updateObjectPosition() {
    if (window.innerWidth >= 1024) {
        group.position.set(2.5, 0, 0);
    } else {
        group.position.set(0, -2.5, 0);
        group.scale.set(0.7, 0.7, 0.7);
    }
}
updateObjectPosition();

// Mouse interactivity
let mouseX = 0;
let mouseY = 0;
let targetX = 0;
let targetY = 0;

window.addEventListener('mousemove', (event) => {
    mouseX = (event.clientX / window.innerWidth) * 2 - 1;
    mouseY = -(event.clientY / window.innerHeight) * 2 + 1;
});

// Window resize handler
window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
    updateObjectPosition();
});

// Animation Loop
const clock = new THREE.Clock();

function animate() {
    requestAnimationFrame(animate);

    const elapsedTime = clock.getElapsedTime();

    // Smooth damping for mouse rotation
    targetX = mouseX * 0.5;
    targetY = mouseY * 0.5;

    group.rotation.y += 0.005 + (targetX - group.rotation.y) * 0.05;
    group.rotation.x += 0.003 + (targetY - group.rotation.x) * 0.05;

    // Rotate particles slowly
    particles.rotation.y = elapsedTime * 0.03;
    particles.rotation.x = elapsedTime * 0.01;

    // Pulse material color slightly
    material.roughness = 0.2 + Math.sin(elapsedTime * 2) * 0.05;

    renderer.render(scene, camera);
}

animate();


// --- CUSTOM CURSOR INTERACTION ---

const cursorDot = document.querySelector('.cursor-dot');
const cursorOutline = document.querySelector('.cursor-outline');

if (cursorDot && cursorOutline) {
    window.addEventListener('mousemove', (e) => {
        const posX = e.clientX;
        const posY = e.clientY;

        cursorDot.style.transform = `translate(${posX}px, ${posY}px)`;
        
        // Smooth trailing for outline
        cursorOutline.animate({
            transform: `translate(${posX}px, ${posY}px)`
        }, { duration: 150, fill: 'forwards' });
    });

    // Hover effect on interactive elements
    const interactiveElements = document.querySelectorAll('a, button, input, textarea');
    interactiveElements.forEach(el => {
        el.addEventListener('mouseenter', () => {
            cursorOutline.style.transform = 'translate(-50%, -50%) scale(1.5)';
            cursorOutline.style.borderColor = '#818CF8';
            cursorOutline.style.backgroundColor = 'rgba(99, 102, 241, 0.1)';
        });
        el.addEventListener('mouseleave', () => {
            cursorOutline.style.transform = 'translate(-50%, -50%) scale(1)';
            cursorOutline.style.borderColor = 'rgba(99, 102, 241, 0.4)';
            cursorOutline.style.backgroundColor = 'transparent';
        });
    });
}


// --- MOBILE MENU FUNCTIONALITY ---

const mobileMenuBtn = document.getElementById('mobile-menu-btn');
const mobileMenuClose = document.getElementById('mobile-menu-close');
const mobileMenu = document.getElementById('mobile-menu');
const mobileLinks = document.querySelectorAll('.mobile-link');

function toggleMobileMenu() {
    const isOpen = mobileMenu.classList.contains('opacity-100');
    if (isOpen) {
        mobileMenu.classList.remove('opacity-100', 'pointer-events-auto');
        mobileMenu.classList.add('opacity-0', 'pointer-events-none');
        document.body.style.overflow = 'auto';
    } else {
        mobileMenu.classList.remove('opacity-0', 'pointer-events-none');
        mobileMenu.classList.add('opacity-100', 'pointer-events-auto');
        document.body.style.overflow = 'hidden';
    }
}

if (mobileMenuBtn && mobileMenuClose && mobileMenu) {
    mobileMenuBtn.addEventListener('click', toggleMobileMenu);
    mobileMenuClose.addEventListener('click', toggleMobileMenu);
    mobileLinks.forEach(link => {
        link.addEventListener('click', toggleMobileMenu);
    });
}


// --- NAVBAR BACKGROUND ON SCROLL ---

const navbar = document.getElementById('navbar');
window.addEventListener('scroll', () => {
    if (window.scrollY > 40) {
        navbar.classList.add('shadow-xl', 'bg-dark/90');
    } else {
        navbar.classList.remove('shadow-xl', 'bg-dark/90');
    }
});


// --- CONTACT FORM SUBMISSION ---

const contactForm = document.getElementById('contact-form');
const submitBtn = document.getElementById('submit-btn');
const formSuccess = document.getElementById('form-success');

if (contactForm) {
    contactForm.addEventListener('submit', (e) => {
        e.preventDefault();
        
        // Simulate sending state
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i><span>Sending...</span>';

        setTimeout(() => {
            submitBtn.style.display = 'none';
            formSuccess.classList.remove('hidden');
            contactForm.reset();
        }, 1200);
    });
}


// --- DYNAMIC FOOTER YEAR ---

const currentYearEl = document.getElementById('current-year');
if (currentYearEl) {
    currentYearEl.textContent = new Date().getFullYear();
}