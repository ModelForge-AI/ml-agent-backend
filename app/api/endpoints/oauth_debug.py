"""
OAuth Debug Endpoint - Test OAuth configuration without initiating flow
"""
from fastapi import APIRouter, HTTPException
from app.core.config import settings
from app.core.logging import get_logger
import os

router = APIRouter()
logger = get_logger(__name__)


@router.get("/oauth/debug/config")
async def debug_oauth_config():
    """
    Debug endpoint to check OAuth configuration status
    This endpoint shows what OAuth credentials are configured (without revealing secrets)
    """
    config_status = {
        "google": {
            "configured": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
            "client_id_set": bool(settings.GOOGLE_CLIENT_ID),
            "client_secret_set": bool(settings.GOOGLE_CLIENT_SECRET),
            "client_id_preview": settings.GOOGLE_CLIENT_ID[:20] + "..." if settings.GOOGLE_CLIENT_ID else "NOT SET",
            "client_secret_preview": "***" + settings.GOOGLE_CLIENT_SECRET[-4:] if settings.GOOGLE_CLIENT_SECRET else "NOT SET",
        },
        "github": {
            "configured": bool(settings.GITHUB_CLIENT_ID and settings.GITHUB_CLIENT_SECRET),
            "client_id_set": bool(settings.GITHUB_CLIENT_ID),
            "client_secret_set": bool(settings.GITHUB_CLIENT_SECRET),
            "client_id_preview": settings.GITHUB_CLIENT_ID[:20] + "..." if settings.GITHUB_CLIENT_ID else "NOT SET",
            "client_secret_preview": "***" + settings.GITHUB_CLIENT_SECRET[-4:] if settings.GITHUB_CLIENT_SECRET else "NOT SET",
        },
        "redirect_urls": {
            "oauth_redirect_base_url": settings.OAUTH_REDIRECT_BASE_URL,
            "backend_base_url": settings.BACKEND_BASE_URL,
            "google_callback_url": f"{settings.BACKEND_BASE_URL}{settings.API_V1_PREFIX}/auth/oauth/google/callback",
            "github_callback_url": f"{settings.BACKEND_BASE_URL}{settings.API_V1_PREFIX}/auth/oauth/github/callback",
        },
        "env_file_status": {
            "env_file_exists": os.path.exists(".env"),
            "env_file_path": os.path.abspath(".env"),
            "working_directory": os.getcwd(),
        }
    }
    
    return {
        "status": "success",
        "message": "OAuth configuration debug info",
        "config": config_status,
        "recommendations": _get_recommendations(config_status)
    }


def _get_recommendations(config_status: dict) -> list:
    """Generate recommendations based on configuration status"""
    recommendations = []
    
    if not config_status["google"]["configured"]:
        recommendations.append({
            "provider": "google",
            "issue": "Google OAuth not configured",
            "solution": "Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in your .env file"
        })
    
    if not config_status["github"]["configured"]:
        recommendations.append({
            "provider": "github",
            "issue": "GitHub OAuth not configured",
            "solution": "Set GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET in your .env file"
        })
    
    if not config_status["env_file_status"]["env_file_exists"]:
        recommendations.append({
            "issue": ".env file not found",
            "solution": f"Create a .env file in {config_status['env_file_status']['working_directory']}"
        })
    
    if not recommendations:
        recommendations.append({
            "status": "All OAuth providers are configured correctly!",
            "next_step": "Try accessing /api/v1/auth/oauth/{provider}/authorize to test OAuth flow"
        })
    
    return recommendations


@router.get("/oauth/debug/test-connection")
async def test_oauth_connection():
    """
    Test OAuth connection by attempting to create authorization URLs
    This will validate that OAuth configs are correct and can generate URLs
    """
    from app.services.oauth import get_oauth_authorize_url
    
    results = {}
    
    for provider in ["google", "github"]:
        try:
            # Get config for provider
            config_status = {
                "google": {
                    "configured": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
                },
                "github": {
                    "configured": bool(settings.GITHUB_CLIENT_ID and settings.GITHUB_CLIENT_SECRET),
                },
            }
            
            if not config_status[provider]["configured"]:
                results[provider] = {
                    "status": "not_configured",
                    "error": f"{provider.capitalize()} OAuth credentials not set in .env file"
                }
                continue
            
            # Try to generate authorization URL
            redirect_uri = f"{settings.BACKEND_BASE_URL}{settings.API_V1_PREFIX}/auth/oauth/{provider}/callback"
            authorization_url, state = get_oauth_authorize_url(provider, redirect_uri)
            
            results[provider] = {
                "status": "success",
                "authorization_url": authorization_url,
                "state": state,
                "redirect_uri": redirect_uri,
                "message": f"{provider.capitalize()} OAuth configuration is valid"
            }
        except ValueError as e:
            results[provider] = {
                "status": "error",
                "error": str(e)
            }
        except Exception as e:
            logger.error(f"Error testing {provider} OAuth: {e}", exc_info=True)
            results[provider] = {
                "status": "error",
                "error": f"Unexpected error: {str(e)}"
            }
    
    return {
        "status": "completed",
        "results": results,
        "summary": {
            "google_working": results.get("google", {}).get("status") == "success",
            "github_working": results.get("github", {}).get("status") == "success"
        }
    }

