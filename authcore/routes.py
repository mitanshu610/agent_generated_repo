"""AuthCore routes - API route registration using add_api_route pattern."""

from uuid import UUID
from typing import List

from fastapi import APIRouter

from .schemas import (
    UserRegister, UserLogin, UserUpdate, UserResponse,
    TokenResponse, OrganizationCreate, OrganizationUpdate,
    OrganizationResponse, OrganizationDetailResponse,
    RoleCreate, RoleUpdate, RoleResponse,
    PermissionResponse, MessageResponse
)
from .views import AuthViews, OrganizationViews, RoleViews, PermissionViews


# Create main authcore router
authcore_router = APIRouter(prefix="/api", tags=["authcore"])


# ============================================================================
# Authentication Routes
# ============================================================================

authcore_router.add_api_route(
    "/auth/register",
    AuthViews.register,
    methods=["POST"],
    response_model=TokenResponse,
    status_code=201,
    summary="Register new user",
    description="Register a new user account with email and password"
)

authcore_router.add_api_route(
    "/auth/login",
    AuthViews.login,
    methods=["POST"],
    response_model=TokenResponse,
    summary="Login user",
    description="Authenticate user with email and password"
)

authcore_router.add_api_route(
    "/auth/me",
    AuthViews.get_current_user,
    methods=["GET"],
    response_model=UserResponse,
    summary="Get current user",
    description="Get current authenticated user information"
)

authcore_router.add_api_route(
    "/auth/me",
    AuthViews.update_profile,
    methods=["PUT"],
    response_model=UserResponse,
    summary="Update profile",
    description="Update current user's profile information"
)


# ============================================================================
# Organization Routes
# ============================================================================

authcore_router.add_api_route(
    "/organizations",
    OrganizationViews.create_organization,
    methods=["POST"],
    response_model=OrganizationResponse,
    status_code=201,
    summary="Create organization",
    description="Create a new organization"
)

authcore_router.add_api_route(
    "/organizations",
    OrganizationViews.list_organizations,
    methods=["GET"],
    response_model=List[OrganizationResponse],
    summary="List organizations",
    description="List all organizations user has access to"
)

authcore_router.add_api_route(
    "/organizations/{org_id}",
    OrganizationViews.get_organization,
    methods=["GET"],
    response_model=OrganizationDetailResponse,
    summary="Get organization",
    description="Get organization details"
)

authcore_router.add_api_route(
    "/organizations/{org_id}",
    OrganizationViews.update_organization,
    methods=["PUT"],
    response_model=OrganizationResponse,
    summary="Update organization",
    description="Update organization details (owner only)"
)

authcore_router.add_api_route(
    "/organizations/{org_id}",
    OrganizationViews.delete_organization,
    methods=["DELETE"],
    response_model=MessageResponse,
    summary="Delete organization",
    description="Delete organization (owner only)"
)


# ============================================================================
# Role Management Routes
# ============================================================================

authcore_router.add_api_route(
    "/organizations/{org_id}/roles",
    RoleViews.create_role,
    methods=["POST"],
    response_model=RoleResponse,
    status_code=201,
    summary="Create role",
    description="Create a new role in organization"
)

authcore_router.add_api_route(
    "/organizations/{org_id}/roles",
    RoleViews.list_roles,
    methods=["GET"],
    response_model=List[RoleResponse],
    summary="List roles",
    description="List all roles in organization"
)

authcore_router.add_api_route(
    "/organizations/{org_id}/roles/{role_id}",
    RoleViews.update_role,
    methods=["PUT"],
    response_model=RoleResponse,
    summary="Update role",
    description="Update role details"
)

authcore_router.add_api_route(
    "/organizations/{org_id}/roles/{role_id}",
    RoleViews.delete_role,
    methods=["DELETE"],
    response_model=MessageResponse,
    summary="Delete role",
    description="Delete a role from organization"
)


# ============================================================================
# Role Assignment Routes
# ============================================================================

authcore_router.add_api_route(
    "/organizations/{org_id}/roles/{role_id}/users/{user_id}",
    RoleViews.assign_role_to_user,
    methods=["POST"],
    response_model=MessageResponse,
    summary="Assign role to user",
    description="Assign a role to a user in organization"
)

authcore_router.add_api_route(
    "/organizations/{org_id}/roles/{role_id}/users/{user_id}",
    RoleViews.revoke_role_from_user,
    methods=["DELETE"],
    response_model=MessageResponse,
    summary="Revoke role from user",
    description="Revoke a role from a user in organization"
)

authcore_router.add_api_route(
    "/organizations/{org_id}/roles/{role_id}/permissions",
    RoleViews.assign_permissions_to_role,
    methods=["POST"],
    response_model=MessageResponse,
    summary="Assign permissions to role",
    description="Assign permissions to a role"
)


# ============================================================================
# Permission Management Routes
# ============================================================================

authcore_router.add_api_route(
    "/permissions",
    PermissionViews.list_permissions,
    methods=["GET"],
    response_model=List[PermissionResponse],
    summary="List permissions",
    description="List all available permissions (superuser only)"
)
