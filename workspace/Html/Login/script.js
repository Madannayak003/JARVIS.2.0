document.getElementById('loginForm').addEventListener('submit', function(e) {
    e.preventDefault();
    
    const email = document.getElementById('email').value.trim();
    const password = document.getElementById('password').value;
    const errorMessage = document.getElementById('errorMessage');

    // Reset error message
    errorMessage.style.display = 'none';
    errorMessage.textContent = '';

    // Basic validation
    if (!email || !password) {
        showError('Please fill in all fields.');
        return;
    }

    // Email format validation
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email)) {
        showError('Please enter a valid email address.');
        return;
    }

    // Simulate login request
    const submitBtn = document.querySelector('.submit-btn');
    submitBtn.textContent = 'Signing in...';
    submitBtn.disabled = true;

    setTimeout(() => {
        // Mock successful login response
        alert(`Login successful for ${email}!`);
        submitBtn.textContent = 'Sign In';
        submitBtn.disabled = false;
        document.getElementById('loginForm').reset();
    }, 1000);

    function showError(message) {
        errorMessage.textContent = message;
        errorMessage.style.display = 'block';
    }
});