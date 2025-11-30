#!/usr/bin/env python3
"""
System Check Script - Verify all essential connections and services
Run this before starting the application
"""
import sys
import asyncio
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.config import settings
from app.core.database import connect_to_mongo, get_database
from app.services.prompt_parser import PromptParser
from app.services.ai_agent import AIAgent


class SystemChecker:
    """Check all system components"""
    
    def __init__(self):
        self.checks_passed = 0
        self.checks_failed = 0
        self.warnings = []
    
    def check(self, name, condition, message=""):
        """Run a check"""
        try:
            if condition():
                print(f"✅ {name}: PASSED")
                if message:
                    print(f"   {message}")
                self.checks_passed += 1
                return True
            else:
                print(f"❌ {name}: FAILED")
                if message:
                    print(f"   {message}")
                self.checks_failed += 1
                return False
        except Exception as e:
            print(f"❌ {name}: ERROR - {e}")
            self.checks_failed += 1
            return False
    
    def warn(self, name, message):
        """Add a warning"""
        print(f"⚠️  {name}: WARNING - {message}")
        self.warnings.append((name, message))
    
    def check_python_version(self):
        """Check Python version"""
        version = sys.version_info
        return self.check(
            "Python Version",
            lambda: version.major == 3 and version.minor >= 11,
            f"Python {version.major}.{version.minor}.{version.micro}"
        )
    
    def check_config(self):
        """Check configuration"""
        checks = [
            ("MongoDB URL", lambda: settings.MONGODB_URL),
            ("Database Name", lambda: settings.MONGODB_DB_NAME),
            ("Allowed Origins", lambda: settings.ALLOWED_ORIGINS),
        ]
        
        all_passed = True
        for name, check_func in checks:
            if not self.check(name, check_func):
                all_passed = False
        
        # Optional checks
        if not settings.GROQ_API_KEY:
            self.warn("Groq API Key", "Not configured - AI features will use rule-based fallback")
        else:
            self.check("Groq API Key", lambda: settings.GROQ_API_KEY.startswith("gsk_"))
        
        return all_passed
    
    async def check_mongodb(self):
        """Check MongoDB connection"""
        try:
            await connect_to_mongo()
            db = get_database()
            await db.command("ping")
            return self.check(
                "MongoDB Connection",
                lambda: True,
                f"Connected to {settings.MONGODB_URL}"
            )
        except Exception as e:
            return self.check("MongoDB Connection", lambda: False, str(e))
    
    async def check_groq_api(self):
        """Check Groq API connection"""
        if not settings.GROQ_API_KEY:
            self.warn("Groq API", "API key not configured - skipping check")
            return True
        
        try:
            from groq import Groq
            client = Groq(api_key=settings.GROQ_API_KEY)
            response = client.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[{"role": "user", "content": "test"}],
                max_tokens=5
            )
            return self.check(
                "Groq API Connection",
                lambda: len(response.choices[0].message.content) > 0,
                f"Model: {settings.GROQ_MODEL}"
            )
        except Exception as e:
            return self.check("Groq API Connection", lambda: False, str(e))
    
    async def check_prompt_parser(self):
        """Check prompt parser"""
        try:
            parser = PromptParser()
            result = await parser.parse_prompt("Create a fraud detection model")
            
            return self.check(
                "Prompt Parser",
                lambda: result.get("task_type") == "classification",
                f"Parsed: {result.get('model_type')} for {result.get('task_type')}"
            )
        except Exception as e:
            return self.check("Prompt Parser", lambda: False, str(e))
    
    def check_directories(self):
        """Check required directories exist"""
        upload_dir = Path(settings.UPLOAD_DIR)
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        return self.check(
            "Upload Directory",
            lambda: upload_dir.exists() and upload_dir.is_dir(),
            f"Path: {upload_dir.absolute()}"
        )
    
    def check_dependencies(self):
        """Check required Python packages"""
        required_packages = [
            "fastapi",
            "pymongo",
            "motor",
            "pandas",
            "numpy",
            "sklearn",
        ]
        
        missing = []
        for package in required_packages:
            try:
                __import__(package.replace("-", "_"))
            except ImportError:
                missing.append(package)
        
        if missing:
            return self.check(
                "Python Dependencies",
                lambda: False,
                f"Missing: {', '.join(missing)}"
            )
        else:
            return self.check(
                "Python Dependencies",
                lambda: True,
                "All required packages installed"
            )
    
    def print_summary(self):
        """Print summary of checks"""
        print("\n" + "="*60)
        print("SYSTEM CHECK SUMMARY")
        print("="*60)
        print(f"✅ Passed: {self.checks_passed}")
        print(f"❌ Failed: {self.checks_failed}")
        print(f"⚠️  Warnings: {len(self.warnings)}")
        
        if self.checks_failed == 0:
            print("\n🎉 All essential checks passed! System is ready.")
            return True
        else:
            print("\n⚠️  Some checks failed. Please fix issues before proceeding.")
            return False


async def main():
    """Run all system checks"""
    print("="*60)
    print("ML AGENT PLATFORM - SYSTEM CHECK")
    print("="*60)
    print()
    
    checker = SystemChecker()
    
    # Basic checks
    checker.check_python_version()
    checker.check_config()
    checker.check_dependencies()
    checker.check_directories()
    
    # Connection checks
    await checker.check_mongodb()
    await checker.check_groq_api()
    
    # Service checks
    await checker.check_prompt_parser()
    
    # Summary
    success = checker.print_summary()
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())

