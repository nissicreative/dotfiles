<?php

/*
 * Survey outdated direct Composer and npm dependencies for the project in the
 * current working directory, classify each as a safe update (latest fits the
 * existing constraint) or a major update (latest is outside it), and flag any
 * packages listed under a "Dependency Holds" heading in the project CLAUDE.md.
 *
 * Usage: php outdated.php [--json]
 */

$cwd = getcwd();
$asJson = in_array('--json', $argv, true);

$holds = readHolds($cwd);
$nodeBin = findHerdNodeBin($cwd);

$result = [
    'node_bin' => $nodeBin,
    'holds' => $holds,
    'composer' => file_exists("{$cwd}/composer.json") ? surveyComposer($cwd, $holds) : null,
    'npm' => file_exists("{$cwd}/package.json") ? surveyNpm($cwd, $holds, $nodeBin) : null,
];

if ($asJson) {
    echo json_encode($result, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES).PHP_EOL;

    exit(0);
}

printReport($result);

function readHolds(string $cwd): array
{
    $holds = [];

    foreach (["{$cwd}/CLAUDE.md", "{$cwd}/.claude/CLAUDE.md", "{$cwd}/.ai/project.md"] as $file) {
        if (! file_exists($file)) {
            continue;
        }

        $inSection = false;

        foreach (file($file) as $line) {
            if (preg_match('/^#+\s*(.+)$/', $line, $heading)) {
                $inSection = stripos($heading[1], 'dependency holds') !== false;

                continue;
            }

            if (! $inSection) {
                continue;
            }

            if (preg_match('/^\s*[-*]\s*`([^`]+)`\s*[:\-—–]*\s*(.*)$/u', $line, $match)) {
                $holds[trim($match[1])] = trim($match[2]);
            }
        }
    }

    return $holds;
}

function findHerdNodeBin(string $cwd): ?string
{
    $base = getenv('HOME').'/Library/Application Support/Herd/config/nvm/versions/node';

    if (! is_dir($base)) {
        return null;
    }

    $versions = array_map('basename', glob("{$base}/v*", GLOB_ONLYDIR) ?: []);

    if ($versions === []) {
        return null;
    }

    usort($versions, fn ($a, $b) => version_compare(ltrim($b, 'v'), ltrim($a, 'v')));

    $wanted = file_exists("{$cwd}/.nvmrc")
        ? ltrim(trim(file_get_contents("{$cwd}/.nvmrc")), 'v')
        : null;

    if ($wanted) {
        foreach ($versions as $version) {
            if (str_starts_with(ltrim($version, 'v'), $wanted)) {
                return "{$base}/{$version}/bin";
            }
        }
    }

    return "{$base}/{$versions[0]}/bin";
}

function surveyComposer(string $cwd, array $holds): array
{
    $manifest = json_decode(file_get_contents("{$cwd}/composer.json"), true);
    $devPackages = array_keys($manifest['require-dev'] ?? []);

    exec('composer outdated --direct --format=json 2>/dev/null', $output, $exitCode);

    $data = json_decode(implode("\n", $output), true);

    if (! is_array($data)) {
        return ['error' => 'composer outdated failed (check auth for private repositories)', 'packages' => []];
    }

    $packages = [];

    foreach ($data['installed'] ?? [] as $package) {
        $name = $package['name'];

        if (($package['latest-status'] ?? '') === 'up-to-date') {
            continue;
        }

        $isMajor = ($package['latest-status'] ?? '') === 'update-possible';

        $packages[] = [
            'name' => $name,
            'dev' => in_array($name, $devPackages, true),
            'constraint' => $manifest['require'][$name] ?? $manifest['require-dev'][$name] ?? null,
            'current' => $package['version'],
            'latest' => $package['latest'],
            'type' => $isMajor ? 'major' : 'safe',
            'held' => array_key_exists($name, $holds),
            'abandoned' => $package['abandoned'] ?? false,
        ];
    }

    return ['packages' => $packages];
}

function surveyNpm(string $cwd, array $holds, ?string $nodeBin): array
{
    $manifest = json_decode(file_get_contents("{$cwd}/package.json"), true);
    $devPackages = array_keys($manifest['devDependencies'] ?? []);

    $path = $nodeBin
        ? escapeshellarg($nodeBin.':'.getenv('PATH'))
        : escapeshellarg(getenv('PATH'));

    exec("PATH={$path} npm outdated --json 2>/dev/null", $output);

    $data = json_decode(implode("\n", $output), true);

    if (! is_array($data)) {
        return ['error' => 'npm outdated failed (is node_modules installed?)', 'packages' => []];
    }

    $packages = [];

    foreach ($data as $name => $package) {
        if (isset($package[0])) {
            $package = $package[0];
        }

        $isMajor = ($package['wanted'] ?? null) !== ($package['latest'] ?? null);

        $packages[] = [
            'name' => $name,
            'dev' => in_array($name, $devPackages, true),
            'constraint' => $manifest['dependencies'][$name] ?? $manifest['devDependencies'][$name] ?? null,
            'current' => $package['current'] ?? 'missing',
            'wanted' => $package['wanted'] ?? null,
            'latest' => $package['latest'] ?? null,
            'type' => $isMajor ? 'major' : 'safe',
            'held' => array_key_exists($name, $holds),
            'abandoned' => false,
        ];
    }

    return ['packages' => $packages];
}

function printReport(array $result): void
{
    echo 'Node bin: '.($result['node_bin'] ?? 'none found (using PATH)').PHP_EOL;

    if ($result['holds'] !== []) {
        echo PHP_EOL.'Holds from CLAUDE.md:'.PHP_EOL;

        foreach ($result['holds'] as $name => $reason) {
            echo "  - {$name}: {$reason}".PHP_EOL;
        }
    }

    foreach (['composer' => 'Composer', 'npm' => 'npm'] as $key => $label) {
        $section = $result[$key];

        if ($section === null) {
            continue;
        }

        echo PHP_EOL."== {$label} ==".PHP_EOL;

        if (isset($section['error'])) {
            echo "  ERROR: {$section['error']}".PHP_EOL;

            continue;
        }

        if ($section['packages'] === []) {
            echo '  Everything is up to date.'.PHP_EOL;

            continue;
        }

        foreach (['safe' => 'Safe (within constraint)', 'major' => 'Major (outside constraint)'] as $type => $heading) {
            $rows = array_filter($section['packages'], fn ($p) => $p['type'] === $type);

            if ($rows === []) {
                continue;
            }

            echo PHP_EOL."  {$heading}:".PHP_EOL;

            foreach ($rows as $p) {
                $flags = array_filter([
                    $p['dev'] ? 'dev' : null,
                    $p['held'] ? 'HELD' : null,
                    $p['abandoned'] ? 'ABANDONED'.(is_string($p['abandoned']) ? " → {$p['abandoned']}" : '') : null,
                ]);

                $flagText = $flags ? ' ['.implode(', ', $flags).']' : '';

                echo sprintf('    %-40s %-12s %s → %s%s', $p['name'], $p['constraint'] ?? '', $p['current'], $p['latest'], $flagText).PHP_EOL;
            }
        }
    }
}
