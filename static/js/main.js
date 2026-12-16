(function ($) {
    "use strict";

    // Spinner
    var spinner = function () {
        setTimeout(function () {
            if ($('#spinner').length > 0) {
                $('#spinner').removeClass('show');
            }
        }, 1);
    };
    spinner();
    
    
    // Initiate the wowjs
    new WOW().init();
        

    // Sticky navbar
    $(window).on("scroll", function () {
        $("#mainNav").toggleClass("scrolled", $(window).scrollTop() > 50);
    }).trigger("scroll");


    // Smooth scrolling for internal links
    $('a[href^="#"]').on("click", function (event) {
        const targetId = $(this).attr("href");
        const $target = $(targetId);

        if (!targetId || targetId === "#" || !$target.length) return;

        event.preventDefault();

        const navHeight = $("#mainNav").outerHeight();

        $("html, body").animate({
            scrollTop: $target.offset().top - navHeight - 0
        }, 600);

        if ($("#navMenu").hasClass("show")) {
            bootstrap.Collapse.getOrCreateInstance(
                document.getElementById("navMenu")
            ).hide();
        }
    });


    // Back to top button
    const $backToTop = $("#backToTop");

    $(window).on("scroll", function () {
        $backToTop.toggleClass("show", $(window).scrollTop() > 500);
    }).trigger("scroll");

    $backToTop.on("click", function () {
        $("html, body").animate({
            scrollTop: 0
        }, 600);
    });


    // Stats counter
    $('[data-toggle="counter-up"]').counterUp({
        delay: 10,
        time: 2000
    });

})(jQuery);

