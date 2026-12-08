document.addEventListener('DOMContentLoaded', function() {
    const inputs = document.querySelectorAll('input[type="text"], input[type="email"], input[type="password"], select');
    inputs.forEach(input => {
        input.classList.add('form-control');
    });

    const userTypeRadios = document.querySelectorAll('input[name="user_type"]');
    userTypeRadios.forEach(radio => {
        radio.addEventListener('change', function() {
            document.querySelectorAll('.card').forEach(card => {
                card.classList.remove('border-primary');
            });

            if (this.checked) {
                this.closest('.card').classList.add('border-primary');
            }
        });
    });
});
