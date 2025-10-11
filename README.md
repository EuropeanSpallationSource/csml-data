# csml_data
The package is a prototype/prof of concept for easier acsess to control system data from EPICS using python. It bridges the gap between p4p and python packages for data analysis and machine learning. 

The inital purpose of this project was to investigate if the PyArrow dataclasses could be used directly, without the p4p clases. The package has been designed not to exclude other frameworks than PyArrow.

## Intentional Usage 
1. Select or create data type
    1. Select a schema for normative type classes alredy defined and documented in the module schema. For example, NTNDAarray[Array[Long]]. Schemas are based on python type hinting, Generic classes and wrapper classes, that carries all information needed for creation of p4p or arrow data types. 
    2. Alternatively, use the module datamodel to create customised data schema for scalar, array, structured and variant data. The base classes Struct, Variant and Scalar needs to be subclassed, see module schema for examples. A subclass of the base class Variant is defined by one class parameter of type TypeVar. Functions type_varaint and type_struct in the data_type module can be used to create subclasses dynamically. (Explicit class declaration, with documentation, is however preferred).
2. Convert data
    1. Use the p4p2arrow model to automatically identify or generate p4p and pyarrow data types from the data schema. Then, convert the actual data inbetween. In this case, the wrapper classes defined in module datamodel are used for conversion between data types only and are not used to wrap the data. 
    2. Alternatively, use the module p4p2pandas to convert a list of p4p values of the same type to a flattened pandas dataframe that includes all metadata. The module includes functions to both convert to p4p Value to pandas DataFrame, but also to revert a flattened pandas DataFrame to a list of p4p values. See example in notebooks/p4p2dataframe.ipynb
    3. Alternatively, use customized Array, Scalar, Variant and Struct classes defined in the datamodel module to wrap data. The Array and Struct classes implements the python protocols Sequence and Mapping,respectively. 
3. Resample data in pandas, using time integrals. The result is a pandas  DataFrame that can be converted to a p4p list of normative type NTAggregate. 

## Todo: 
1. Replace wrapper classes with C-types. This step would likely replace the p4p dependency. Or develop the p4p interface (preferred). The goal is to implement the binary protocols in python to avoid need to copy data. 
2. Develop the normative types (preferred) or create a new schema. See todos in the module schema.
3. Develop interface to archiver data of the same format, in pyarrow. 

## Installation
### Instructions for users:
This package has not yet been released. For use in other projects you will have to create a local archive to install the package: 
1. Follow the steps 1-5 under Instructions for developers below.
2. Build the package:
    python -m build --sdist
3. The created archive file ./dist/csml_data-0.1.0.tar.gz can now be installed in other projects and virtual environments:
    python -m pip install <path>/dist/csml_data-0.1.0.tar.gz

### Instructions for developers
0. (Delete installed packages) 
    python3.10 -m pip freeze --exclude-editable | xargs python3.10 -m pip uninstall -y  
1. Clone the repository and navigate to the folder where pyproject.toml is located.
2. create a virtual environment:
    python3.10 -m venv .venv --clear
3. Activate it:
    source .venv/bin/activate
4. upgrade pip and build and setuptools:
    python3.10 -m pip install --upgrade pip setuptools build
5. install the package in editable mode:
    pip install -e .
6. install development packages:
    pip install -r dev-requirements.txt
