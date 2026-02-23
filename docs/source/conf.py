# pylint: disable=C0103,
"""Configuration file for the Sphinx documentation builder.

For the full list of built-in configuration values, see the documentation:
https://www.sphinx-doc.org/en/master/usage/configuration.html
"""

import datetime
import sys
from os import listdir
from pathlib import Path

import toml  # type: ignore

path = Path("../../")
pyproject_toml_file = path / "pyproject.toml"
pyproject_dict = toml.load(pyproject_toml_file)
project = pyproject_dict["project"]["name"]
author = pyproject_dict["project"]["authors"][0]["name"]

year = datetime.datetime.now().year
copyright = f"{year}, {author}"  # pylint: disable=W0012,C0103, W0622

# sys.path.insert(0, str(Path(path, f"src/{project}").resolve()))
sys.path.append(str(Path(path, f"src/{project}").resolve()))


# -- General configuration ---------------------------------------------------
extensions: list[str] = [
    "myst_nb",
    "sphinx.ext.autodoc",
    "sphinx_autodoc_typehints",
    "sphinx.ext.napoleon",
]

exclude_patterns: list[str] = []
autodoc_member_order = "bysource"


# -- Options for HTML output -------------------------------------------------
html_theme = "pydata_sphinx_theme"

# -- Options for autodoc ----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/extensions/autodoc.html#configuration

# Automatically extract typehints when specified and place them in
# descriptions of the relevant function/method.
autodoc_typehints = "description"

# Don't show class signature with the class' name.
autodoc_class_signature = "separated"


# -- Autogenerate notebook.rst ---------------------------------------------------

notebooks = [f for f in listdir("./notebooks") if f.endswith(".ipynb")]

with open("notebooks.rst", "w", encoding="utf-8") as f:
    f.write("Notebooks\n")
    f.write("=========\n")
    f.write("..  toctree::\n")
    f.write("   :maxdepth: 2\n")
    f.write("   :caption: Contents:\n")
    f.write("\n")
    for n in notebooks:
        f.write(f"   notebooks/{n}\n")
