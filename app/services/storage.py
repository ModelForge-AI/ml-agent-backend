"""
GridFS Storage Service for MongoDB
Handles file storage and retrieval using MongoDB GridFS
"""
from motor.motor_asyncio import AsyncIOMotorGridFSBucket
from fastapi import UploadFile, HTTPException
from typing import Optional, BinaryIO, Tuple, Dict
import io
from datetime import datetime
from bson import ObjectId

from app.core.database import get_database
from app.core.logging import get_logger

logger = get_logger(__name__)


class GridFSStorage:
    """GridFS storage service for handling large file uploads in MongoDB"""
    
    def __init__(self):
        self.db = None
        self.fs = None
    
    def _get_fs(self):
        """Get or create GridFS bucket instance"""
        if self.fs is None:
            self.db = get_database()
            self.fs = AsyncIOMotorGridFSBucket(self.db, bucket_name="datasets")
        return self.fs
    
    async def upload_file(
        self, 
        upload_file: UploadFile, 
        metadata: Optional[dict] = None
    ) -> str:
        """
        Upload a file to GridFS
        
        Args:
            upload_file: FastAPI UploadFile object
            metadata: Optional metadata dict to store with file
            
        Returns:
            file_id: GridFS file ID as string
        """
        try:
            fs = self._get_fs()
            
            # Read file content
            content = await upload_file.read()
            file_size = len(content)
            
            # Prepare file metadata
            file_metadata = {
                "filename": upload_file.filename,
                "content_type": upload_file.content_type or "application/octet-stream",
                "upload_date": datetime.utcnow(),
                "file_size": file_size,
                **(metadata or {})
            }
            
            # Upload to GridFS
            file_id = await fs.upload_from_stream(
                upload_file.filename,
                io.BytesIO(content),
                metadata=file_metadata
            )
            
            logger.info(f"File uploaded to GridFS: {upload_file.filename} (ID: {file_id})")
            return str(file_id)
            
        except Exception as e:
            logger.error(f"Error uploading file to GridFS: {e}", exc_info=True)
            raise HTTPException(
                status_code=500,
                detail=f"Failed to upload file: {str(e)}"
            )
    
    async def download_file(self, file_id: str) -> Tuple[bytes, Dict]:
        """
        Download a file from GridFS
        
        Args:
            file_id: GridFS file ID (as string or ObjectId)
            
        Returns:
            tuple: (file_content: bytes, metadata: dict)
        """
        try:
            fs = self._get_fs()
            
            # Convert string ID to ObjectId if needed
            if isinstance(file_id, str):
                file_id = ObjectId(file_id)
            
            # Find file in GridFS
            grid_out = await fs.open_download_stream(file_id)
            
            # Read file content
            file_content = await grid_out.read()
            
            # Get metadata
            metadata = {
                "filename": grid_out.filename,
                "content_type": grid_out.content_type or "application/octet-stream",
                "length": grid_out.length,
                "upload_date": grid_out.upload_date,
                **grid_out.metadata
            }
            
            return file_content, metadata
            
        except Exception as e:
            logger.error(f"Error downloading file from GridFS: {file_id}: {e}", exc_info=True)
            raise HTTPException(
                status_code=404,
                detail=f"File not found: {str(e)}"
            )
    
    async def delete_file(self, file_id: str) -> bool:
        """
        Delete a file from GridFS
        
        Args:
            file_id: GridFS file ID (as string or ObjectId)
            
        Returns:
            bool: True if deleted, False if not found
        """
        try:
            fs = self._get_fs()
            
            # Convert string ID to ObjectId if needed
            if isinstance(file_id, str):
                file_id = ObjectId(file_id)
            
            # Delete from GridFS
            await fs.delete(file_id)
            logger.info(f"File deleted from GridFS: {file_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting file from GridFS: {file_id}: {e}", exc_info=True)
            return False
    
    async def file_exists(self, file_id: str) -> bool:
        """
        Check if a file exists in GridFS
        
        Args:
            file_id: GridFS file ID (as string or ObjectId)
            
        Returns:
            bool: True if file exists
        """
        try:
            fs = self._get_fs()
            
            # Convert string ID to ObjectId if needed
            if isinstance(file_id, str):
                file_id = ObjectId(file_id)
            
            # Try to find file
            grid_out = await fs.open_download_stream(file_id)
            return grid_out is not None
            
        except Exception:
            return False


# Singleton instance
storage = GridFSStorage()

