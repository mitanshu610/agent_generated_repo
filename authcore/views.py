"""AuthCore view handlers for authentication and RBAC endpoints."""

from datetime import timedelta
from typing import List
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from .dao import UserDAO, OrganizationDAO, RoleDAO, PermissionDAO
from .models import User, Organization, Role
from .schemas import (
    UserRegister, UserLogin, UserUpdate, UserResponse,
    TokenResponse, OrganizationCreate, OrganizationUpdate,
    OrganizationResponse, OrganizationDetailResponse,
    RoleCreate, RoleUpdate, RoleResponse, RoleDetailResponse,
    PermissionResponse, MessageResponse
)
from .services import AuthService, RBACService, OrganizationService


class AuthViews:
    """View handlers for authentication endpoints."""
    
    @staticmethod
    async def register(
        user_data: UserRegister,
        session: AsyncSession
    ) -> TokenResponse:
        """Register a new user.
        
        Args:
            user_data: User registration data
            session: Database session
        
        Returns:
            Token response with access token and user info
        
        Raises:
            HTTPException: If email already exists
        """
        user_dao = UserDAO(session)
        
        # Check if user already exists
        existing_user = await user_dao.get_by_email(user_data.email)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        # Create new user
        hashed_password = AuthService.get_password_hash(user_data.password)
        new_user = User(
            email=user_data.email,
            hashed_password=hashed_password,
            full_name=user_data.full_name,
            is_active=True,
            is_superuser=False,
            is_verified=False
        )
        
        created_user = await user_dao.create(new_user)
        
        # Generate access token
        access_token = AuthService.create_access_token(created_user)
        
        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=1800,  # 30 minutes
            user=UserResponse.model_validate(created_user)
        )
    
    @staticmethod
    async def login(
        credentials: UserLogin,
        session: AsyncSession
    ) -> TokenResponse:
        """Login user with email and password.
        
        Args:
            credentials: User login credentials
            session: Database session
        
        Returns:
            Token response with access token and user info
        
        Raises:
            HTTPException: If credentials are invalid
        """
        user_dao = UserDAO(session)
        
        # Get user by email
        user = await user_dao.get_by_email(credentials.email)
        
        # Authenticate user
        authenticated_user = AuthService.authenticate_user(user, credentials.password)
        if not authenticated_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Update last login
        await user_dao.update_last_login(authenticated_user.id)
        
        # Generate access token
        access_token = AuthService.create_access_token(authenticated_user)
        
        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=1800,
            user=UserResponse.model_validate(authenticated_user)
        )
    
    @staticmethod
    async def get_current_user(user: User) -> UserResponse:
        """Get current authenticated user info.
        
        Args:
            user: Current authenticated user (from dependency)
        
        Returns:
            User response with user info
        """
        return UserResponse.model_validate(user)
    
    @staticmethod
    async def update_profile(
        user: User,
        update_data: UserUpdate,
        session: AsyncSession
    ) -> UserResponse:
        """Update current user's profile.
        
        Args:
            user: Current authenticated user
            update_data: Profile update data
            session: Database session
        
        Returns:
            Updated user response
        """
        user_dao = UserDAO(session)
        
        # Update fields
        if update_data.full_name is not None:
            user.full_name = update_data.full_name
        
        if update_data.email is not None:
            # Check if new email is already taken
            existing = await user_dao.get_by_email(update_data.email)
            if existing and existing.id != user.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email already in use"
                )
            user.email = update_data.email
        
        updated_user = await user_dao.update(user.id, user)
        return UserResponse.model_validate(updated_user)


class OrganizationViews:
    """View handlers for organization management endpoints."""
    
    @staticmethod
    async def create_organization(
        org_data: OrganizationCreate,
        current_user: User,
        session: AsyncSession
    ) -> OrganizationResponse:
        """Create a new organization.
        
        Args:
            org_data: Organization creation data
            current_user: Current authenticated user
            session: Database session
        
        Returns:
            Created organization response
        
        Raises:
            HTTPException: If slug already exists
        """
        org_dao = OrganizationDAO(session)
        role_dao = RoleDAO(session)
        
        # Check if slug already exists
        existing = await org_dao.get_by_slug(org_data.slug)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Organization slug already exists"
            )
        
        # Create organization
        new_org = Organization(
            name=org_data.name,
            slug=org_data.slug,
            description=org_data.description,
            owner_id=current_user.id,
            is_active=True
        )
        
        created_org = await org_dao.create(new_org)
        
        # Create default roles for the organization
        default_roles_data = OrganizationService.create_default_roles(created_org)
        owner_role = None
        
        for role_data in default_roles_data:
            role = Role(**role_data)
            created_role = await role_dao.create(role)
            
            # Assign owner role to creator
            if role_data["name"] == "Owner":
                owner_role = created_role
        
        # Assign owner role to the user who created the org
        if owner_role:
            await role_dao.assign_role_to_user(
                current_user.id,
                owner_role.id,
                assigned_by=current_user.id
            )
        
        return OrganizationResponse.model_validate(created_org)
    
    @staticmethod
    async def list_organizations(
        current_user: User,
        session: AsyncSession
    ) -> List[OrganizationResponse]:
        """List all organizations user has access to.
        
        Args:
            current_user: Current authenticated user
            session: Database session
        
        Returns:
            List of organization responses
        """
        org_dao = OrganizationDAO(session)
        
        if current_user.is_superuser:
            # Superusers see all organizations
            organizations = await org_dao.list()
        else:
            # Regular users see organizations they belong to
            organizations = await org_dao.get_user_organizations(current_user.id)
        
        return [OrganizationResponse.model_validate(org) for org in organizations]
    
    @staticmethod
    async def get_organization(
        organization: Organization,
        session: AsyncSession
    ) -> OrganizationDetailResponse:
        """Get organization details.
        
        Args:
            organization: Organization (from dependency)
            session: Database session
        
        Returns:
            Detailed organization response
        """
        role_dao = RoleDAO(session)
        user_dao = UserDAO(session)
        
        # Get roles count
        roles = await role_dao.get_organization_roles(organization.id)
        roles_count = len(roles)
        
        # Get members count
        members = await user_dao.get_users_by_organization(organization.id)
        members_count = len(members)
        
        return OrganizationDetailResponse(
            **organization.__dict__,
            owner=UserResponse.model_validate(organization.owner),
            roles_count=roles_count,
            members_count=members_count
        )
    
    @staticmethod
    async def update_organization(
        organization: Organization,
        update_data: OrganizationUpdate,
        session: AsyncSession
    ) -> OrganizationResponse:
        """Update organization.
        
        Args:
            organization: Organization to update (from dependency)
            update_data: Update data
            session: Database session
        
        Returns:
            Updated organization response
        """
        org_dao = OrganizationDAO(session)
        
        # Update fields
        if update_data.name is not None:
            organization.name = update_data.name
        if update_data.description is not None:
            organization.description = update_data.description
        if update_data.is_active is not None:
            organization.is_active = update_data.is_active
        
        updated_org = await org_dao.update(organization.id, organization)
        return OrganizationResponse.model_validate(updated_org)
    
    @staticmethod
    async def delete_organization(
        organization: Organization,
        session: AsyncSession
    ) -> MessageResponse:
        """Delete organization (soft delete).
        
        Args:
            organization: Organization to delete (from dependency)
            session: Database session
        
        Returns:
            Success message
        """
        org_dao = OrganizationDAO(session)
        await org_dao.delete(organization.id)
        
        return MessageResponse(
            message=f"Organization '{organization.name}' deleted successfully",
            success=True
        )


class RoleViews:
    """View handlers for role management endpoints."""
    
    @staticmethod
    async def create_role(
        org_id: UUID,
        role_data: RoleCreate,
        current_user: User,
        session: AsyncSession
    ) -> RoleResponse:
        """Create a new role in organization.
        
        Args:
            org_id: Organization ID
            role_data: Role creation data
            current_user: Current authenticated user
            session: Database session
        
        Returns:
            Created role response
        
        Raises:
            HTTPException: If role name already exists in organization
        """
        role_dao = RoleDAO(session)
        
        # Check if role name already exists in org
        existing = await role_dao.get_by_name_and_org(role_data.name, org_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Role name already exists in this organization"
            )
        
        # Create role
        new_role = Role(
            name=role_data.name,
            description=role_data.description,
            organization_id=org_id,
            is_system_role=False
        )
        
        created_role = await role_dao.create(new_role)
        return RoleResponse.model_validate(created_role)
    
    @staticmethod
    async def list_roles(
        org_id: UUID,
        session: AsyncSession
    ) -> List[RoleResponse]:
        """List all roles in organization.
        
        Args:
            org_id: Organization ID
            session: Database session
        
        Returns:
            List of role responses
        """
        role_dao = RoleDAO(session)
        roles = await role_dao.get_organization_roles(org_id)
        return [RoleResponse.model_validate(role) for role in roles]
    
    @staticmethod
    async def update_role(
        org_id: UUID,
        role_id: UUID,
        update_data: RoleUpdate,
        session: AsyncSession
    ) -> RoleResponse:
        """Update a role.
        
        Args:
            org_id: Organization ID
            role_id: Role ID
            update_data: Update data
            session: Database session
        
        Returns:
            Updated role response
        
        Raises:
            HTTPException: If role not found or is system role
        """
        role_dao = RoleDAO(session)
        role = await role_dao.get(role_id)
        
        if not role or role.organization_id != org_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Role not found"
            )
        
        if role.is_system_role:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot modify system roles"
            )
        
        # Update fields
        if update_data.name is not None:
            role.name = update_data.name
        if update_data.description is not None:
            role.description = update_data.description
        
        updated_role = await role_dao.update(role_id, role)
        return RoleResponse.model_validate(updated_role)
    
    @staticmethod
    async def delete_role(
        org_id: UUID,
        role_id: UUID,
        session: AsyncSession
    ) -> MessageResponse:
        """Delete a role.
        
        Args:
            org_id: Organization ID
            role_id: Role ID
            session: Database session
        
        Returns:
            Success message
        
        Raises:
            HTTPException: If role not found or is system role
        """
        role_dao = RoleDAO(session)
        role = await role_dao.get(role_id)
        
        if not role or role.organization_id != org_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Role not found"
            )
        
        if role.is_system_role:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete system roles"
            )
        
        await role_dao.delete(role_id)
        return MessageResponse(
            message=f"Role '{role.name}' deleted successfully",
            success=True
        )
    
    @staticmethod
    async def assign_role_to_user(
        org_id: UUID,
        role_id: UUID,
        user_id: UUID,
        current_user: User,
        session: AsyncSession
    ) -> MessageResponse:
        """Assign a role to a user.
        
        Args:
            org_id: Organization ID
            role_id: Role ID
            user_id: User ID to assign role to
            current_user: Current authenticated user
            session: Database session
        
        Returns:
            Success message
        """
        role_dao = RoleDAO(session)
        user_dao = UserDAO(session)
        
        # Verify role exists and belongs to org
        role = await role_dao.get(role_id)
        if not role or role.organization_id != org_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Role not found"
            )
        
        # Verify user exists
        user = await user_dao.get(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Assign role
        success = await role_dao.assign_role_to_user(
            user_id,
            role_id,
            assigned_by=current_user.id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to assign role. User may already have this role."
            )
        
        return MessageResponse(
            message=f"Role '{role.name}' assigned to user successfully",
            success=True
        )
    
    @staticmethod
    async def revoke_role_from_user(
        org_id: UUID,
        role_id: UUID,
        user_id: UUID,
        session: AsyncSession
    ) -> MessageResponse:
        """Revoke a role from a user.
        
        Args:
            org_id: Organization ID
            role_id: Role ID
            user_id: User ID to revoke role from
            session: Database session
        
        Returns:
            Success message
        """
        role_dao = RoleDAO(session)
        
        # Verify role exists and belongs to org
        role = await role_dao.get(role_id)
        if not role or role.organization_id != org_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Role not found"
            )
        
        # Revoke role
        success = await role_dao.revoke_role_from_user(user_id, role_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to revoke role"
            )
        
        return MessageResponse(
            message=f"Role '{role.name}' revoked from user successfully",
            success=True
        )
    
    @staticmethod
    async def assign_permissions_to_role(
        org_id: UUID,
        role_id: UUID,
        permission_ids: List[UUID],
        session: AsyncSession
    ) -> MessageResponse:
        """Assign permissions to a role.
        
        Args:
            org_id: Organization ID
            role_id: Role ID
            permission_ids: List of permission IDs to assign
            session: Database session
        
        Returns:
            Success message
        """
        role_dao = RoleDAO(session)
        
        # Verify role exists and belongs to org
        role = await role_dao.get(role_id)
        if not role or role.organization_id != org_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Role not found"
            )
        
        # Assign permissions
        success = await role_dao.assign_permissions_to_role(role_id, permission_ids)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to assign permissions"
            )
        
        return MessageResponse(
            message=f"Permissions assigned to role '{role.name}' successfully",
            success=True
        )


class PermissionViews:
    """View handlers for permission management endpoints."""
    
    @staticmethod
    async def list_permissions(session: AsyncSession) -> List[PermissionResponse]:
        """List all available permissions.
        
        Args:
            session: Database session
        
        Returns:
            List of permission responses
        """
        perm_dao = PermissionDAO(session)
        permissions = await perm_dao.list()
        return [PermissionResponse.model_validate(perm) for perm in permissions]
