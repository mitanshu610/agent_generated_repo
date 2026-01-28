"""AuthCore FastAPI dependencies for authentication and authorization."""

from typing import Optional, Callable
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from db.session import get_session
from .dao import UserDAO, OrganizationDAO
from .models import User, Organization
from .services import AuthService, RBACService


# HTTP Bearer token scheme
security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: AsyncSession = Depends(get_session)
) -> User:
    """Get current authenticated user from JWT token.
    
    Args:
        credentials: HTTP Bearer credentials containing JWT token
        session: Database session
    
    Returns:
        Authenticated User object
    
    Raises:
        HTTPException: If token is invalid or user not found
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    # Decode token
    token_data = AuthService.decode_token(credentials.credentials)
    if token_data is None:
        raise credentials_exception
    
    # Get user from database
    user_dao = UserDAO(session)
    user = await user_dao.get_with_roles(token_data.user_id)
    
    if user is None:
        raise credentials_exception
    
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Get current active user.
    
    Args:
        current_user: Current authenticated user
    
    Returns:
        Active User object
    
    Raises:
        HTTPException: If user is inactive
    """
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user"
        )
    return current_user


async def get_current_superuser(
    current_user: User = Depends(get_current_active_user)
) -> User:
    """Get current superuser.
    
    Args:
        current_user: Current authenticated user
    
    Returns:
        Superuser User object
    
    Raises:
        HTTPException: If user is not a superuser
    """
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions. Superuser access required."
        )
    return current_user


def require_permission(permission_name: str, org_id_param: Optional[str] = None) -> Callable:
    """Dependency factory for permission checking.
    
    Args:
        permission_name: Required permission in format 'resource:action'
        org_id_param: Optional parameter name containing organization ID
    
    Returns:
        Dependency function that checks permission
    
    Example:
        @router.post("/organizations/{org_id}/roles")
        async def create_role(
            org_id: UUID,
            user: User = Depends(require_permission("role:create", "org_id"))
        ):
            ...
    """
    async def permission_checker(
        current_user: User = Depends(get_current_active_user),
        session: AsyncSession = Depends(get_session),
        **path_params
    ) -> User:
        """Check if user has required permission."""
        organization = None
        
        # If org_id_param is specified, get the organization
        if org_id_param and org_id_param in path_params:
            org_id = path_params[org_id_param]
            org_dao = OrganizationDAO(session)
            organization = await org_dao.get(UUID(org_id))
            
            if not organization:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Organization not found"
                )
        
        # Check permission
        has_permission = RBACService.user_has_permission(
            current_user,
            permission_name,
            organization
        )
        
        if not has_permission:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied. Required permission: {permission_name}"
            )
        
        return current_user
    
    return permission_checker


async def get_organization_access(
    org_id: UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session)
) -> Organization:
    """Get organization and verify user has access.
    
    Args:
        org_id: Organization ID
        current_user: Current authenticated user
        session: Database session
    
    Returns:
        Organization object
    
    Raises:
        HTTPException: If organization not found or user lacks access
    """
    org_dao = OrganizationDAO(session)
    organization = await org_dao.get(org_id)
    
    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found"
        )
    
    # Check if user can access organization
    if not RBACService.user_can_access_organization(current_user, organization):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this organization"
        )
    
    return organization


async def require_org_owner(
    org_id: UUID,
    current_user: User = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_session)
) -> Organization:
    """Require user to be organization owner.
    
    Args:
        org_id: Organization ID
        current_user: Current authenticated user
        session: Database session
    
    Returns:
        Organization object
    
    Raises:
        HTTPException: If user is not organization owner
    """
    org_dao = OrganizationDAO(session)
    organization = await org_dao.get(org_id)
    
    if not organization:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found"
        )
    
    # Check if user is owner
    if not RBACService.user_is_org_owner(current_user, organization):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only organization owner can perform this action"
        )
    
    return organization


class PermissionChecker:
    """Class-based permission checker for more complex scenarios."""
    
    def __init__(self, permission_name: str, require_org_context: bool = False):
        """Initialize permission checker.
        
        Args:
            permission_name: Required permission
            require_org_context: Whether organization context is required
        """
        self.permission_name = permission_name
        self.require_org_context = require_org_context
    
    async def __call__(
        self,
        current_user: User = Depends(get_current_active_user),
        org_id: Optional[UUID] = None,
        session: AsyncSession = Depends(get_session)
    ) -> User:
        """Check permission."""
        organization = None
        
        if self.require_org_context:
            if not org_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Organization context required"
                )
            
            org_dao = OrganizationDAO(session)
            organization = await org_dao.get(org_id)
            
            if not organization:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Organization not found"
                )
        
        has_permission = RBACService.user_has_permission(
            current_user,
            self.permission_name,
            organization
        )
        
        if not has_permission:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied. Required: {self.permission_name}"
            )
        
        return current_user


# Optional user dependency (returns None if not authenticated)
async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    session: AsyncSession = Depends(get_session)
) -> Optional[User]:
    """Get current user if authenticated, None otherwise.
    
    Useful for endpoints that have different behavior for authenticated vs anonymous users.
    """
    if not credentials:
        return None
    
    try:
        token_data = AuthService.decode_token(credentials.credentials)
        if token_data is None:
            return None
        
        user_dao = UserDAO(session)
        user = await user_dao.get_with_roles(token_data.user_id)
        return user
    except Exception:
        return None
