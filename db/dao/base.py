"""Base DAO (Data Access Object) pattern."""

from __future__ import annotations

from typing import Any, Dict, Generic, List, Optional, Type, TypeVar
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.dao.base_models import Base


T = TypeVar("T", bound=Base)


class BaseDAO(Generic[T]):
    """Base Data Access Object with CRUD operations."""

    def __init__(self, model: Type[T], session: AsyncSession):
        self.model = model
        self.session = session

    async def get_by_id(self, id: UUID) -> Optional[T]:
        result = await self.session.execute(
            select(self.model).where(self.model.id == id, self.model.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()

    async def get_all(
        self,
        skip: int = 0,
        limit: int = 100,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[T]:
        query = select(self.model).where(self.model.deleted_at.is_(None))
        if filters:
            for key, value in filters.items():
                if hasattr(self.model, key):
                    query = query.where(getattr(self.model, key) == value)
        result = await self.session.execute(query.offset(skip).limit(limit))
        return list(result.scalars().all())

    async def create(self, **kwargs) -> T:
        entity = self.model(**kwargs)
        self.session.add(entity)
        await self.session.flush()
        await self.session.refresh(entity)
        return entity

    async def update(self, id: UUID, **kwargs) -> Optional[T]:
        entity = await self.get_by_id(id)
        if not entity:
            return None
        for key, value in kwargs.items():
            if hasattr(entity, key):
                setattr(entity, key, value)
        await self.session.flush()
        await self.session.refresh(entity)
        return entity

    async def soft_delete(self, id: UUID) -> Optional[T]:
        from datetime import datetime

        entity = await self.get_by_id(id)
        if not entity:
            return None
        entity.deleted_at = datetime.utcnow()
        await self.session.flush()
        await self.session.refresh(entity)
        return entity

    async def hard_delete(self, id: UUID) -> bool:
        result = await self.session.execute(delete(self.model).where(self.model.id == id))
        return (result.rowcount or 0) > 0

    async def get(self, id: UUID) -> Optional[T]:
        return await self.get_by_id(id)

    async def list(
        self,
        skip: int = 0,
        limit: int = 100,
        order_by: Optional[str] = None,
    ) -> List[T]:
        query = select(self.model).where(self.model.deleted_at.is_(None))
        if order_by:
            if order_by.startswith("-"):
                field_name = order_by[1:]
                if hasattr(self.model, field_name):
                    query = query.order_by(getattr(self.model, field_name).desc())
            else:
                if hasattr(self.model, order_by):
                    query = query.order_by(getattr(self.model, order_by))
        result = await self.session.execute(query.offset(skip).limit(limit))
        return list(result.scalars().all())

    async def count(self, filters: Optional[Dict[str, Any]] = None) -> int:
        from sqlalchemy import func

        query = select(func.count(self.model.id)).where(self.model.deleted_at.is_(None))
        if filters:
            for key, value in filters.items():
                if hasattr(self.model, key):
                    query = query.where(getattr(self.model, key) == value)
        result = await self.session.execute(query)
        return int(result.scalar() or 0)

    async def filter(self, limit: int = 100, **kwargs) -> List[T]:
        query = select(self.model).where(self.model.deleted_at.is_(None))

        for key, value in kwargs.items():
            if "__" in key:
                field_name, operator = key.split("__", 1)
                if not hasattr(self.model, field_name):
                    continue
                field = getattr(self.model, field_name)
                if operator == "icontains":
                    query = query.where(field.ilike(f"%{value}%"))
                elif operator == "gt":
                    query = query.where(field > value)
                elif operator == "lt":
                    query = query.where(field < value)
                elif operator == "gte":
                    query = query.where(field >= value)
                elif operator == "lte":
                    query = query.where(field <= value)
            else:
                if hasattr(self.model, key):
                    query = query.where(getattr(self.model, key) == value)

        result = await self.session.execute(query.limit(limit))
        return list(result.scalars().all())
