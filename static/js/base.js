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
