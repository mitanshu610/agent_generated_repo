"""AuthCore Pydantic schemas for request/response validation."""

from datetime import datetime
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


# ============================================================================
# User Schemas
# ============================================================================

class UserRegister(BaseModel):
    """Schema for user registration."""
    email: EmailStr
    password: str = Field(..., min_length=8, description="Password must be at least 8 characters")
    full_name: Optional[str] = None
    
    @field_validator('password')
    @classmethod
    def validate_password(cls, v: str) -> str:
        """Validate password strength."""
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters')
        if not any(c.isupper() for c in v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not any(c.islower() for c in v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not any(c.isdigit() for c in v):
            raise ValueError('Password must contain at least one digit')
        return v


class UserLogin(BaseModel):
    """Schema for user login."""
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    """Schema for updating user profile."""
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None


class UserResponse(BaseModel):
    """Schema for user response."""
    id: UUID
    email: str
    full_name: Optional[str] = None
    is_active: bool
    is_superuser: bool
    is_verified: bool
    created_at: datetime
    last_login: Optional[datetime] = None
    
    model_config = {"from_attributes": True}


# ============================================================================
# Token Schemas
# ============================================================================

class TokenResponse(BaseModel):
    """Schema for authentication token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class TokenData(BaseModel):
    """Schema for token payload data."""
    user_id: UUID
    email: str
    is_superuser: bool = False


class RefreshTokenRequest(BaseModel):
    """Schema for refresh token request."""
    refresh_token: str


# ============================================================================
# Organization Schemas
# ============================================================================

class OrganizationCreate(BaseModel):
    """Schema for creating an organization."""
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=255, pattern=r'^[a-z0-9-]+$')
    description: Optional[str] = None
    
    @field_validator('slug')
    @classmethod
    def validate_slug(cls, v: str) -> str:
        """Validate slug format."""
        if not v.islower():
            raise ValueError('Slug must be lowercase')
        if not all(c.isalnum() or c == '-' for c in v):
            raise ValueError('Slug can only contain lowercase letters, numbers, and hyphens')
        return v


class OrganizationUpdate(BaseModel):
    """Schema for updating an organization."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    is_active: Optional[bool] = None


class OrganizationResponse(BaseModel):
    """Schema for organization response."""
    id: UUID
    name: str
    slug: str
    description: Optional[str] = None
    owner_id: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    model_config = {"from_attributes": True}


class OrganizationDetailResponse(OrganizationResponse):
    """Schema for detailed organization response with owner info."""
    owner: UserResponse
    roles_count: int = 0
    members_count: int = 0


# ============================================================================
# Role Schemas
# ============================================================================

class RoleCreate(BaseModel):
    """Schema for creating a role."""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None


class RoleUpdate(BaseModel):
    """Schema for updating a role."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None


class RoleResponse(BaseModel):
    """Schema for role response."""
    id: UUID
    name: str
    description: Optional[str] = None
    organization_id: UUID
    is_system_role: bool
    created_at: datetime
    
    model_config = {"from_attributes": True}


class RoleDetailResponse(RoleResponse):
    """Schema for detailed role response with permissions."""
    permissions: List["PermissionResponse"] = []
    users_count: int = 0


# ============================================================================
# Permission Schemas
# ============================================================================

class PermissionCreate(BaseModel):
    """Schema for creating a permission."""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    resource: str = Field(..., min_length=1, max_length=50)
    action: str = Field(..., min_length=1, max_length=50)
    
    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str, info) -> str:
        """Validate permission name format (resource:action)."""
        if ':' not in v:
            raise ValueError('Permission name must follow format: resource:action')
        return v


class PermissionResponse(BaseModel):
    """Schema for permission response."""
    id: UUID
    name: str
    description: Optional[str] = None
    resource: str
    action: str
    created_at: datetime
    
    model_config = {"from_attributes": True}


# ============================================================================
# Assignment Schemas
# ============================================================================

class UserRoleAssignment(BaseModel):
    """Schema for assigning a role to a user."""
    user_id: UUID
    role_id: UUID


class RolePermissionAssignment(BaseModel):
    """Schema for assigning permissions to a role."""
    permission_ids: List[UUID] = Field(..., min_items=1)


class BulkRoleAssignment(BaseModel):
    """Schema for bulk role assignment."""
    user_ids: List[UUID] = Field(..., min_items=1)
    role_id: UUID


# ============================================================================
# Response Schemas
# ============================================================================

class MessageResponse(BaseModel):
    """Generic message response."""
    message: str
    success: bool = True


class PermissionCheckResponse(BaseModel):
    """Schema for permission check response."""
    has_permission: bool
    user_id: UUID
    permission: str
    organization_id: Optional[UUID] = None
