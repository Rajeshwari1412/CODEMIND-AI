from typing import Dict, FrozenSet, Tuple
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Permission, Role, RolePermission, SystemSetting

VALID_SYSTEM_ROLES: Tuple[str, ...] = ("admin", "team_lead", "developer", "viewer")

ROLE_DEFINITIONS: Dict[str, Tuple[str, str]] = {
    "admin": (
        "Admin",
        "Full system administration: manage users, invitations, roles, registration settings, and all projects.",
    ),
    "team_lead": (
        "Team Lead",
        "View team activity, manage assigned projects, access Team DNA and Memory Explorer, and verify reviews.",
    ),
    "developer": (
        "Developer",
        "Submit code for review, view permitted review results, run Memory Replay comparisons, and view conventions.",
    ),
    "viewer": (
        "Viewer",
        "Read-only access to permitted dashboards, review summaries, and reports.",
    ),
}

PERMISSION_DEFINITIONS: Dict[str, str] = {
    "users:manage": "Manage all user accounts, roles, and activation status",
    "invites:manage": "Send, resend, and revoke team invitations",
    "settings:manage": "Configure global registration and workspace settings",
    "team_activity:read": "View team activity and audit summaries",
    "projects:manage": "Create and manage repositories/projects",
    "team_dna:read": "Read Team DNA conventions and conflicts",
    "team_dna:manage": "Create, approve, or supersede Team DNA conventions",
    "memory:read": "Read Hindsight memory explorer and insights",
    "memory:manage": "Retain manual memories and run synthesis",
    "reviews:submit": "Submit code, files, and diffs for review and submit feedback",
    "reviews:read": "View permitted review history and findings",
    "reviews:feedback_verify": "Verify developer feedback and confirm security overrides",
    "replay:run": "Run Mode A vs Mode B Memory Replay comparisons",
    "reports:read": "View permitted dashboards, Mistake DNA, Risk Radar, and analytics",
}

ROLE_PERMISSIONS_MAP: Dict[str, FrozenSet[str]] = {
    "admin": frozenset(PERMISSION_DEFINITIONS.keys()),
    "team_lead": frozenset(
        {
            "team_activity:read",
            "projects:manage",
            "team_dna:read",
            "team_dna:manage",
            "memory:read",
            "memory:manage",
            "reviews:submit",
            "reviews:read",
            "reviews:feedback_verify",
            "replay:run",
            "reports:read",
        }
    ),
    "developer": frozenset(
        {
            "team_dna:read",
            "memory:read",
            "reviews:submit",
            "reviews:read",
            "replay:run",
            "reports:read",
        }
    ),
    "viewer": frozenset(
        {
            "team_dna:read",
            "memory:read",
            "reviews:read",
            "reports:read",
        }
    ),
}


def normalize_role(role: str) -> str:
    """Normalize legacy workspace role names (e.g. 'reviewer') to canonical RBAC role names."""
    cleaned = (role or "developer").strip().lower()
    if cleaned == "reviewer":
        return "team_lead"
    if cleaned in ROLE_PERMISSIONS_MAP:
        return cleaned
    return "developer"


def role_has_permission(role: str, permission: str) -> bool:
    canonical = normalize_role(role)
    return permission in ROLE_PERMISSIONS_MAP.get(canonical, frozenset())


def effective_permissions(system_role: str, workspace_role: str | None = None) -> FrozenSet[str]:
    """Combine global system role and workspace membership role cleanly.

    A global Admin retains full permissions; otherwise workspace role (or global role)
    governs capabilities without escalating a Viewer above their assigned scope.
    """
    sys_norm = normalize_role(system_role)
    if sys_norm == "admin":
        return ROLE_PERMISSIONS_MAP["admin"]
    if workspace_role:
        ws_norm = normalize_role(workspace_role)
        # Do not escalate a global viewer via default workspace role unless explicitly elevated
        if sys_norm == "viewer" and ws_norm == "developer":
            return ROLE_PERMISSIONS_MAP["viewer"]
        return ROLE_PERMISSIONS_MAP.get(ws_norm, ROLE_PERMISSIONS_MAP["developer"])
    return ROLE_PERMISSIONS_MAP.get(sys_norm, ROLE_PERMISSIONS_MAP["developer"])


async def ensure_rbac_seeded(db: AsyncSession) -> None:
    """Idempotently seed canonical roles, permissions, mappings, and default settings."""
    existing_roles = {
        r.name: r for r in (await db.execute(select(Role))).scalars().all()
    }
    for role_name, (display_name, desc) in ROLE_DEFINITIONS.items():
        if role_name not in existing_roles:
            role_obj = Role(
                id=uuid.uuid4(),
                name=role_name,
                display_name=display_name,
                description=desc,
            )
            db.add(role_obj)
            existing_roles[role_name] = role_obj

    existing_perms = {
        p.code: p for p in (await db.execute(select(Permission))).scalars().all()
    }
    for code, desc in PERMISSION_DEFINITIONS.items():
        if code not in existing_perms:
            perm_obj = Permission(id=uuid.uuid4(), code=code, description=desc)
            db.add(perm_obj)
            existing_perms[code] = perm_obj

    await db.flush()

    existing_links = {
        (rp.role_id, rp.permission_id)
        for rp in (await db.execute(select(RolePermission))).scalars().all()
    }
    for role_name, perm_codes in ROLE_PERMISSIONS_MAP.items():
        role_id = existing_roles[role_name].id
        for perm_code in perm_codes:
            perm_id = existing_perms[perm_code].id
            if (role_id, perm_id) not in existing_links:
                db.add(RolePermission(id=uuid.uuid4(), role_id=role_id, permission_id=perm_id))
                existing_links.add((role_id, perm_id))

    reg_setting = (
        await db.execute(select(SystemSetting).where(SystemSetting.key == "allow_public_registration"))
    ).scalar_one_or_none()
    if reg_setting is None:
        db.add(
            SystemSetting(
                key="allow_public_registration",
                value={"enabled": False},
            )
        )

    await db.flush()
