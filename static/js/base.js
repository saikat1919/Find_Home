function getCookie(name) {
    const prefix = name + '=';
    for (const entry of document.cookie.split(';')) {
        const cookie = entry.trim();
        if (cookie.startsWith(prefix)) {
            return decodeURIComponent(cookie.slice(prefix.length));
        }
    }
    return null;
}
const csrftoken = getCookie('csrftoken');

$.ajaxSetup({
    beforeSend(xhr, settings) {
        if (settings.type === 'POST' && !settings.crossDomain) {
            xhr.setRequestHeader('X-CSRFToken', csrftoken);
        }
    }
});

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

function setupNavigation() {
    $('.navbar-nav .nav-link').on('click', function() {
        if (window.innerWidth <= 992) {
            $('.navbar-collapse').collapse('hide');
        }
    });

    if (window.innerWidth <= 576) {
        $('.dropdown-toggle').on('click', function(e) {
            e.preventDefault();
            $(this).next('.dropdown-menu').toggle();
        });

        $(document).on('click', function(e) {
            if (!$(e.target).closest('.dropdown').length) {
                $('.dropdown-menu').hide();
            }
        });
    }

    $('a[href^="#"]').on('click', function(e) {
        e.preventDefault();
        const target = document.getElementById(this.hash.slice(1));
        if (target) $('html, body').animate({scrollTop: $(target).offset().top - 70}, 600);
    });
}

$(setupNavigation);

$(window).on('orientationchange resize', function() {
    if (window.innerWidth > 992) {
        $('.navbar-collapse').removeClass('show');
        $('.dropdown-menu').hide();
    }
});
