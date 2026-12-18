<?php
// seo-audit WordPress export. Send everything after line 1 (the PHP open tag) to bricks/execute-php.
// Prints base64(gzcompress(JSON)). Decode with scripts/wordpress/decode.py.
// Set $POST_TYPE / $STATUS below if auditing something other than published posts.
$POST_TYPE = 'post';
$STATUS = 'publish';

$active = (array) get_option('active_plugins', []);
$has = fn($f) => in_array($f, $active, true);
$plugin = $has('wordpress-seo/wp-seo.php') ? 'yoast'
    : ($has('seo-by-rank-math/rank-math.php') ? 'rankmath'
    : ($has('autodescription/autodescription.php') ? 'tsf'
    : ($has('all-in-one-seo-pack/all_in_one_seo_pack.php') ? 'aioseo' : 'none')));

$seo = function ($id) use ($plugin) {
    switch ($plugin) {
        case 'yoast':
            return ['title' => get_post_meta($id, '_yoast_wpseo_title', true), 'desc' => get_post_meta($id, '_yoast_wpseo_metadesc', true),
                'kw' => get_post_meta($id, '_yoast_wpseo_focuskw', true), 'noindex' => get_post_meta($id, '_yoast_wpseo_meta-robots-noindex', true) === '1'];
        case 'rankmath':
            $kw = (string) get_post_meta($id, 'rank_math_focus_keyword', true);
            return ['title' => get_post_meta($id, 'rank_math_title', true), 'desc' => get_post_meta($id, 'rank_math_description', true),
                'kw' => trim(explode(',', $kw)[0]), 'noindex' => in_array('noindex', (array) get_post_meta($id, 'rank_math_robots', true), true)];
        case 'tsf':
            return ['title' => get_post_meta($id, '_genesis_title', true), 'desc' => get_post_meta($id, '_genesis_description', true),
                'kw' => '', 'noindex' => (string) get_post_meta($id, '_genesis_noindex', true) === '1'];
        default:
            // Bricks page-settings SEO (used when no SEO plugin is active). Key names vary by version: keep anything SEO-shaped.
            $ps = (array) get_post_meta($id, '_bricks_page_settings', true);
            $pick = array_filter($ps, fn($k) => preg_match('/title|desc|keyword|robots|canonical/i', $k), ARRAY_FILTER_USE_KEY);
            return ['title' => $ps['documentTitle'] ?? '', 'desc' => $ps['metaDescription'] ?? '', 'kw' => $ps['metaKeywords'] ?? '', 'noindex' => false, 'bricks_raw' => $pick];
    }
};

$bricksText = function ($id) {
    $els = get_post_meta($id, defined('BRICKS_DB_PAGE_CONTENT') ? BRICKS_DB_PAGE_CONTENT : '_bricks_page_content_2', true);
    if (!is_array($els)) return ['', []];
    $parts = []; $heads = [];
    foreach ($els as $el) {
        $s = $el['settings'] ?? [];
        foreach (['text', 'content', 'title'] as $k) {
            if (!empty($s[$k]) && is_string($s[$k])) {
                if (($el['name'] ?? '') === 'heading') $heads[] = ($s['tag'] ?? 'h3') . ':' . wp_strip_all_tags($s[$k]);
                $parts[] = $s[$k];
            }
        }
    }
    return [implode("\n", $parts), $heads];
};

$posts = get_posts(['post_type' => $POST_TYPE, 'post_status' => $STATUS, 'numberposts' => -1, 'orderby' => 'date', 'order' => 'ASC']);
$imgUse = [];
$out = ['plugin' => $plugin, 'home' => home_url(), 'tag_noindex' => null, 'posts' => []];
if ($plugin === 'yoast') { $t = get_option('wpseo_titles'); $out['tag_noindex'] = $t['noindex-tax-post_tag'] ?? null; $out['seo_title_template'] = $t['title-post'] ?? ''; }

foreach ($posts as $p) {
    $mode = get_post_meta($p->ID, '_bricks_editor_mode', true);
    $bricksBuilt = $mode === 'bricks';
    if ($bricksBuilt) { [$html, $bheads] = $bricksText($p->ID); }
    else { $html = apply_filters('the_content', $p->post_content); }
    $txt = preg_replace('/<br[^>]*>/i', "\n", $html);
    $txt = preg_replace('/<\/(p|h[1-6]|li|blockquote|div|figcaption)>/i', "\n", $txt);
    $txt = preg_replace('/<li[^>]*>/i', '- ', $txt);
    $txt = html_entity_decode(wp_strip_all_tags($txt), ENT_QUOTES | ENT_HTML5, 'UTF-8');
    $txt = trim(preg_replace("/\n\s*\n+/", "\n", preg_replace("/[ \t]+/", ' ', $txt)));
    preg_match_all('/<h([1-6])[^>]*>(.*?)<\/h\1>/is', $html, $h);
    $heads = $bricksBuilt ? $bheads : array_map(fn($l, $t) => "h$l:" . wp_strip_all_tags($t), $h[1], $h[2]);
    preg_match_all('/<a\s[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)<\/a>/is', $html, $a);
    $int = []; $ext = [];
    $host = parse_url(home_url(), PHP_URL_HOST);
    foreach ($a[1] as $i => $href) {
        $row = [$href, trim(wp_strip_all_tags($a[2][$i]))];
        (str_starts_with($href, '/') || str_contains($href, $host)) ? $int[] = $row : $ext[] = $row;
    }
    preg_match_all('/<img[^>]+>/i', $html, $imgs);
    $body = [];
    foreach ($imgs[0] as $tag) {
        preg_match('/src=["\']([^"\']+)/', $tag, $s); preg_match('/alt=["\']([^"\']*)/', $tag, $al); preg_match('/wp-image-(\d+)/', $tag, $wid);
        $body[] = ['file' => basename($s[1] ?? ''), 'alt' => $al[1] ?? null, 'id' => (int) ($wid[1] ?? 0)];
    }
    $tid = (int) get_post_thumbnail_id($p->ID);
    if ($tid) $imgUse[$tid][] = $p->ID;
    $out['posts'][] = [
        'id' => $p->ID, 'date' => substr($p->post_date, 0, 10), 'modified' => substr($p->post_modified, 0, 10),
        'slug' => $p->post_name, 'title' => $p->post_title, 'url' => get_permalink($p),
        'seo' => $seo($p->ID), 'cats' => wp_get_post_categories($p->ID, ['fields' => 'slugs']),
        'tags' => wp_get_post_tags($p->ID, ['fields' => 'slugs']), 'bricks_built' => $bricksBuilt,
        'words' => str_word_count($txt), 'heads' => $heads, 'int' => $int, 'ext' => $ext, 'body_imgs' => $body,
        'thumb' => $tid ? ['id' => $tid, 'file' => basename((string) get_attached_file($tid)), 'alt' => get_post_meta($tid, '_wp_attachment_image_alt', true), 'title' => get_the_title($tid)] : null,
        'excerpt' => $p->post_excerpt, 'text' => $txt, 'raw' => $bricksBuilt ? null : $p->post_content,
    ];
}
$out['thumb_use'] = $imgUse;
$out['categories'] = array_map(fn($c) => ['slug' => $c->slug, 'name' => $c->name, 'count' => $c->count, 'desc' => wp_strip_all_tags($c->description)], get_categories(['hide_empty' => false]));
$out['tags'] = array_map(fn($t) => ['slug' => $t->slug, 'count' => $t->count], get_tags(['hide_empty' => false]));
$u = get_userdata((int) ($posts[0]->post_author ?? 0));
$out['author'] = $u ? ['id' => $u->ID, 'name' => $u->display_name, 'bio' => $u->description, 'url' => $u->user_url] : null;
echo base64_encode(gzcompress(wp_json_encode($out), 9));
