API Reference
=============

``csml_data`` is organised into three layers plus an optional archive client:

* **Schema** (``csml_data.schema``) -- Python classes built from generics
  and type hints that mirror the EPICS Normative Types. Pure type-level
  declarations; no runtime data flows through them.
* **DataType** (``csml_data.schema.data_type``) -- Introspection wrapper
  that turns a schema into a :class:`~csml_data.schema.data_type.DataType`
  object with structural-subtype matching, schema discovery, and a singleton
  cache. Bridges the schema layer to the conversion layer.
* **Convert** (``csml_data.convert``) -- Bidirectional mappings between
  schemas, p4p type codes, and PyArrow types, plus the user-facing
  :func:`~csml_data.convert.p4p2pandas.p4p2dataframe` /
  :func:`~csml_data.convert.p4p2pandas.dataframe2p4p` round-trip and
  :func:`~csml_data.convert.timeaverage.aggregate`.
* **Archive** (``csml_data.archive``) -- HTTP client and protobuf decoder
  for the EPICS Archiver Appliance. Returns the same DataFrame shape as
  live p4p data so archived and live data can flow through the same
  pipeline. :func:`~csml_data.archive.get_cached_data` adds a
  time-windowed on-disk Feather cache on top, laid out by
  :mod:`csml_data.cache_layout`.

Most users only need the public functions exported from ``csml_data``;
the remaining sections expose the building blocks for users who want to
introspect or extend the type system.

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

csml\_data.cache\_layout — Cache Layout Encoders
-------------------------------------------------

Pure string encoders that define the canonical on-disk cache layout
``<root>/<interval>/<operator>/<pv>.feather`` shared by any consumer of
the Archiver cache. Used by :func:`~csml_data.archive.get_cached_data`.

.. automodule:: csml_data.cache_layout
   :members:
   :show-inheritance:

csml\_data.archive — Archived Data Retrieval
---------------------------------------------

Public surface
~~~~~~~~~~~~~~

.. autofunction:: csml_data.archive.get_archived_data

.. autofunction:: csml_data.archive.get_cached_data

.. autofunction:: csml_data.archive.get_archiver

.. autoclass:: csml_data.archive.ArchiveReader
   :members:
   :show-inheritance:

Implementation notes and known issues
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The two module-level docstrings below document the local protobuf
schema's divergence from the upstream archiver definition, the
workaround for non-ISO datetime strings in JSON responses, and the
open TODOs for known limitations in archived-data decoding. The
private helpers themselves are intentionally omitted — read the source
under :file:`src/csml_data/archive/` for implementation details.

.. automodule:: csml_data.archive._decoder
   :no-members:

.. automodule:: csml_data.archive._client
   :no-members:

csml\_data — Environment Configuration
---------------------------------------

.. automodule:: csml_data._environment
   :members:
   :show-inheritance:
