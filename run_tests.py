#!/usr/bin/env python3
"""
Run all tests and system checks
"""
import subprocess
import sys
from pathlib import Path


def run_command(cmd, description):
    """Run a command and return success status"""
    print("\n" + "="*60)
    print(f"{description}")
    print("="*60)
    
    result = subprocess.run(cmd, shell=True, capture_output=False)
    return result.returncode == 0


def main():
    """Run all tests"""
    print("="*60)
    print("ML AGENT PLATFORM - TEST SUITE")
    print("="*60)
    
    # Change to backend directory
    backend_dir = Path(__file__).parent
    import os
    os.chdir(backend_dir)
    
    tests_passed = []
    tests_failed = []
    
    # 1. System check
    if run_command("python scripts/check_system.py", "System Check"):
        tests_passed.append("System Check")
    else:
        tests_failed.append("System Check")
    
    # 2. Connection tests
    if run_command("pytest tests/test_connections.py -v", "Connection Tests"):
        tests_passed.append("Connection Tests")
    else:
        tests_failed.append("Connection Tests")
    
    # 3. Prompt parser tests
    if run_command("pytest tests/test_prompt_parser.py -v", "Prompt Parser Tests"):
        tests_passed.append("Prompt Parser Tests")
    else:
        tests_failed.append("Prompt Parser Tests")
    
    # 4. API endpoint tests
    if run_command("pytest tests/test_api_endpoints.py -v", "API Endpoint Tests"):
        tests_passed.append("API Endpoint Tests")
    else:
        tests_failed.append("API Endpoint Tests")
    
    # 5. ML pipeline tests
    if run_command("python scripts/test_ml_pipeline.py", "ML Pipeline Tests"):
        tests_passed.append("ML Pipeline Tests")
    else:
        tests_failed.append("ML Pipeline Tests")
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    print(f"✅ Passed: {len(tests_passed)}")
    for test in tests_passed:
        print(f"   ✅ {test}")
    
    if tests_failed:
        print(f"\n❌ Failed: {len(tests_failed)}")
        for test in tests_failed:
            print(f"   ❌ {test}")
    else:
        print("\n🎉 ALL TESTS PASSED!")
        print("System is ready for ML model creation!")
    
    return len(tests_failed) == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

