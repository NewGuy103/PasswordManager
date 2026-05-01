from fastapi import APIRouter
from . import auth, groups, utils, entries, pwdatabases

router = APIRouter(prefix="/api")
router.include_router(auth.router)

groups.group_router.include_router(entries.router)
groups.router.include_router(groups.group_router)

pwdatabases.router.include_router(pwdatabases.databases_router)

router.include_router(groups.router)
router.include_router(pwdatabases.router)

# Utils/misc
router.include_router(utils.router)
