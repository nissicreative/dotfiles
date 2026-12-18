<?php

/*
 * WPCodeBox: PHP, Plugins Loaded (default hook), always on. Fill in both hosts.
 * After cutover the staging hostname still reaches the same WordPress install, and core only redirects
 * www/non-www variants, so staging would serve a duplicate of the live site. This 301s every staging request
 * to production, except the REST API, so an MCP connection still pointed at staging keeps working until it is
 * re-added with the production URL. Delete the snippet once the staging domain is removed from the host.
 *
 * Keep the staging host split into two strings. The cutover search-replace runs on every table, WPCodeBox's
 * included; a literal staging host would be rewritten to the production host and the snippet would redirect
 * production to itself in a loop.
 */

add_action('init', function () {
    $stagingHost = 'staging.' . 'example.com';
    $productionUrl = 'https://example.com';

    $host = strtolower($_SERVER['HTTP_HOST'] ?? '');
    $uri = $_SERVER['REQUEST_URI'] ?? '/';

    if ($host !== $stagingHost) {
        return;
    }

    if (str_starts_with($uri, '/wp-json/') || isset($_GET['rest_route'])) {
        return;
    }

    wp_redirect($productionUrl . $uri, 301);
    exit;
}, 0);
