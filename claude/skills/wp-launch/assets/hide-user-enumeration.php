<?php

/*
 * WPCodeBox: PHP, Plugins Loaded (default hook), always on.
 * Redirects author archives (including ?author=N, before core's canonical redirect can leak the slug)
 * to the home page, and removes the REST users endpoints for logged-out requests.
 * Skip on sites that use author archives (multi-author blogs).
 */

add_action('template_redirect', function () {
    if (! is_author()) {
        return;
    }

    wp_safe_redirect(home_url('/'), 301);
    exit;
}, 1);

add_filter('rest_endpoints', function (array $endpoints): array {
    if (is_user_logged_in()) {
        return $endpoints;
    }

    unset($endpoints['/wp/v2/users'], $endpoints['/wp/v2/users/(?P<id>[\d]+)']);

    return $endpoints;
});
