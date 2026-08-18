csml_data
=========
A Python library bridging EPICS control system data (via p4p) and Python data analysis tools (PyArrow, pandas).

The package is a prototype/proof of concept for easier access to control system data from EPICS using Python.
It bridges the gap between p4p and Python packages for data analysis and machine learning.

The initial purpose of this project was to investigate if the PyArrow data classes could be used directly,
without the p4p classes. The package has been designed not to exclude other frameworks than PyArrow.

Documentation
-------------
The full API documentation and user guides are published at
https://ics-csml.pages.ess.eu/ctrl-data/csml-data/index.html.

GitHub mirror
-------------
Development, issue tracking and merge requests happen on ESS GitLab:
https://gitlab.esss.lu.se/ics-csml/ctrl-data/csml-data. The copy at
https://github.com/EuropeanSpallationSource/csml-data is a read-only push
mirror — please do not push or open pull requests there. Note that the
installation instructions below require access to the ESS network
(Artifactory).

Intended use
------------
1. Select or create data type

   a. Select a schema for normative type classes already defined and documented in the module ``schema``.
      For example, ``NTNDArray[Array[Long]]``. Schemas are based on Python type hinting, Generic classes
      and wrapper classes, that carry all information needed for creation of p4p or Arrow data types.

   b. Alternatively, use the module ``schema.datamodel`` to create customised data schema for scalar,
      array, structured and variant data. The base classes ``Struct``, ``Variant`` and ``Scalar`` need
      to be subclassed, see module ``schema.normative_types`` for examples. A subclass of the base class
      ``Variant`` is defined by one class parameter of type ``TypeVar``. Functions ``type_variant`` and
      ``type_struct`` in the ``schema.data_type`` module can be used to create subclasses dynamically.
      (Explicit class declaration, with documentation, is however preferred).

2. Convert data

   a. Use the ``convert.p4p2arrow`` module to automatically identify or generate p4p and PyArrow data
      types from the data schema. Then, convert the actual data in between. In this case, the wrapper
      classes defined in module ``schema.datamodel`` are used for conversion between data types only
      and are not used to wrap the data.

   b. Alternatively, use the module ``convert.p4p2pandas`` to convert a list of p4p values of the same
      type to a flattened pandas DataFrame that includes all metadata. The module includes functions to
      both convert p4p Values to pandas DataFrames, and to revert a flattened pandas DataFrame to a list
      of p4p values. See example in ``notebooks/p4p2dataframe.ipynb``.

   c. Alternatively, use customised ``Array``, ``Scalar``, ``Variant`` and ``Struct`` classes defined in
      the ``schema.datamodel`` module to wrap data. The ``Array`` and ``Struct`` classes implement the
      Python protocols ``Sequence`` and ``Mapping``, respectively.

3. Resample data in pandas, using time integrals. The result is a pandas DataFrame that can be converted
   to a p4p list of normative type ``NTAggregate``.
   See example in ``docs/source/notebooks/time_average.ipynb``.

4. Retrieve archived data

   Use the ``archive`` subpackage (experimental) to retrieve historical data from an EPICS
   Archiver Appliance and obtain a pandas DataFrame in the same p4p-compliant format as live
   data. ``get_archived_data`` (re-exported from ``csml_data`` and ``csml_data.archive``)
   fetches and decodes protobuf data, and maps EPICS metadata (display, control, alarm)
   to normative type columns. For direct access to the management API endpoints,
   ``ArchiveReader`` is also re-exported from ``csml_data.archive``, and ``get_archiver``
   resolves which appliance hosts a given PV.

   Because archived and live data share the same DataFrame schema, machine learning workflows
   are simplified: training data is retrieved from the archiver while inference data comes
   from the live machine via the p4p interface.

   Server-side processing operators are available via the ``operator`` keyword argument
   of ``get_archived_data`` — for example, ``operator="mean_3600"`` instructs the archiver
   to return one-hour-binned means instead of raw samples. See the function's docstring
   for the full operator catalogue.

   Set the environment variables ``ARCHIVER_HOSTS`` (JSON list of hostnames) and optionally
   ``TIMEZONE`` (defaults to UTC) before importing the module.

   See example in ``docs/source/notebooks/archived_data.ipynb``.

Installation for users
----------------------
The package is published to the ESS Artifactory PyPI repository
`ics-pypi <https://artifactory.esss.lu.se/ui/repos/tree/General/ics-pypi/csml-data>`_.
No token is needed — Artifactory allows anonymous reads from the ESS network.

Install with pip through the ``pypi-virtual`` index, which aggregates
``ics-pypi`` with a cache of public PyPI so that the package and its
dependencies resolve from a single index:

.. code-block:: console

   pip install "csml_data==0.6.2" \
       --index-url https://artifactory.esss.lu.se/artifactory/api/pypi/pypi-virtual/simple

Use ``--index-url`` (which replaces public PyPI as pip's index) rather than
``--extra-index-url`` (which keeps public PyPI alongside it); the latter is
more exposed to dependency-confusion attacks where a malicious package with
the same name on public PyPI can shadow this one.

To make Artifactory the default index, store it in ``~/.config/pip/pip.conf``:

.. code-block:: ini

   [global]
   index-url = https://artifactory.esss.lu.se/artifactory/api/pypi/pypi-virtual/simple

Installing from a local build
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
If you cannot reach Artifactory, build an sdist locally and install that:

1. Follow steps 1-5 under "Installation for developers" below.
2. Build the package:

   .. code-block:: console

      python -m build --sdist

3. Install the resulting archive into the target environment:

   .. code-block:: console

      python -m pip install <path>/dist/csml_data-0.6.2.tar.gz

For contributors
----------------
The remaining sections cover the workflow for working on ``csml_data``
itself — cloning the repository, running the test suite and linters,
writing docstrings, and rebuilding the documentation.

Functional requirements and guardrails
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
``requirements.md`` at the repository root is the functional contract for
the library, and ``CLAUDE.md`` is the briefing read by Claude Code sessions
(worth reading for humans too). Any behaviour change must update the
affected requirement, the test classes named on its *Covered by:* line, and
``CHANGELOG.rst``; every bug fix needs a regression test that fails on the
pre-fix code and references the requirement it protects. Documentation pages
and the example notebooks must be updated alongside the behaviour they
describe: the docs build re-executes all three notebooks (an erroring
notebook fails the build); ``archived_data.ipynb`` runs offline from real
archiver snapshots bundled with the docs, which are re-recorded against a
live Archiver Appliance when the archive APIs change. The full rules,
including the test-class conventions, are in the "Requirements Contract &
Test Governance" section of ``CLAUDE.md``.

Installation for developers
~~~~~~~~~~~~~~~~~~~~~~~~~~~
1. Clone the repository and navigate to the folder where ``pyproject.toml`` is located:

   .. code-block:: console

      git clone https://gitlab.esss.lu.se/ics-csml/ctrl-data/csml-data.git
      cd csml-data

2. Create a virtual environment:

   .. code-block:: console

      python3.10 -m venv .venv --clear

3. Activate it:

   .. code-block:: console

      source .venv/bin/activate

4. Upgrade pip, build and setuptools:

   .. code-block:: console

      python3.10 -m pip install --upgrade pip setuptools build

5. Install the package in editable mode:

   .. code-block:: console

      pip install -e .

6. Install development packages:

   .. code-block:: console

      pip install -r dev-requirements.txt

7. Install the pre-commit git hooks:

   .. code-block:: console

      pre-commit install

   This registers both the ``pre-commit`` and ``pre-push`` hooks (see
   the pre-commit-hooks_ section below). Without this step the hooks
   never fire and CI is the only enforcement.

.. _pre-commit-hooks:

Pre-commit hooks
~~~~~~~~~~~~~~~~
The repo ships a ``.pre-commit-config.yaml`` that mirrors the GitLab CI
pipeline so failures are caught locally before push.

Two stages run:

* **pre-commit** (on every ``git commit``, fast):
  ``trailing-whitespace``, ``end-of-file-fixer``, YAML/TOML/large-file
  checks, merge/case conflict detection, line-ending normalisation,
  ``ruff --fix``, ``mypy``, ``pylint``.
* **pre-push** (on every ``git push``, slower):
  ``python -m unittest discover``, the module-level doctests, and
  ``make clean html`` in ``./docs``. These mirror the CI ``test`` and
  ``docs`` stages.

To run the hooks manually without committing:

.. code-block:: console

   pre-commit run --all-files               # pre-commit stage
   pre-commit run --hook-stage pre-push --all-files

The pinned ``ruff`` version in ``.pre-commit-config.yaml`` matches the
``ruff==`` pin in ``.gitlab-ci.yml``; bump both together when upgrading.

Test the Python code
~~~~~~~~~~~~~~~~~~~~
Run the unit tests defined in ``./tests``
(see https://docs.python.org/3/library/unittest.html):

.. code-block:: console

   python -m unittest

Analyse the Python code
~~~~~~~~~~~~~~~~~~~~~~~
1. Check Python code against the PEP 8 style guide with
   `ruff <https://docs.astral.sh/ruff/>`_:

   .. code-block:: console

      ruff check

2. Analyse the Python code with
   `pylint <https://pylint.readthedocs.io/en/stable/>`_:

   .. code-block:: console

      pylint src

3. Check type hints with
   `mypy <https://mypy.readthedocs.io/en/stable/index.html>`_:

   .. code-block:: console

      mypy src

Python docstrings
~~~~~~~~~~~~~~~~~
1. Test the docstrings by running a module directly:

   .. code-block:: console

      python src/csml_data/schema/_utils.py

2. Follow the
   `Google Python Style Guide <https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings>`_
   to document your Python code.

3. Add these lines to the end of each Python module to invoke the doctests:

   .. code-block:: python

      if __name__ == "__main__":
          import doctest

          doctest.testmod()

Generate documentation
~~~~~~~~~~~~~~~~~~~~~~
1. Build the documentation:

   .. code-block:: console

      (cd docs/ && make clean html)

2. Open ``./docs/build/html/index.html`` in a browser to view the documentation pages.

3. The pages under ``./docs/source`` are hand-maintained — autodoc renders the
   API surface from the docstrings. To add a new top-level page, create a new
   ``.rst`` file under ``./docs/source`` and reference it from the toctree in
   ``./docs/source/index.rst``.
