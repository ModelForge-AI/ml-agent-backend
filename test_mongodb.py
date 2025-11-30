#!/usr/bin/env python3
"""
Quick script to test MongoDB connection
"""
from pymongo import MongoClient
import sys

def test_connection():
    try:
        # Try to connect
        client = MongoClient('mongodb://localhost:27017', serverSelectionTimeoutMS=5000)
        
        # Test connection
        client.server_info()
        print("[SUCCESS] MongoDB Connection: OK")
        print(f"   Server Version: {client.server_info()['version']}")
        
        # List databases
        db_list = client.list_database_names()
        print(f"   Available Databases: {db_list}")
        
        # Test database creation
        db = client['ml_agent_db']
        test_collection = db['test']
        test_collection.insert_one({'test': 'connection', 'status': 'working'})
        test_collection.delete_one({'test': 'connection'})
        print("   Database 'ml_agent_db' is ready!")
        
        client.close()
        return True
        
    except Exception as e:
        print(f"[FAILED] MongoDB Connection: ERROR")
        print(f"   Error: {str(e)}")
        print("\n   Troubleshooting:")
        print("   1. Make sure MongoDB service is running")
        print("   2. Check if MongoDB Compass can connect")
        print("   3. Verify connection string: mongodb://localhost:27017")
        return False

if __name__ == "__main__":
    success = test_connection()
    sys.exit(0 if success else 1)

