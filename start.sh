#!/bin/bash
echo "Starting ML Agent Platform Backend..."
cd "$(dirname "$0")"

if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

source venv/bin/activate
echo "Installing dependencies..."
pip install -r requirements.txt
echo "Starting server..."
python start.py

