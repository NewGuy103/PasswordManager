# Change entry fields to be shorter and add some metadata

**Version**: v0.1.0

**Date:** 19/06/2025

## Additions

**`/app/routers/entries.py | /app/models/entries.py`**:

* Added `notes` field.

**`/app/internal/database.py`**:

* Added new parameters from fields to `PasswordEntryMethods.create_entry()`.

**`/app/models/dbtables.py`**:

* Added `notes` and `created_at` fields.

**`/app/deps.py`**:

* Added `check_entry_is_valid` and `CheckEntryValidDep` for entries.

## Changes

**`/app/models/entries.py`**:

* Removed `entry_` prefix for fields.
* Renamed `entry_name` to `title`.

**`/app/routers/entries.py`**:

* Now hands over the full `EntryCreate` or `EntryUpdate` model to the database instead of the fields.
* Changed to use the `CheckEntryValidDep` for validating entry IDs instead of checking the return value of the database.

**`/app/deps.py`**:

* Changed the return value of `check_entry_is_valid` to a UUID instead of a string.

**`/app/internal/database.py`**:

* Changed some type annotations of functions.
* Changed `PasswordEntryMethods.create_entry()` and `update_entry_data()` to use the model
  instead of the fields.

## Misc

* Work is currently being done on the client application to make it not require the server, which means
  this server component will only be an integrated sync instead of a requirement for the app to function.
