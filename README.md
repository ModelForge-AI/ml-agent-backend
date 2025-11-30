# ML Agent Platform - Backend

FastAPI backend for the ML Agent Platform, providing REST APIs, WebSocket support, and ML model training capabilities.

## 🚀 Features

- **FastAPI** REST API with automatic OpenAPI documentation
- **MongoDB** with GridFS for dataset and model storage
- **WebSocket** support for real-time training progress
- **AI Agent** integration (Groq LLM) for intelligent suggestions
- **JWT Authentication** with OAuth support (Google, GitHub)
- **Background Jobs** with Celery and Redis
- **Model Training** with scikit-learn, XGBoost
- **Hyperparameter Tuning** with Optuna
- **Model Deployment** code generation

## 📋 Prerequisites

- Python 3.11+
- MongoDB 5.0+ (local or MongoDB Atlas)
- Redis (optional, for caching and job queues)

## 🛠️ Setup

### 1. Create Virtual Environment

```bash
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Environment Configuration

Create a `.env` file in the backend directory:

```env
# MongoDB
MONGODB_URL=mongodb://localhost:27017
MONGODB_DB_NAME=ml_agent_db

# Security
SECRET_KEY=your-secret-key-change-in-production
ACCESS_TOKEN_EXPIRE_MINUTES=30

# LLM Provider
GROQ_API_KEY=your-groq-api-key
LLM_PROVIDER=groq
GROQ_MODEL=llama-3.1-8b-instant

# OAuth (optional)
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
GITHUB_CLIENT_ID=your-github-client-id
GITHUB_CLIENT_SECRET=your-github-client-secret

# CORS
ALLOWED_ORIGINS=http://localhost:5173,http://localhost:3000
```

### 4. Start the Server

```bash
python start.py
```

The API will be available at `http://localhost:8000`

- **API Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 📁 Project Structure

```
backend/
├── app/
│   ├── api/          # FastAPI endpoints
│   ├── core/         # Configuration, database, dependencies
│   ├── models/       # Pydantic models
│   ├── services/     # Business logic
│   ├── schemas/      # API request/response schemas
│   └── utils/        # Utility functions
├── tests/            # Test files
└── requirements.txt
```

## 🔗 Related Repositories

- **Frontend**: [ml-agent-frontend](https://github.com/YOUR_USERNAME/ml-agent-frontend)
- **Documentation**: [ml-agent-docs](https://github.com/YOUR_USERNAME/ml-agent-docs)

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/test_datasets.py
```

## 📝 API Documentation

Once the server is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 🤝 Contributing

See the main [Contributing Guide](https://github.com/YOUR_USERNAME/ml-agent-docs/blob/main/CONTRIBUTING.md).

## 📄 License

MIT License
