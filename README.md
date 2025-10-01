# csml_data
## Instructions for developers
0. Navigate to the folder where pyproject.toml is located.
1. create a virtual environment and activate it:
    python3.10 -m venv .venv
    source .venv/bin/activate
2. upgrade pip and build:
    pip install --upgrade pip
    pip install --upgrade build
3. build the package
    python -m build
4. install the package in editable mode:
    pip install -e .
5. install the development dependencies:
    pip install -r dev-requirements.txt

