from importlib import metadata

try:
    version = metadata.version('thung')
except metadata.PackageNotFoundError:
    version = '0.0.0'

project = 'thung'
author = 'quan'
copyright = f'2026, {author}'
release = version

extensions = ['sphinx.ext.autodoc']

autodoc_typehints = 'description'

html_static_path = ['_static']
html_css_files = ['kbd.css']
