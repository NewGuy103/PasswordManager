# Add created_at field and made url nullable

**Version**: v0.1.0

**Date:** 04/07/2025

## Additions

**`/app/models/entries.py`**:

* Added `created_at: AwareDatetime` field to `EntryPublicGet`.

## Changes

**`/app/models/entries.py`**:

* Changed `url` type from an `AnyUrl` to `AnyUrl | None`.

**`/app/internal/database.py`**:

* Changed password entry methods to check if the URL is None before turning it into a string.

**`/app/models/dbtables.py`**:

* Changed `PasswordEntry.url` to be `str | None` and nullable.

## Misc

* Client is almost complete, only needs a few more core features implementing before the sync can be fully
  worked on.
