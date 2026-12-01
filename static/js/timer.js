document.addEventListener('DOMContentLoaded', () => {
    const timerEl = document.getElementById('quiz-timer');
    const formEl = document.getElementById('quiz-attempt-form');
    const expiredAlertEl = document.getElementById('timer-expired-alert');

    if (!timerEl || !formEl) {
        return;
    }

    const expiresAtMs = Date.parse(timerEl.dataset.expiresAt);
    const totalSeconds = parseInt(timerEl.dataset.totalSeconds || '0', 10);
    let submitted = false;

    function formatTime(sec) {
        const clamped = Math.max(0, sec);
        const mins = Math.floor(clamped / 60);
        const secs = clamped % 60;
        return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    }

    function updateTimer() {
        const remainingMs = expiresAtMs - Date.now();
        const remainingSec = Math.ceil(remainingMs / 1000);

        timerEl.textContent = formatTime(remainingSec);

        if (totalSeconds > 0 && remainingSec <= Math.ceil(totalSeconds * 0.2)) {
            timerEl.classList.remove('bg-primary', 'bg-warning', 'text-dark');
            timerEl.classList.add('bg-danger');
        } else if (totalSeconds > 0 && remainingSec <= Math.ceil(totalSeconds * 0.4)) {
            timerEl.classList.remove('bg-primary', 'bg-danger');
            timerEl.classList.add('bg-warning', 'text-dark');
        }

        if (remainingMs <= 0 && !submitted) {
            submitted = true;
            clearInterval(intervalId);
            if (expiredAlertEl) {
                expiredAlertEl.classList.remove('d-none');
            }
            formEl.submit();
        }
    }

    updateTimer();
    const intervalId = setInterval(updateTimer, 500);
});
