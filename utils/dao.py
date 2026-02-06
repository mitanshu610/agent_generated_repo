# =============================================================================
# utils/dao.py
# =============================================================================
"""
Base DAO (Data Access Object) pattern.

All database access MUST go through DAO classes.
Views -> Services -> DAO -> Models
"""
from typing import Any, Dict, List, Optional, Type, TypeVar

from sqlalchemy import inspect, update, select, delete, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from utils.sqlalchemy import Base


T = TypeVar("T", bound=Base)


class BaseDAO:
    """
    Base DAO with common database operations.

    Usage:
        class ItemDAO(BaseDAO):
            def __init__(self, session: AsyncSession):
                super().__init__(session=session, db_model=Item)
    """

    def __init__(self, session: AsyncSession, db_model: Type[T]):
        """
        Initialize DAO with session and model.

        Args:
            session: SQLAlchemy async session
            db_model: SQLAlchemy model class
        """
        self.session = session
        self.db_model = db_model

    # =========================================================================
    # Session Operations
    # =========================================================================

    async def _flush(self) -> None:
        """Flush pending changes to database."""
        await self.session.flush()

    async def _commit(self) -> None:
        """Commit current transaction."""
        await self.session.commit()

    async def _execute_query(self, query):
        """Execute a query and return result."""
        return await self.session.execute(query)

    # =========================================================================
    # Object Creation
    # =========================================================================

    def get_orm_object(self, **kwargs) -> T:
        """Create an ORM object without adding to session."""
        return self.db_model(**kwargs)

    def add_object(
        self,
        create_object_dict: Optional[Dict[str, Any]] = None,
        **create_kwargs
    ) -> T:
        """
        Create and add object to session.

        Args:
            create_object_dict: Dict of field values
            **create_kwargs: Field values as kwargs

        Returns:
            Created ORM object (not yet committed)
        """
        kwargs = create_object_dict or create_kwargs
        orm_object = self.get_orm_object(**kwargs)
        self.session.add(orm_object)
        return orm_object

    async def create(
        self,
        create_object_dict: Optional[Dict[str, Any]] = None,
        **create_kwargs
    ) -> T:
        """
        Create object and commit.

        Args:
            create_object_dict: Dict of field values
            **create_kwargs: Field values as kwargs

        Returns:
            Created ORM object (committed)
        """
        orm_object = self.add_object(create_object_dict, **create_kwargs)
        await self._commit()
        return orm_object

    # =========================================================================
    # Read Operations
    # =========================================================================

    async def get_by_pk(self, pk_value: Any) -> Optional[T]:
        """
        Get object by primary key.

        Args:
            pk_value: Primary key value

        Returns:
            ORM object or None
        """
        return await self.session.get(self.db_model, pk_value)

    async def get_by_id(self, id_value: Any) -> Optional[T]:
        """Alias for get_by_pk using 'id' field."""
        query = select(self.db_model).where(self.db_model.id == id_value)
        result = await self._execute_query(query)
        return result.scalar_one_or_none()

    async def get_all(self, limit: int = 100, offset: int = 0) -> List[T]:
        """
        Get all objects with pagination.

        Args:
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of ORM objects
        """
        query = select(self.db_model).limit(limit).offset(offset)
        result = await self._execute_query(query)
        return list(result.scalars().all())

    async def count(self) -> int:
        """Get total count of objects."""
        query = select(func.count()).select_from(self.db_model)
        result = await self._execute_query(query)
        return result.scalar() or 0

    # =========================================================================
    # Update Operations
    # =========================================================================

    async def update_by_pk(
        self,
        pk_values: Any,
        update_values_dict: Optional[Dict[str, Any]] = None,
        **update_kwargs
    ):
        """
        Update objects by primary key(s).

        Args:
            pk_values: Single PK or list of PKs
            update_values_dict: Dict of field updates
            **update_kwargs: Field updates as kwargs
        """
        if not isinstance(pk_values, list):
            pk_values = [pk_values]

        pk_field_name = inspect(self.db_model).primary_key[0].name
        pk_field = getattr(self.db_model, pk_field_name)
        kwargs = update_values_dict or update_kwargs

        update_query = (
            update(self.db_model)
            .where(pk_field.in_(pk_values))
            .values(**kwargs)
        )
        return await self._execute_query(update_query)

    @staticmethod
    def flag_modified(orm_obj: T, key: str) -> None:
        """
        Flag a JSONB field as modified.

        Required when updating JSONB fields for change detection.

        Args:
            orm_obj: ORM object
            key: Field name to flag
        """
        flag_modified(orm_obj, key=key)

    # =========================================================================
    # Delete Operations
    # =========================================================================

    async def delete_by_pk(self, pk_value: Any) -> bool:
        """
        Delete object by primary key.

        Args:
            pk_value: Primary key value

        Returns:
            True if deleted, False if not found
        """
        obj = await self.get_by_pk(pk_value)
        if obj:
            await self.session.delete(obj)
            await self._flush()
            return True
        return False

    # =========================================================================
    # Bulk Operations
    # =========================================================================

    async def bulk_insert(self, mappings: List[Dict[str, Any]]) -> None:
        """
        Bulk insert objects.

        Args:
            mappings: List of dicts with field values

        Raises:
            IntegrityError: On constraint violation
        """
        try:
            await self.session.run_sync(
                lambda ses: ses.bulk_insert_mappings(self.db_model, mappings)
            )
            await self.session.commit()
        except IntegrityError as e:
            await self.session.rollback()
            raise e

    async def bulk_create(self, objects: List[Dict[str, Any]]) -> List[T]:
        """
        Create multiple objects and return them.

        Args:
            objects: List of dicts with field values

        Returns:
            List of created ORM objects
        """
        created = []
        for obj_data in objects:
            orm_obj = self.add_object(obj_data)
            created.append(orm_obj)
        await self._flush()
        return created
