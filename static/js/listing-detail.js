$('[data-comment-form]').on('submit', function(event) {
    event.preventDefault();

    $.post(this.action, $(this).serialize(), function(data) {
        if (data.success) {
            location.reload();
        }
    });
});

$('[data-reply-toggle]').on('click', function() {
    const replyForm = document.getElementById(this.getAttribute('aria-controls'));
    replyForm.classList.toggle('d-none');
});

$('#reportForm').on('submit', function(e) {
    e.preventDefault();

    $.post(this.action, $(this).serialize(), function(data) {
        if (data.success) {
            alert(data.message);
            $('#reportModal').modal('hide');
        } else {
            alert(data.message);
        }
    });
});
