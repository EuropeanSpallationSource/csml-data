API Reference
=============

.. contents:: On this page
   :local:
   :depth: 2

csml\_data — Public API
-----------------------

.. automodule:: csml_data
   :members:
   :show-inheritance:

csml\_data.schema — Type System
-------------------------------

Normative Types
~~~~~~~~~~~~~~~

.. automodule:: csml_data.schema.normative_types
   :members:
   :undoc-members:
   :show-inheritance:

Data Model
~~~~~~~~~~

.. automodule:: csml_data.schema.datamodel
   :members:
   :undoc-members:
   :show-inheritance:

Data Type Introspection
~~~~~~~~~~~~~~~~~~~~~~~

.. automodule:: csml_data.schema.data_type
   :members:
   :undoc-members:
   :show-inheritance:

Type Utilities
~~~~~~~~~~~~~~

.. automodule:: csml_data.schema._utils
   :members:
   :undoc-members:
   :show-inheritance:

csml\_data.convert — Format Conversion
---------------------------------------

The conversion pipeline is designed to minimise data copies.  p4p (backed
by the pvxs C++ library) exposes numeric array fields as read-only numpy
views of pvxs ``shared_array`` memory — no copy on read.  The conversion
layer preserves this by:

* Extracting struct fields **column-by-column** (not via ``todict()``), so
  ``pa.array`` receives numpy buffers directly.
* Using ``to_numpy(zero_copy_only=True)`` when converting Arrow arrays back
  to p4p, avoiding intermediate Python lists of boxed scalars.
* Combining ``secondsPastEpoch`` and ``nanoseconds`` into a single ``int64``
  value before converting to pandas timestamps, eliminating intermediate
  datetime and timedelta Series.

p4p ↔ pandas
~~~~~~~~~~~~~

.. automodule:: csml_data.convert.p4p2pandas
   :members:
   :show-inheritance:

p4p ↔ Arrow
~~~~~~~~~~~~

.. automodule:: csml_data.convert.p4p2arrow
   :members:
   :undoc-members:
   :show-inheritance:

p4p Type Mapping
~~~~~~~~~~~~~~~~

.. automodule:: csml_data.convert._p4p_types
   :members:
   :undoc-members:
   :show-inheritance:

Arrow Type Mapping
~~~~~~~~~~~~~~~~~~

.. automodule:: csml_data.convert._arrow_types
   :members:
   :undoc-members:
   :show-inheritance:

Time-Weighted Aggregation
~~~~~~~~~~~~~~~~~~~~~~~~~

.. automodule:: csml_data.convert.timeaverage
   :members:
   :show-inheritance:

csml\_data.archive — Archived Data Retrieval
---------------------------------------------

Public surface
~~~~~~~~~~~~~~

.. autofunction:: csml_data.archive.get_archived_data

.. autofunction:: csml_data.archive.get_archiver

.. autoclass:: csml_data.archive.ArchiveReader
   :members:
   :show-inheritance:

Protobuf Decoding
~~~~~~~~~~~~~~~~~

.. automodule:: csml_data.archive._decoder
   :members:
   :show-inheritance:

HTTP Client
~~~~~~~~~~~

.. automodule:: csml_data.archive._client
   :members:
   :show-inheritance:

Archive Host Discovery
~~~~~~~~~~~~~~~~~~~~~~

.. automodule:: csml_data.archive._environment
   :members:
   :show-inheritance:

csml\_data — Environment Configuration
---------------------------------------

.. automodule:: csml_data._environment
   :members:
   :show-inheritance:
