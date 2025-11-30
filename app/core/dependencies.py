"""
Common dependencies for API endpoints
"""
from fastapi import Depends, HTTPException, status
from app.services.auth import get_current_active_user

def get_current_user_id(current_user: dict = Depends(get_current_active_user)) -> str:
    """Get current user ID from authenticated user"""
    return str(current_user["_id"])

def get_current_user_email(current_user: dict = Depends(get_current_active_user)) -> str:
    """Get current user email from authenticated user"""
    return current_user["email"]

