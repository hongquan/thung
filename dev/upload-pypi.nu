#!/usr/bin/env nu

# Upload thung wheels/sdists to the public R2 bucket and regenerate the
# PEP 503 simple index consumed by pip/uv.
# To agents: Keep function type annotation.

const BUCKET = 'quan-pypi'
const PUB_URL = 'https://pub-2a6a5dfa339f47faac9350175943f995.r2.dev'
const PKG = 'thung'
const DIST = 'dist'
const REQUIRES_PYTHON = '>=3.14'

const BASE_DIR = path self | path dirname | path dirname

def mime-for [file: string]: nothing -> string {
    if ($file | str ends-with '.whl') {
        'application/zip'
    } else if ($file | str ends-with '.tar.gz') {
        'application/gzip'
    } else {
        'application/octet-stream'
    }
}

def cf-flags [dry_run: bool]: nothing -> list<string> {
    if $dry_run { ['--dry-run'] } else { [] }
}

def main [
    --dry-run  # pass --dry-run to cf; nothing is uploaded
]: nothing -> nothing {
    let dry = (cf-flags $dry_run)
    let src = ($BASE_DIR | path join $DIST)

    let files = (glob $"($src)/*.{whl,tar.gz}" | sort)
    if ($files | is-empty) {
        error make {msg: $"no .whl/.tar.gz artifacts in ($src) — run 'just build' first"}
    }

    print $"Uploading ($files | length) artifacts to bucket ($BUCKET)..."
    for f in $files {
        let key = $'packages/($f | path basename)'
        print $"  ($key)"
        ^cf r2 objects put $key --bucket-name $BUCKET --file $f --content-type (mime-for $f) ...$dry
    }

    let links = $files | each {|f|
        let name = $f | path basename
        let sha = open --raw $f | hash sha256
        $'<a data-requires-python="($REQUIRES_PYTHON | str replace -a '>' '&gt;')" href="/packages/($name)#sha256=($sha)">($name)</a><br/>'
    }
    let html = [
        '<!DOCTYPE html><html><body>'
        ($links | str join "\n")
        '</body></html>'
    ] | str join "\n"

    let index = (mktemp --suffix '.html')
    $html | save --force $index
    # r2.dev serves by exact key only, so the PEP 503 URL 'simple/<name>/'
    # must exist as an object with a trailing-slash key.
    for key in [$'simple/($PKG)/' $'simple/($PKG)/index.html'] {
        print $"Uploading ($key)"
        ^cf r2 objects put $key --bucket-name $BUCKET --file $index --content-type text/html ...$dry
    }

    print $"\nInstall with:\n  uv pip install --extra-index-url ($PUB_URL)/simple/ ($PKG)"
}
