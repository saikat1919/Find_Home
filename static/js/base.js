function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}
const csrftoken = getCookie('csrftoken');

$.ajaxSetup({
    beforeSend(xhr, settings) {
        if (settings.type === 'POST' && !settings.crossDomain) {
            xhr.setRequestHeader('X-CSRFToken', csrftoken);
        }
    }
});

$('[data-save-url]').on('click', function() {
    const btn = $(this);
    const originalHtml = btn.html();

    btn.html('<i class="fas fa-spinner fa-spin"></i> Saving...');
    btn.prop('disabled', true);

    $.post(this.dataset.saveUrl)
    .done(function(data) {
        if (data.saved) {
            btn.html('<i class="fas fa-heart"></i> Saved');
            btn.removeClass('btn-outline-danger').addClass('btn-danger');
        } else {
            btn.html('<i class="far fa-heart"></i> Save');
            btn.removeClass('btn-danger').addClass('btn-outline-danger');
        }
    })
    .fail(function() {
        btn.html(originalHtml);
        alert('Failed to save listing. Please try again.');
    })
    .always(function() {
        btn.prop('disabled', false);
    });
});

$('[data-interest-url]').on('click', function() {
    const btn = $(this);
    const originalText = btn.text();

    btn.html('<i class="fas fa-spinner fa-spin"></i> Processing...');
    btn.prop('disabled', true);

    $.post(this.dataset.interestUrl)
    .done(function(data) {
        if (data.success) {
            if (window.innerWidth <= 576) {
                btn.parent().append('<div class="alert alert-success mt-2 mb-0 py-2 px-3 small">' + data.message + '</div>');
                setTimeout(() => {
                    btn.parent().find('.alert').fadeOut();
                }, 3000);
            } else {
                alert(data.message);
            }
            btn.html('<i class="fas fa-check"></i> Interest Shown').removeClass('btn-primary').addClass('btn-success');
        } else {
            alert(data.message);
            btn.text(originalText).prop('disabled', false);
        }
    })
    .fail(function() {
        btn.text(originalText).prop('disabled', false);
        alert('Failed to show interest. Please try again.');
    });
});

$(document).ready(function() {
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
        const target = $(this.getAttribute('href'));
        if (target.length) {
            $('html, body').animate({
                scrollTop: target.offset().top - 70
            }, 600);
        }
    });
});

$(window).on('orientationchange resize', function() {
    if (window.innerWidth > 992) {
        $('.navbar-collapse').removeClass('show');
        $('.dropdown-menu').hide();
    }
});
