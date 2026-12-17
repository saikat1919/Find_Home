async function toggleSavedListing() {
    const button = $(this);
    const originalHtml = button.html();

    button.html('<i class="fas fa-spinner fa-spin"></i> Saving...');
    button.prop('disabled', true);

    try {
        const data = await $.post(this.dataset.saveUrl);
        if (data.saved) {
            button.html('<i class="fas fa-heart"></i> Saved');
            button.removeClass('btn-outline-danger').addClass('btn-danger');
        } else {
            button.html('<i class="far fa-heart"></i> Save');
            button.removeClass('btn-danger').addClass('btn-outline-danger');
        }
    } catch {
        button.html(originalHtml);
        alert('Failed to save listing. Please try again.');
    } finally {
        button.prop('disabled', false);
    }
}

function showInterestConfirmation(button, message) {
    if (window.innerWidth > 576) {
        alert(message);
        return;
    }

    const container = button.parent();
    const notice = $('<div class="alert alert-success mt-2 mb-0 py-2 px-3 small"></div>');
    container.append(notice.text(message));
    setTimeout(() => container.find('.alert').fadeOut(), 3000);
}

async function showInterest() {
    const button = $(this);
    const originalText = button.text();
    button.html('<i class="fas fa-spinner fa-spin"></i> Processing...');
    button.prop('disabled', true);

    let errorMessage;
    try {
        const data = await $.post(this.dataset.interestUrl);
        if (data.success) {
            showInterestConfirmation(button, data.message);
            button.html('<i class="fas fa-check"></i> Interest Shown');
            button.removeClass('btn-primary').addClass('btn-success');
            return;
        }
        errorMessage = data.message;
    } catch {
        errorMessage = 'Failed to show interest. Please try again.';
    }
    button.text(originalText).prop('disabled', false);
    alert(errorMessage);
}

$('[data-save-url]').on('click', toggleSavedListing);
$('[data-interest-url]').on('click', showInterest);
