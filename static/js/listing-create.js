document.addEventListener('DOMContentLoaded', function() {
    const inputs = document.querySelectorAll('input[type="text"], input[type="email"], input[type="number"], textarea, select');
    inputs.forEach(input => {
        input.classList.add('form-control');
    });
});
