# thung build & publish tasks

default:
    @just --list

# build wheel + sdist
build:
    uv build

# build, then upload artifacts to the quan-pypi R2 bucket and regenerate the index
upload: build
    nu dev/upload-pypi.nu
