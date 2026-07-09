# pylint: disable=C0103,
"""Configuration file for the Sphinx documentation builder.

For the full list of built-in configuration values, see the documentation:
https://www.sphinx-doc.org/en/master/usage/configuration.html
"""

import datetime
import os
import sys
import typing
from pathlib import Path

import toml  # type: ignore

# Pin TIMEZONE for the docs build. csml_data._environment reads it at
# module-import time, so the dtype shown in notebook info() outputs would
# otherwise reflect whatever TIMEZONE the build host has set.
os.environ.setdefault("TIMEZONE", "UTC")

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

# typehints_formatter (defined below) is a function and Sphinx's config-cache
# pickler can't serialise it. The warning is harmless -- Sphinx just rebuilds
# from scratch instead of using the cached config.
suppress_warnings = ["config.cache"]

# -- Options for myst-nb (notebook execution) --------------------------------
# "auto" executes only notebooks without stored outputs: keep the executable
# notebooks output-free in git so every docs build genuinely re-runs them.
nb_execution_mode = "auto"
# A notebook that errors must fail the build, not render its traceback into
# the published docs.
nb_execution_raise_on_error = True
nb_execution_allow_errors = False
# archived_data.ipynb hits a live EPICS Archiver Appliance and times out under
# sphinx-build. Ship its committed outputs instead of re-executing it; it must
# be validated by a manual run when the APIs it demonstrates change (see
# CLAUDE.md "Docs & notebooks").
nb_execution_excludepatterns = ["archived_data.ipynb"]


# -- Options for HTML output -------------------------------------------------
html_theme = "pydata_sphinx_theme"

# -- Options for autodoc ----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/extensions/autodoc.html#configuration

# Automatically extract typehints when specified and place them in
# descriptions of the relevant function/method.
autodoc_typehints = "description"

# Don't show class signature with the class' name.
autodoc_class_signature = "separated"

# Skip sphinx_autodoc_typehints' automatic ``:rtype:`` injection when the
# docstring already documents the return type. The injection produced a
# duplicate field that confused docutils' field-list parser whenever a
# subsequent ``:param`` body wrapped onto a continuation line beginning with
# an inline literal (see :meth:`ArchiveReader.get_data_json`).
typehints_document_rtype = False


def typehints_formatter(annotation, _config):
    """Render TypeVars as their bare name instead of the full constructor.

    By default ``sphinx_autodoc_typehints`` expands every TypeVar inline as
    ``TypeVar('ScalarT', bound=Scalar)``, which clutters parameter
    annotations like ``lowAlarmLimit: ScalarT``. The TypeVars themselves
    are documented where they are defined; rendering the bare name keeps
    function signatures readable.
    """
    if isinstance(annotation, typing.TypeVar):
        return f"``{annotation.__name__}``"
    return None

# -- Options for intersphinx -------------------------------------------------
intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "pandas": ("https://pandas.pydata.org/docs/", None),
    "pyarrow": ("https://arrow.apache.org/docs/", None),
    "numpy": ("https://numpy.org/doc/stable/", None),
}

# -- Options for nitpicky mode ----------------------------------------------
# These references autodoc emits but cannot resolve. p4p doesn't ship a Sphinx
# inventory, the typing-alias prefixes (``tp.``) and TypeVars are private to
# this codebase, and ``pandas.core.frame.DataFrame`` is the internal path that
# pandas type-hints resolve to (the public path is ``pandas.DataFrame``).
nitpick_ignore_regex = [
    ("py:class", r"p4p\..*"),
    ("py:obj", r"p4p\..*"),
    ("py:class", r"tp\..*"),
    ("py:data", r"typing\..*"),
    ("py:class", r"pandas\.(core|_libs)\..*"),
    ("py:class", r"_pd\..*"),
    ("py:class", r"_pa\..*"),
    ("py:class", r"pa\..*"),
    ("py:class", r"_type_"),
    # TypeVars defined inside csml_data render as bare names that autodoc
    # cannot cross-reference (e.g. T, ScalarBaseT, NumberArrayT).
    ("py:class", r"[A-Z][A-Za-z]*T"),
    ("py:class", r"^T$"),
    ("py:obj", r"csml_data\..*\.[A-Z][A-Za-z]*T"),
    ("py:class", r"csml_data\.schema\._utils\.T"),
    ("py:class", r"csml_data\.convert\.p4p2arrow\.T"),
    ("py:obj", r"csml_data\.convert\.p4p2arrow\.T"),
    # Local TypeAliases not registered as autodoc targets:
    # csml_data.schema.data_type.{Schema, ArrayFieldSchema, StructFieldSchema}
    # csml_data.convert._p4p_types.{P4pTypeSpec, P4pTuple, P4pBasic, P4pBasicArray}
    ("py:class", r"^(Schema|ArrayFieldSchema|StructFieldSchema)$"),
    ("py:class", r"^P4p[A-Za-z]+$"),
]
