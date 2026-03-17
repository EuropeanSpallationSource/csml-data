# pylint: disable=C0103,
"""Configuration file for the Sphinx documentation builder.

For the full list of built-in configuration values, see the documentation:
https://www.sphinx-doc.org/en/master/usage/configuration.html
"""

import datetime
import sys
from pathlib import Path

import toml  # type: ignore

path = Path("../../")
pyproject_toml_file = path / "pyproject.toml"
pyproject_dict = toml.load(pyproject_toml_file)
project = pyproject_dict["project"]["name"]
author = pyproject_dict["project"]["authors"][0]["name"]

year = datetime.datetime.now().year
copyright = f"{year}, {author}"  # pylint: disable=W0012,C0103, W0622

sys.path.insert(0, str(Path(path, "src").resolve()))


# -- General configuration ---------------------------------------------------
extensions: list[str] = [
    "myst_nb",
    "sphinx.ext.autodoc",
    "sphinx_autodoc_typehints",
    "sphinx.ext.napoleon",
    "sphinx.ext.intersphinx",
    "sphinx.ext.viewcode",
]

exclude_patterns: list[str] = []
autodoc_member_order = "bysource"

# -- Options for myst-nb (notebook execution) --------------------------------
nb_execution_mode = "auto"
nb_execution_raise_on_error = False
nb_execution_allow_errors = True


# -- Options for HTML output -------------------------------------------------
html_theme = "pydata_sphinx_theme"

# -- Options for autodoc ----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/extensions/autodoc.html#configuration

# Automatically extract typehints when specified and place them in
# descriptions of the relevant function/method.
autodoc_typehints = "description"

# Don't show class signature with the class' name.
autodoc_class_signature = "separated"

# -- Options for intersphinx -------------------------------------------------
intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "pandas": ("https://pandas.pydata.org/docs/", None),
    "pyarrow": ("https://arrow.apache.org/docs/", None),
    "numpy": ("https://numpy.org/doc/stable/", None),
}
