"""AuthCore business logic services for authentication and RBAC."""

from datetime import datetime, timedelta
from typing import Optional, List
from uuid import UUID
import os

from passlib.context import CryptContext
from jose import JWTError, jwt

from .models import User, Organization, Role
from .schemas import TokenData


# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT settings - should be loaded from config in production
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-secret-key-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))


class AuthService:
    """Service for authentication operations."""
    
    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash."""
        return pwd_context.verify(plain_password, hashed_password)
    
    @staticmethod
    def get_password_hash(password: str) -> str:
        """Generate password hash."""
        return pwd_context.hash(password)
    
    @staticmethod
    def create_access_token(
        user: User,
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """Create JWT access token for user."""
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        
        to_encode = {
            "sub": str(user.id),
            "email": user.email,
            "is_superuser": user.is_superuser,
            "exp": expire,
            "iat": datetime.utcnow()
        }
        
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt
    
    @staticmethod
    def decode_token(token: str) -> Optional[TokenData]:
        """Decode and validate JWT token."""
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            user_id: str = payload.get("sub")
            email: str = payload.get("email")
            is_superuser: bool = payload.get("is_superuser", False)
            
            if user_id is None or email is None:
                return None
            
            return TokenData(
                user_id=UUID(user_id),
                email=email,
                is_superuser=is_superuser
            )
        except JWTError:
            return None
    
    @staticmethod
    def authenticate_user(user: Optional[User], password: str) -> Optional[User]:
        """Authenticate user with password."""
        if not user:
            return None
        if not AuthService.verify_password(password, user.hashed_password):
            return None
        if not user.is_active:
            return None
        return user


class RBACService:
    """Service for Role-Based Access Control operations."""
    
    @staticmethod
    def user_has_permission(
        user: User,
        permission_name: str,
        organization: Optional[Organization] = None
    ) -> bool:
        """Check if user has a specific permission.
        
        Args:
            user: The user to check
            permission_name: Permission name in format 'resource:action'
            organization: Optional organization context for permission check
        
        Returns:
            True if user has permission, False otherwise
        """
        # Superusers have all permissions
        if user.is_superuser:
            return True
        
        # Check user's roles for the permission
        for role in user.roles:
            # If organization is specified, only check roles in that org
            if organization and role.organization_id != organization.id:
                continue
            
            # Check if role has the permission
            for permission in role.permissions:
                if permission.name == permission_name:
                    return True
        
        return False
    
    @staticmethod
    def user_can_access_organization(user: User, organization: Organization) -> bool:
        """Check if user has access to an organization.
        
        Args:
            user: The user to check
            organization: The organization to check access for
        
        Returns:
            True if user can access organization, False otherwise
        """
        # Superusers can access all organizations
        if user.is_superuser:
            return True
        
        # Organization owner can access
        if organization.owner_id == user.id:
            return True
        
        # Check if user has any role in the organization
        for role in user.roles:
            if role.organization_id == organization.id:
                return True
        
        return False
    
    @staticmethod
    def user_is_org_owner(user: User, organization: Organization) -> bool:
        """Check if user is the owner of an organization."""
        return organization.owner_id == user.id or user.is_superuser
    
    @staticmethod
    def get_user_permissions_in_org(user: User, org_id: UUID) -> List[str]:
        """Get all permission names user has in a specific organization.
        
        Args:
            user: The user to get permissions for
            org_id: The organization ID
        
        Returns:
            List of permission names
        """
        if user.is_superuser:
            # Superusers have all permissions
            return ["*:*"]
        
        permissions = set()
        for role in user.roles:
            if role.organization_id == org_id:
                for permission in role.permissions:
                    permissions.add(permission.name)
        
        return list(permissions)
    
    @staticmethod
    def get_user_roles_in_org(user: User, org_id: UUID) -> List[Role]:
        """Get all roles user has in a specific organization.
        
        Args:
            user: The user to get roles for
            org_id: The organization ID
        
        Returns:
            List of Role objects
        """
        return [role for role in user.roles if role.organization_id == org_id]
    
    @staticmethod
    def can_manage_role(user: User, role: Role) -> bool:
        """Check if user can manage (update/delete) a role.
        
        Args:
            user: The user attempting to manage the role
            role: The role to manage
        
        Returns:
            True if user can manage the role, False otherwise
        """
        # Superusers can manage all roles
        if user.is_superuser:
            return True
        
        # System roles cannot be deleted by anyone
        if role.is_system_role:
            return False
        
        # Organization owner can manage roles
        if role.organization.owner_id == user.id:
            return True
        
        # Check if user has role:update or role:delete permission in the org
        return (
            RBACService.user_has_permission(user, "role:update", role.organization) or
            RBACService.user_has_permission(user, "role:delete", role.organization)
        )
    
    @staticmethod
    def can_assign_role(user: User, role: Role, target_user: User) -> bool:
        """Check if user can assign a role to another user.
        
        Args:
            user: The user attempting to assign the role
            role: The role to assign
            target_user: The user to receive the role
        
        Returns:
            True if user can assign the role, False otherwise
        """
        # Superusers can assign any role
        if user.is_superuser:
            return True
        
        # Organization owner can assign roles
        if role.organization.owner_id == user.id:
            return True
        
        # Check if user has permission:assign in the org
        return RBACService.user_has_permission(
            user, 
            "permission:assign", 
            role.organization
        )
    
    @staticmethod
    def can_manage_organization(user: User, organization: Organization, action: str) -> bool:
        """Check if user can perform an action on an organization.
        
        Args:
            user: The user attempting the action
            organization: The organization
            action: The action (create, read, update, delete)
        
        Returns:
            True if user can perform the action, False otherwise
        """
        permission_name = f"org:{action}"
        
        # Superusers can do anything
        if user.is_superuser:
            return True
        
        # Organization owner can do anything to their org
        if organization.owner_id == user.id:
            return True
        
        # Check specific permission
        return RBACService.user_has_permission(user, permission_name, organization)


class OrganizationService:
    """Service for organization-related operations."""
    
    @staticmethod
    def create_default_roles(organization: Organization) -> List[dict]:
        """Create default roles for a new organization.
        
        Returns:
            List of role data dictionaries to be created
        """
        return [
            {
                "name": "Owner",
                "description": "Full access to organization",
                "organization_id": organization.id,
                "is_system_role": True
            },
            {
                "name": "Admin",
                "description": "Administrative access",
                "organization_id": organization.id,
                "is_system_role": True
            },
            {
                "name": "Member",
                "description": "Standard member access",
                "organization_id": organization.id,
                "is_system_role": True
            },
            {
                "name": "Viewer",
                "description": "Read-only access",
                "organization_id": organization.id,
                "is_system_role": True
            }
        ]
    
    @staticmethod
    def generate_slug(name: str) -> str:
        """Generate a URL-friendly slug from organization name.
        
        Args:
            name: Organization name
        
        Returns:
            URL-friendly slug
        """
        import re
        # Convert to lowercase and replace spaces with hyphens
        slug = name.lower().strip()
        slug = re.sub(r'[^\w\s-]', '', slug)
        slug = re.sub(r'[-\s]+', '-', slug)
        return slug
