"""AuthCore Data Access Objects for database operations."""

from typing import Optional, List
from uuid import UUID
from datetime import datetime

from sqlalchemy import select, and_, or_, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from db.dao.base import BaseDAO
from .models import User, Organization, Role, Permission, user_roles, role_permissions


class UserDAO(BaseDAO[User]):
    """Data Access Object for User operations."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(User, session)
    
    async def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email address."""
        stmt = select(User).where(
            and_(
                User.email == email,
                User.deleted_at.is_(None)
            )
        ).options(selectinload(User.roles))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def get_with_roles(self, user_id: UUID) -> Optional[User]:
        """Get user with their roles loaded."""
        stmt = select(User).where(
            and_(
                User.id == user_id,
                User.deleted_at.is_(None)
            )
        ).options(
            selectinload(User.roles).selectinload(Role.permissions)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def update_last_login(self, user_id: UUID) -> None:
        """Update user's last login timestamp."""
        user = await self.get(user_id)
        if user:
            user.last_login = datetime.utcnow()
            await self.session.commit()
    
    async def get_users_by_organization(self, org_id: UUID) -> List[User]:
        """Get all users belonging to an organization."""
        stmt = select(User).join(
            user_roles
        ).join(
            Role
        ).where(
            and_(
                Role.organization_id == org_id,
                User.deleted_at.is_(None)
            )
        ).distinct()
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class OrganizationDAO(BaseDAO[Organization]):
    """Data Access Object for Organization operations."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Organization, session)
    
    async def get_by_slug(self, slug: str) -> Optional[Organization]:
        """Get organization by slug."""
        stmt = select(Organization).where(
            and_(
                Organization.slug == slug,
                Organization.deleted_at.is_(None)
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def get_user_organizations(self, user_id: UUID) -> List[Organization]:
        """Get all organizations a user belongs to."""
        stmt = select(Organization).join(
            Role
        ).join(
            user_roles
        ).where(
            and_(
                user_roles.c.user_id == user_id,
                Organization.deleted_at.is_(None)
            )
        ).distinct()
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def get_owned_organizations(self, user_id: UUID) -> List[Organization]:
        """Get all organizations owned by a user."""
        stmt = select(Organization).where(
            and_(
                Organization.owner_id == user_id,
                Organization.deleted_at.is_(None)
            )
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def user_can_access(self, user_id: UUID, org_id: UUID) -> bool:
        """Check if user has access to organization."""
        stmt = select(func.count()).select_from(user_roles).join(
            Role
        ).where(
            and_(
                user_roles.c.user_id == user_id,
                Role.organization_id == org_id
            )
        )
        result = await self.session.execute(stmt)
        count = result.scalar()
        return count > 0


class RoleDAO(BaseDAO[Role]):
    """Data Access Object for Role operations."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Role, session)
    
    async def get_by_name_and_org(self, name: str, org_id: UUID) -> Optional[Role]:
        """Get role by name within an organization."""
        stmt = select(Role).where(
            and_(
                Role.name == name,
                Role.organization_id == org_id
            )
        ).options(selectinload(Role.permissions))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def get_organization_roles(self, org_id: UUID) -> List[Role]:
        """Get all roles for an organization."""
        stmt = select(Role).where(
            Role.organization_id == org_id
        ).options(selectinload(Role.permissions))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def get_user_roles_in_org(self, user_id: UUID, org_id: UUID) -> List[Role]:
        """Get all roles a user has in a specific organization."""
        stmt = select(Role).join(
            user_roles
        ).where(
            and_(
                user_roles.c.user_id == user_id,
                Role.organization_id == org_id
            )
        ).options(selectinload(Role.permissions))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def assign_role_to_user(self, user_id: UUID, role_id: UUID, assigned_by: Optional[UUID] = None) -> bool:
        """Assign a role to a user."""
        try:
            stmt = user_roles.insert().values(
                user_id=user_id,
                role_id=role_id,
                assigned_by=assigned_by,
                assigned_at=datetime.utcnow()
            )
            await self.session.execute(stmt)
            await self.session.commit()
            return True
        except Exception:
            await self.session.rollback()
            return False
    
    async def revoke_role_from_user(self, user_id: UUID, role_id: UUID) -> bool:
        """Revoke a role from a user."""
        try:
            stmt = user_roles.delete().where(
                and_(
                    user_roles.c.user_id == user_id,
                    user_roles.c.role_id == role_id
                )
            )
            await self.session.execute(stmt)
            await self.session.commit()
            return True
        except Exception:
            await self.session.rollback()
            return False
    
    async def assign_permissions_to_role(self, role_id: UUID, permission_ids: List[UUID]) -> bool:
        """Assign multiple permissions to a role."""
        try:
            # First, remove existing permissions
            delete_stmt = role_permissions.delete().where(
                role_permissions.c.role_id == role_id
            )
            await self.session.execute(delete_stmt)
            
            # Then add new permissions
            for perm_id in permission_ids:
                insert_stmt = role_permissions.insert().values(
                    role_id=role_id,
                    permission_id=perm_id,
                    assigned_at=datetime.utcnow()
                )
                await self.session.execute(insert_stmt)
            
            await self.session.commit()
            return True
        except Exception:
            await self.session.rollback()
            return False


class PermissionDAO(BaseDAO[Permission]):
    """Data Access Object for Permission operations."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Permission, session)
    
    async def get_by_name(self, name: str) -> Optional[Permission]:
        """Get permission by name."""
        stmt = select(Permission).where(Permission.name == name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def get_by_resource_action(self, resource: str, action: str) -> Optional[Permission]:
        """Get permission by resource and action."""
        stmt = select(Permission).where(
            and_(
                Permission.resource == resource,
                Permission.action == action
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def get_user_permissions(self, user_id: UUID, org_id: Optional[UUID] = None) -> List[Permission]:
        """Get all permissions for a user, optionally filtered by organization."""
        query = select(Permission).join(
            role_permissions
        ).join(
            Role
        ).join(
            user_roles
        ).where(
            user_roles.c.user_id == user_id
        )
        
        if org_id:
            query = query.where(Role.organization_id == org_id)
        
        query = query.distinct()
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def user_has_permission(
        self, 
        user_id: UUID, 
        permission_name: str, 
        org_id: Optional[UUID] = None
    ) -> bool:
        """Check if user has a specific permission."""
        query = select(func.count()).select_from(Permission).join(
            role_permissions
        ).join(
            Role
        ).join(
            user_roles
        ).where(
            and_(
                user_roles.c.user_id == user_id,
                Permission.name == permission_name
            )
        )
        
        if org_id:
            query = query.where(Role.organization_id == org_id)
        
        result = await self.session.execute(query)
        count = result.scalar()
        return count > 0
    
    async def get_role_permissions(self, role_id: UUID) -> List[Permission]:
        """Get all permissions assigned to a role."""
        stmt = select(Permission).join(
            role_permissions
        ).where(
            role_permissions.c.role_id == role_id
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def create_default_permissions(self) -> List[Permission]:
        """Create default system permissions."""
        default_permissions = [
            # Organization permissions
            {"name": "org:create", "resource": "org", "action": "create", "description": "Create organizations"},
            {"name": "org:read", "resource": "org", "action": "read", "description": "View organizations"},
            {"name": "org:update", "resource": "org", "action": "update", "description": "Update organizations"},
            {"name": "org:delete", "resource": "org", "action": "delete", "description": "Delete organizations"},
            
            # Role permissions
            {"name": "role:create", "resource": "role", "action": "create", "description": "Create roles"},
            {"name": "role:read", "resource": "role", "action": "read", "description": "View roles"},
            {"name": "role:update", "resource": "role", "action": "update", "description": "Update roles"},
            {"name": "role:delete", "resource": "role", "action": "delete", "description": "Delete roles"},
            
            # User permissions
            {"name": "user:create", "resource": "user", "action": "create", "description": "Create users"},
            {"name": "user:read", "resource": "user", "action": "read", "description": "View users"},
            {"name": "user:update", "resource": "user", "action": "update", "description": "Update users"},
            {"name": "user:delete", "resource": "user", "action": "delete", "description": "Delete users"},
            
            # Permission management
            {"name": "permission:assign", "resource": "permission", "action": "assign", "description": "Assign permissions to roles"},
        ]
        
        created_permissions = []
        for perm_data in default_permissions:
            existing = await self.get_by_name(perm_data["name"])
            if not existing:
                permission = Permission(**perm_data)
                created_permission = await self.create(permission)
                created_permissions.append(created_permission)
            else:
                created_permissions.append(existing)
        
        return created_permissions
