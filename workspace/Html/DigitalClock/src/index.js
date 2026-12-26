document.addEventListener('DOMContentLoaded', () => {
    const hoursEl = document.getElementById('hours');
    const minutesEl = document.getElementById('minutes');
    const secondsEl = document.getElementById('seconds');
    const ampmEl = document.getElementById('ampm');
    const dateDisplayEl = document.getElementById('dateDisplay');
    const formatToggleBtn = document.getElementById('formatToggle');

    let is24HourFormat = false;

    function updateClock() {
        const now = new Date();

        // Date formatting
        const options = { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' };
        dateDisplayEl.textContent = now.toLocaleDateString(undefined, options);

        // Time formatting
        let hours = now.getHours();
        const minutes = now.getMinutes();
        const seconds = now.getSeconds();

        if (!is24HourFormat) {
            const ampm = hours >= 12 ? 'PM' : 'AM';
            hours = hours % 12;
            hours = hours ? hours : 12; // the hour '0' should be '12'
            ampmEl.textContent = ampm;
            ampmEl.style.display = 'inline';
        } else {
            ampmEl.style.display = 'none';
        }

        hoursEl.textContent = String(hours).padStart(2, '0');
        minutesEl.textContent = String(minutes).padStart(2, '0');
        secondsEl.textContent = String(seconds).padStart(2, '0');
    }

    formatToggleBtn.addEventListener('click', () => {
        is24HourFormat = !is24HourFormat;
        formatToggleBtn.textContent = is24HourFormat ? 'Switch to 12H' : 'Switch to 24H';
        updateClock();
    });

    // Initial call
    updateClock();

    // Update every second
    setInterval(updateClock, 1000);
});