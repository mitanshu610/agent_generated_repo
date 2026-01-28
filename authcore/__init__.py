"""AuthCore module - Authentication and RBAC system.

This module provides comprehensive authentication and role-based access control (RBAC)
functionality including:
- User registration and login
- JWT token-based authentication
- Organization management with multi-tenancy
- Role and permission management
- Fine-grained access control
"""

from .routes import authcore_router
from .dependencies import (
    get_current_user,
    get_current_active_user,
    get_current_superuser,
    require_permission,
    get_organization_access,
    require_org_owner
)
from .models import User, Organization, Role, Permission
from .schemas import (
    UserResponse,
    TokenResponse,
    OrganizationResponse,
    RoleResponse,
    PermissionResponse
)

__all__ = [
    # Router
    "authcore_router",
    
    # Dependencies
    "get_current_user",
    "get_current_active_user",
    "get_current_superuser",
    "require_permission",
    "get_organization_access",
    "require_org_owner",
    
    # Models
    "User",
    "Organization",
    "Role",
    "Permission",
    
    # Schemas
    "UserResponse",
    "TokenResponse",
    "OrganizationResponse",
    "RoleResponse",
    "PermissionResponse",
]
