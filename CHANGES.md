# Separate group info and group children

**Version**: v0.1.0

**Date:** 21/07/2025

## Additions

**`/app/routers/groups.py`**:

* Added `/groups/info` and `/groups/{group_id}/info` to get the group information of a specific group ID.

**`/app/internal/database.py`**:

* Added `PasswordGroupMethods.get_root_info()` and `get_group_info()` to get group info.

## Changes

**`/app/models/groups.py`**:

* Removed `GroupPublicModify`, changed `GroupPublicGet` to no longer include child models.
* All child models will now always have a parent ID compared to `GroupPublicGet`.

**`/app/routers/groups.py`**:

* Changed `/groups/` and `/groups/{group_id}/children` to always return a list of groups.

**`/app/internal/database.py`**:

* Changed `PasswordGroupMethods.get_children_of_root()` and `get_children_of_group()` so it only returns a list.

## Misc

* Client is almost complete, only needs a few more core features implementing before the sync can be fully
  worked on.
