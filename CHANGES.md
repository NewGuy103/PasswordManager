# Partial overhaul to how groups and entries work to add support for multiple databases

**Version**: v0.1.0

**Date:** 05/01/2026

## Additions

**`/app/routers/pwdatabases.py | /app/models/pwdatabases.py`**:

* Added support for multiple databases per user instead of one single database per user.
* Added `/databases/` and `/databases/{database_id}` paths for the above.

**`/app/deps.py`**:

* Added `check_pwdatabase_path_valid()` and `check_pwdatabase_query_valid()` dependencies to verify if the database provided is valid.

**`/app/models/common.py`**:

* Added `generic_success()` function to make creating the `GenericSuccess` return value easier.

**`/app/models/dbtables.py`**:

* Added `PasswordDatabases` table model.

**`/app/models/entries.py`**:

* Added `database_id` to `EntryPublicGet`.

**`/app/models/groups.py`**:

* Added `database_id` to `GroupPublic` model.

**`/app/routers/entries.py | /app/routers/groups.py`**:

* Added `CheckPwDatabaseQueryValidDep` to each router function to require the database UUID.

**`/app/routers/main.py`**:

* Added `pwdatabases` router to main router.

**`/app/internal/database.py`**:

* Added `PasswordDatabaseMethods` to implement support for multiple databases.

## Changes

**`/app/main.py`**:

* Changed function signature of `app_lifespan()` to return an `AsyncGenerator` instead of `AsyncIterator`.

**`/app/models/dbtables.py`**:

* Changed `Users` table to replace `PasswordGroups` relationship with `PasswordDatabases` instead.
* Replaced `user_id` foreign key in `PasswordGroups` with `database_id`.
* Removed `is_root` field in `PasswordGroups`.

**`/app/routers/groups.py`**:

* Changed `DELETE /groups/{group_id}` to explicitly check if a group is the root group before deleting.
* Changed `POST /groups/{group_id}/move` to explicitly check if the parent group exists before moving.

**`/app/internal/database.py`**:

* Replaced `MainDatabase.get_user()` with `get_existing_user()` which expects the user to already exist in the database.
* Removed isinstance type checks in `UserMethods` to improve clarity, as the types are already guaranteed to be correct thanks to FastAPI and Pydantic.
* Replaced all usage of `PasswordGroups.is_root` to instead check if `PasswordGroups.parent_id` is None.
* Changed `PasswordGroupMethods` and `PasswordEntryMethods` to require the `database_id`.

## Misc

* Haven't worked on this in almost 9 months due to school, so there is a lot to fix (server api, probably full overhaul of client).
