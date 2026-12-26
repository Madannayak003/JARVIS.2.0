document.addEventListener('DOMContentLoaded', () => {
    const togglePassword = document.getElementById('togglePassword');
    const passwordInput = document.getElementById('password');
    const loginForm = document.getElementById('loginForm');

    // Toggle password visibility
    togglePassword.addEventListener('click', () => {
        const type = passwordInput.getAttribute('type') === 'password' ? 'text' : 'password';
        passwordInput.setAttribute('type', type);
        
        if (type === 'text') {
            togglePassword.classList.remove('fa-eye');
            togglePassword.classList.add('fa-eye-slash');
        } else {
            togglePassword.classList.remove('fa-eye-slash');
            togglePassword.classList.add('fa-eye');
        }
    });

    // Form submission simulation
    loginForm.addEventListener('submit', (e) => {
        e.preventDefault();
        
        const email = document.getElementById('email').value;
        const password = document.getElementById('password').value;
        const remember = document.getElementById('remember').checked;
        const submitBtn = loginForm.querySelector('.submit-btn');
        const btnText = submitBtn.querySelector('span');
        const btnIcon = submitBtn.querySelector('i');

        // Simple loading state feedback
        btnText.textContent = 'Signing in...';
        btnIcon.className = 'fa-solid fa-spinner fa-spin';
        submitBtn.disabled = true;

        setTimeout(() => {
            alert(`Login Attempt Successful!\nEmail: ${email}\nRemember Me: ${remember}`);
            btnText.textContent = 'Sign In';
            btnIcon.className = 'fa-solid fa-arrow-right';
            submitBtn.disabled = false;
        }, 1200);
    });
});