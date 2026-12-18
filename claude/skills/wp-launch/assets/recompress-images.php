<?php

/*
 * WPCodeBox: PHP, one-time. The user sets Run type to "Manual (On Demand)" in the WPCodeBox UI and clicks Run
 * (the MCP can't set runType). Fill in $ids and $optionKey before creating the snippet.
 *
 * Re-saves each attachment's original at JPEG/WebP quality $quality, in place, and regenerates its sizes, so
 * attachment IDs and URLs don't change and no Bricks element needs repointing. Guarded by an option so it
 * never runs twice, even if someone enables it as an always-on snippet by mistake.
 */

$ids = [/* attachment IDs */];
$quality = 70;
$optionKey = 'wp_launch_images_recompressed';

if (get_option($optionKey)) {
    echo "Already done.\n";

    return;
}

require_once ABSPATH . 'wp-admin/includes/image.php';

foreach ($ids as $id) {
    $file = get_attached_file($id);

    if (! $file || ! file_exists($file)) {
        echo "Attachment {$id}: file not found\n";

        continue;
    }

    $before = filesize($file);
    $editor = wp_get_image_editor($file);

    if (is_wp_error($editor)) {
        echo "Attachment {$id}: {$editor->get_error_message()}\n";

        continue;
    }

    $editor->set_quality($quality);
    $saved = $editor->save($file);

    if (is_wp_error($saved)) {
        echo "Attachment {$id}: {$saved->get_error_message()}\n";

        continue;
    }

    clearstatcache(true, $file);
    wp_update_attachment_metadata($id, wp_generate_attachment_metadata($id, $file));

    printf("Attachment %d: %d KB -> %d KB\n", $id, round($before / 1024), round(filesize($file) / 1024));
}

update_option($optionKey, true, false);
