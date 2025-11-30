"""
API endpoint for conversational AI interaction
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException, status
from pydantic import BaseModel
from typing import List, Optional, Dict
from bson import ObjectId
from datetime import datetime

from app.core.database import get_database
from app.core.logging import get_logger
from app.core.config import settings
from app.services.conversational_ai import ConversationalAI
from app.services.prompt_parser import PromptParser
from app.utils.dataset_loader import load_dataset_from_storage

router = APIRouter()
logger = get_logger(__name__)


def make_json_serializable(obj):
    """
    Recursively convert datetime objects and other non-serializable objects to JSON-compatible format
    """
    import json
    
    # Handle None
    if obj is None:
        return None
    
    # Handle datetime objects (check for both datetime.datetime and datetime.date)
    if isinstance(obj, datetime):
        return obj.isoformat()
    elif hasattr(obj, 'isoformat') and callable(getattr(obj, 'isoformat')):
        # Handle date objects or any object with isoformat method
        try:
            return obj.isoformat()
        except:
            pass
    
    # Handle ObjectId
    if isinstance(obj, ObjectId):
        return str(obj)
    
    # Handle dictionaries - recursively process all values
    if isinstance(obj, dict):
        result = {}
        for key, value in obj.items():
            try:
                # Recursively process the value
                result[str(key)] = make_json_serializable(value)
            except Exception as e:
                logger.warning(f"Failed to serialize dict key '{key}': {e}")
                result[str(key)] = str(value)
        return result
    
    # Handle lists and tuples
    if isinstance(obj, (list, tuple)):
        return [make_json_serializable(item) for item in obj]
    
    # Handle sets
    if isinstance(obj, set):
        return [make_json_serializable(item) for item in obj]
    
    # Handle objects with __dict__ attribute
    if hasattr(obj, '__dict__'):
        try:
            return make_json_serializable(obj.__dict__)
        except:
            return str(obj)
    
    # Check if it's already JSON serializable
    try:
        json.dumps(obj)
        return obj
    except (TypeError, ValueError) as e:
        # Not JSON serializable - try to get string representation
        try:
            return str(obj)
        except:
            return f"<non-serializable: {type(obj).__name__}>"


async def safe_send_json(websocket: WebSocket, data: dict):
    """
    Safely send JSON via WebSocket with automatic datetime serialization
    """
    try:
        # Convert to JSON-serializable format
        serializable_data = make_json_serializable(data)
        await websocket.send_json(serializable_data)
    except TypeError as e:
        # If there's still a serialization error, try one more pass
        logger.warning(f"JSON serialization error (first attempt): {e}", extra={"data_type": str(type(data))})
        try:
            # Do a more aggressive conversion
            import json
            # Try to identify the problematic field
            for key, value in data.items():
                try:
                    json.dumps(value)
                except TypeError:
                    logger.debug(f"Problematic key: {key}, type: {type(value)}")
                    if isinstance(value, dict):
                        data[key] = make_json_serializable(value)
                    else:
                        data[key] = str(value)
            
            serializable_data = make_json_serializable(data)
            await websocket.send_json(serializable_data)
        except Exception as e2:
            logger.error(f"JSON serialization error (second attempt): {e2}", exc_info=True)
            # Send a simple error message instead
            await websocket.send_json({
                "type": "error",
                "error": "Failed to serialize response data. Please try again."
            })
    except Exception as e:
        logger.error(f"Unexpected error sending JSON: {e}", exc_info=True)
        try:
            await websocket.send_json({
                "type": "error",
                "error": f"An error occurred: {str(e)}"
            })
        except:
            pass  # If we can't even send an error, just fail silently


class ConversationMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str
    type: Optional[str] = None  # "message", "question", "answer"
    id: Optional[str] = None


class ConversationRequest(BaseModel):
    prompt: str
    conversation_history: Optional[List[ConversationMessage]] = None
    session_id: Optional[str] = None


class QuestionAnswerRequest(BaseModel):
    question_id: str
    answer: str
    conversation_history: List[ConversationMessage]
    session_id: Optional[str] = None


@router.post("/conversation/start")
async def start_conversation(request: ConversationRequest):
    """
    Start or continue an AI conversation
    
    Returns:
    {
        "message": "AI response",
        "questions": [...],
        "next_action": "ask_question|create_project|wait_dataset",
        "extracted_info": {...},
        "session_id": "..."
    }
    """
    ai = ConversationalAI()
    
    # Convert conversation history to dict format
    history = []
    if request.conversation_history:
        for msg in request.conversation_history:
            history.append({
                "role": msg.role,
                "content": msg.content,
                "type": msg.type,
                "id": msg.id
            })
    
    result = await ai.start_conversation(request.prompt, history)
    
    # Generate session ID if not provided
    session_id = request.session_id or str(ObjectId())
    
    return {
        **result,
        "session_id": session_id
    }


@router.post("/conversation/answer")
async def answer_question(request: QuestionAnswerRequest):
    """
    Process answer to a clarifying question
    """
    ai = ConversationalAI()
    
    # Convert conversation history to dict format
    history = []
    for msg in request.conversation_history:
        history.append({
            "role": msg.role,
            "content": msg.content,
            "type": msg.type,
            "id": msg.id
        })
    
    result = await ai.process_answer(request.question_id, request.answer, history)
    
    return {
        **result,
        "session_id": request.session_id
    }


class CreateProjectRequest(BaseModel):
    extracted_info: Dict
    prompt: str
    session_id: Optional[str] = None


@router.post("/conversation/create-project")
async def create_project_from_conversation(request: CreateProjectRequest):
    """
    Automatically create a project from conversational AI extraction
    """
    db = get_database()
    
    # Extract project details
    extracted_info = request.extracted_info
    prompt = request.prompt
    session_id = request.session_id
    
    task_type = extracted_info.get("task_type") or "classification"
    model_type = extracted_info.get("model_type") or "random_forest"
    project_name = extracted_info.get("project_name") or "New ML Project"
    description = extracted_info.get("description") or prompt[:200]
    
    # Parse prompt for additional details
    parser = PromptParser()
    parsed_intent = await parser.parse_prompt(prompt)
    
    # Generate AI description
    from app.services.ai_agent import AIAgent
    ai_agent = AIAgent()
    ai_description = await ai_agent.generate_project_description(prompt, parsed_intent)
    
    # Create project document
    project_doc = {
        "name": project_name,
        "description": description or ai_description,
        "prompt": prompt,
        "task_type": task_type,
        "model_type": model_type,
        "status": "pending",
        "metadata": {
            "parsed_intent": parsed_intent,
            "conversation_session": session_id,
            "ai_generated": True,
            "confidence": extracted_info.get("confidence", "medium")
        },
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }
    
    result = await db.projects.insert_one(project_doc)
    project_id = str(result.inserted_id)
    
    # Update project doc for response
    project_doc["_id"] = project_id
    
    return {
        "project_id": project_id,
        "project": project_doc,
        "message": f"Project '{project_name}' created successfully!",
        "next_step": "upload_dataset"
    }


async def start_training_automatically(
    websocket: WebSocket,
    project_id: str,
    dataset_id: str,
    extracted_info: Dict
):
    """
    Automatically start model training after target column is selected
    """
    target_column = extracted_info.get("target_column")
    model_type = extracted_info.get("model_type", "random_forest")
    
    if not target_column:
        await safe_send_json(websocket, {
            "type": "error",
            "error": "Target column not specified"
        })
        return
    
    # Send message that training is starting
    await safe_send_json(websocket, {
        "type": "training_starting",
        "message": f"🚀 Starting training with {model_type} model. Target column: {target_column}",
        "project_id": project_id,
        "dataset_id": dataset_id,
        "model_type": model_type,
        "target_column": target_column
    })
    
    # Navigate to training via WebSocket or API
    # The frontend will handle connecting to the training WebSocket
    await safe_send_json(websocket, {
        "type": "redirect_to_training",
        "project_id": project_id,
        "dataset_id": dataset_id,
        "model_type": model_type,
        "target_column": target_column,
        "message": "Training configuration ready. Please proceed to training page."
    })


async def websocket_conversation(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint for real-time conversational AI
    
    Note: WebSocket connections bypass CORS middleware, so we manually check origins here.
    """
    logger.info(
        "WebSocket connection request received", 
        extra={
            "session_id": session_id, 
            "client_host": websocket.client.host if websocket.client else None,
            "client_port": websocket.client.port if websocket.client else None
        }
    )
    
    # Manual origin checking for WebSocket (CORS middleware doesn't apply to WebSockets)
    origin = None
    try:
        # Get origin from headers
        origin_header = websocket.headers.get("origin") or websocket.headers.get("Origin")
        if origin_header:
            origin = origin_header.lower().strip()
            logger.info(
                f"WebSocket origin received: {origin}",
                extra={
                    "session_id": session_id,
                    "raw_origin": origin_header
                }
            )
        else:
            logger.warning("No origin header in WebSocket request", extra={"session_id": session_id})
    except Exception as e:
        logger.warning(f"Could not read origin header: {e}", extra={"session_id": session_id}, exc_info=True)
    
    # Get allowed origins (normalized to lowercase)
    allowed_origins = [o.lower().strip() for o in settings.ALLOWED_ORIGINS]
    logger.debug(
        f"Allowed origins: {allowed_origins}",
        extra={
            "session_id": session_id,
            "debug_mode": settings.DEBUG,
            "allowed_origins": allowed_origins
        }
    )
    
    # Check if origin is allowed
    origin_allowed = False
    if not origin:
        # No origin header - in debug mode, allow it (may be from same origin or tool)
        if settings.DEBUG:
            logger.info("No origin header, allowing in debug mode", extra={"session_id": session_id})
            origin_allowed = True
        else:
            logger.warning("No origin header and not in debug mode", extra={"session_id": session_id})
            origin_allowed = False
    elif origin in allowed_origins:
        # Exact match
        logger.info(f"Origin matched exactly: {origin}", extra={"session_id": session_id})
        origin_allowed = True
    elif settings.DEBUG and ("localhost" in origin or "127.0.0.1" in origin):
        # In debug mode, allow any localhost variation
        logger.info(
            f"Allowing localhost origin in debug mode: {origin}",
            extra={
                "session_id": session_id,
                "matched_origins": allowed_origins
            }
        )
        origin_allowed = True
    else:
        # Origin not allowed
        logger.warning(
            f"Origin not allowed: {origin}",
            extra={
                "session_id": session_id,
                "allowed_origins": allowed_origins,
                "received_origin": origin
            }
        )
        origin_allowed = False
    
    # Reject connection if origin not allowed
    if not origin_allowed:
        try:
            await websocket.close(code=1008, reason="Origin not allowed")
        except Exception as e:
            logger.error(f"Failed to close WebSocket: {e}", extra={"session_id": session_id})
        return
    
    try:
        # Check WebSocket state before accepting
        if websocket.client_state.name != "CONNECTING":
            logger.warning(
                f"WebSocket not in CONNECTING state: {websocket.client_state.name}",
                extra={"session_id": session_id}
            )
        
        await websocket.accept()
        logger.info("✓ WebSocket connection accepted successfully", extra={"session_id": session_id})
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        logger.error(
            "✗ Failed to accept WebSocket connection",
            extra={
                "session_id": session_id, 
                "error": str(e),
                "error_type": type(e).__name__,
                "client_state": websocket.client_state.name if hasattr(websocket, 'client_state') else 'unknown',
                "traceback": error_trace
            },
            exc_info=True
        )
        # Try to close gracefully
        try:
            if websocket.client_state.name != "DISCONNECTED":
                await websocket.close(code=1003, reason=f"Server error: {str(e)}")
        except:
            pass
        return
    
    # Initialize variables (don't initialize AI yet - do it lazily when needed)
    ai = None  # Will be initialized on first message
    conversation_history = []
    extracted_info = {}  # Store extracted info across messages
    current_project_id = None  # Store project ID after creation
    current_dataset_id = None  # Store dataset ID after upload
    welcome_sent = False
    
    try:
        # Send welcome message immediately upon connection (only once)
        logger.debug("Preparing welcome message", extra={"session_id": session_id})
        welcome_msg = {
            "type": "response",
            "message": "Hello! 👋 I'm your AI assistant for ModelForge AI. I'll guide you through creating your machine learning project step by step.\n\n**What would you like to build?** For example:\n- A spam email classifier\n- A house price prediction model\n- A customer churn predictor\n- Or describe your own ML task!",
            "questions": [],
            "next_action": "wait_message",
            "extracted_info": {},
            "session_id": session_id,
            "conversation_stage": "understanding_task"
        }
        logger.debug("Sending welcome message", extra={"session_id": session_id})
        await safe_send_json(websocket, welcome_msg)
        welcome_sent = True
        conversation_history.append({"role": "assistant", "content": welcome_msg["message"]})
        logger.info("✓ Welcome message sent successfully", extra={"session_id": session_id})
        
        while True:
            # Receive message from client
            data = await websocket.receive_json()
            message_type = data.get("type")
            
            if message_type == "message":
                # User sent a message
                prompt = data.get("prompt", "")
                
                if prompt:
                    # Initialize AI if not already done
                    if ai is None:
                        try:
                            ai = ConversationalAI()
                        except Exception as e:
                            logger.error(f"Failed to initialize AI: {e}", extra={"session_id": session_id})
                            await safe_send_json(websocket, {
                                "type": "error",
                                "error": "AI service unavailable. Please try again."
                            })
                            continue
                    
                    # Start conversation
                    result = await ai.start_conversation(prompt, conversation_history)
                    
                    # Add to history
                    conversation_history.append({"role": "user", "content": prompt})
                    conversation_history.append({"role": "assistant", "content": result.get("message", "")})
                    
                    # Update extracted info
                    if result.get("extracted_info"):
                        extracted_info.update(result.get("extracted_info", {}))
                    
                    # Send response (ensure all data is JSON serializable)
                    await safe_send_json(websocket, {
                        "type": "response",
                        "message": result.get("message"),
                        "questions": result.get("questions", []),
                        "next_action": result.get("next_action"),
                        "extracted_info": extracted_info,
                        "session_id": session_id,
                        "conversation_stage": result.get("conversation_stage", "clarifying_details")
                    })
            
            elif message_type == "answer":
                # User answered a question
                question_id = data.get("question_id")
                answer = data.get("answer")
                # Update extracted_info from message if provided
                if data.get("extracted_info"):
                    extracted_info.update(data.get("extracted_info"))
                
                logger.debug(
                    "Answer received",
                    extra={
                        "session_id": session_id,
                        "question_id": question_id,
                        "answer": answer,
                        "extracted_info": extracted_info,
                        "project_id": current_project_id,
                        "dataset_id": current_dataset_id
                    }
                )
                
                if question_id and answer:
                    # Initialize AI if not already done
                    if ai is None:
                        try:
                            ai = ConversationalAI()
                        except Exception as e:
                            logger.error(f"Failed to initialize AI: {e}", extra={"session_id": session_id})
                            await safe_send_json(websocket, {
                                "type": "error",
                                "error": "AI service unavailable. Please try again."
                            })
                            continue
                    
                    # Pass current extracted_info to process_answer
                    result = await ai.process_answer(question_id, answer, conversation_history, extracted_info)
                    
                    logger.debug(
                        "Process answer result",
                        extra={
                            "session_id": session_id,
                            "next_action": result.get('next_action'),
                            "extracted_info": result.get('extracted_info')
                        }
                    )
                    
                    # Update extracted info
                    if result.get("extracted_info"):
                        extracted_info.update(result.get("extracted_info", {}))
                    
                    # Update history
                    conversation_history.append({"role": "user", "content": answer})
                    conversation_history.append({"role": "assistant", "content": result.get("message", "")})
                    
                    # Filter out duplicate questions that were already asked
                    questions = result.get("questions", [])
                    filtered_questions = []
                    asked_question_ids = set()
                    
                    # Check conversation history for already-asked questions
                    for msg in conversation_history:
                        content = msg.get("content", "")
                        # Look for question patterns
                        if "?" in content and msg.get("role") == "assistant":
                            # Extract question IDs that were already asked
                            if "q_task_type" in content.lower() or "task" in content.lower() and "type" in content.lower():
                                asked_question_ids.add("q_task_type")
                            if "q_model_type" in content.lower() or ("model" in content.lower() and "type" in content.lower()):
                                asked_question_ids.add("q_model_type")
                            if "target" in content.lower() or "column" in content.lower():
                                asked_question_ids.add("q_target_column")
                    
                    # Filter questions
                    for q in questions:
                        q_id = q.get("id", "")
                        # Don't include questions that were already asked AND answered
                        if q_id in asked_question_ids:
                            # Check if we have the answer already
                            field = q.get("field", "")
                            if field == "task_type" and extracted_info.get("task_type"):
                                continue  # Skip, already answered
                            if field == "model_type" and extracted_info.get("model_type"):
                                continue  # Skip, already answered
                            if field == "target_column" and extracted_info.get("target_column"):
                                continue  # Skip, already answered
                        filtered_questions.append(q)
                    
                    # Update result with filtered questions
                    result["questions"] = filtered_questions
                    if not filtered_questions and result.get("next_action") == "ask_question":
                        # If no questions left, move forward
                        if extracted_info.get("task_type") and extracted_info.get("model_type"):
                            result["next_action"] = "create_project"
                    
                    # Ensure project_id and dataset_id are in extracted_info for frontend
                    if current_project_id:
                        extracted_info["project_id"] = current_project_id
                    if current_dataset_id:
                        extracted_info["dataset_id"] = current_dataset_id
                    
                    # Check if ready to start training
                    if result.get("next_action") == "start_training":
                        logger.info(
                            "Ready to start training",
                            extra={
                                "session_id": session_id,
                                "project_id": current_project_id or extracted_info.get('project_id'),
                                "dataset_id": current_dataset_id or extracted_info.get('dataset_id'),
                                "target_column": extracted_info.get('target_column'),
                                "model_type": extracted_info.get('model_type')
                            }
                        )
                        
                        # Get IDs from extracted_info if not in session state
                        project_id = current_project_id or extracted_info.get("project_id")
                        dataset_id = current_dataset_id or extracted_info.get("dataset_id")
                        
                        if project_id and dataset_id:
                            # Automatically start training
                            logger.info("Starting training automatically", extra={"session_id": session_id, "project_id": project_id, "dataset_id": dataset_id})
                            try:
                                await start_training_automatically(
                                    websocket,
                                    project_id,
                                    dataset_id,
                                    extracted_info
                                )
                            except Exception as e:
                                logger.error(
                                    "Error in start_training_automatically",
                                    extra={"session_id": session_id, "project_id": project_id, "dataset_id": dataset_id},
                                    exc_info=True
                                )
                                # Fallback: send response to frontend
                                await safe_send_json(websocket, {
                                    "type": "response",
                                    "message": result.get("message", "✅ Ready to start training! Redirecting..."),
                                    "questions": [],
                                    "next_action": "start_training",
                                    "extracted_info": extracted_info,
                                    "session_id": session_id,
                                    "conversation_stage": result.get("conversation_stage", "ready_to_train")
                                })
                        else:
                            # Send response with next_action for frontend to handle
                            logger.warning(
                                "Missing project_id or dataset_id, sending response to frontend",
                                extra={"session_id": session_id, "has_project_id": bool(project_id), "has_dataset_id": bool(dataset_id)}
                            )
                            await safe_send_json(websocket, {
                                "type": "response",
                                "message": result.get("message", "✅ Ready to start training! Redirecting..."),
                                "questions": [],
                                "next_action": "start_training",
                                "extracted_info": extracted_info,
                                "session_id": session_id,
                                "conversation_stage": result.get("conversation_stage", "ready_to_train")
                            })
                    else:
                        logger.debug("Sending regular response", extra={"session_id": session_id, "next_action": result.get('next_action')})
                        await safe_send_json(websocket, {
                            "type": "response",
                            "message": result.get("message"),
                            "questions": filtered_questions,
                            "next_action": result.get("next_action"),
                            "extracted_info": extracted_info,
                            "session_id": session_id,
                            "conversation_stage": result.get("conversation_stage", "clarifying_details")
                        })
                else:
                    # Invalid answer - send error response
                    logger.warning("Invalid answer received", extra={"session_id": session_id, "question_id": question_id, "answer": answer})
                    await safe_send_json(websocket, {
                        "type": "error",
                        "error": "Invalid question or answer provided. Please try again."
                    })
            
            elif message_type == "analyze_dataset":
                # Dataset uploaded, analyze it and ask questions
                dataset_id = data.get("dataset_id")
                dataset_metadata = data.get("dataset_metadata", {})
                extracted_info = data.get("extracted_info", {})
                
                if not dataset_id:
                    await safe_send_json(websocket, {
                        "type": "error",
                        "error": "Dataset ID not provided"
                    })
                    continue
                
                # Update extracted info with dataset info
                current_dataset_id = dataset_id
                if dataset_metadata:
                    extracted_info["dataset_id"] = dataset_id
                    extracted_info["dataset_analyzed"] = True
                
                # Load dataset document to get full metadata if needed
                db = get_database()
                dataset_doc = await db.datasets.find_one({"_id": ObjectId(dataset_id)})
                if not dataset_doc:
                    await safe_send_json(websocket, {
                        "type": "error",
                        "error": f"Dataset with ID {dataset_id} not found"
                    })
                    continue
                
                # Merge metadata from database if not fully provided
                if not dataset_metadata.get("column_names"):
                    dataset_metadata["column_names"] = dataset_doc.get("column_names", [])
                if not dataset_metadata.get("column_types"):
                    dataset_metadata["column_types"] = dataset_doc.get("column_types", {})
                if not dataset_metadata.get("rows"):
                    dataset_metadata["rows"] = dataset_doc.get("rows", 0)
                if not dataset_metadata.get("columns"):
                    dataset_metadata["columns"] = dataset_doc.get("columns", 0)
                if not dataset_metadata.get("data_quality_report"):
                    dataset_metadata["data_quality_report"] = dataset_doc.get("data_quality_report", {})
                
                logger.info("Dataset uploaded", extra={"session_id": session_id, "dataset_id": dataset_id, "current_dataset_id": current_dataset_id})
                
                # Analyze dataset and ask intelligent questions
                result = await ai.analyze_dataset_and_ask_questions(
                    dataset_id=dataset_id,
                    dataset_doc=dataset_doc,
                    dataset_metadata=dataset_metadata,
                    conversation_history=conversation_history,
                    extracted_info=extracted_info
                )
                
                # Update extracted info
                if result.get("extracted_info"):
                    extracted_info.update(result.get("extracted_info", {}))
                
                # Update history
                conversation_history.append({
                    "role": "assistant",
                    "content": result.get("message", "")
                })
                
                await safe_send_json(websocket, {
                    "type": "response",
                    "message": result.get("message"),
                    "questions": result.get("questions", []),
                    "next_action": result.get("next_action"),
                    "extracted_info": extracted_info,
                    "dataset_insights": result.get("dataset_insights", {}),
                    "session_id": session_id,
                    "conversation_stage": result.get("conversation_stage", "analyzing_dataset")
                })
            
            elif message_type == "create_project":
                # User wants to create project
                extracted_info = data.get("extracted_info", {})
                prompt = data.get("prompt", "")
                
                # Create project
                db = get_database()
                task_type = extracted_info.get("task_type") or "classification"
                model_type = extracted_info.get("model_type") or "random_forest"
                project_name = extracted_info.get("project_name") or "New ML Project"
                description = extracted_info.get("description") or prompt[:200]
                
                # Parse prompt
                parser = PromptParser()
                parsed_intent = await parser.parse_prompt(prompt)
                
                # Generate description
                from app.services.ai_agent import AIAgent
                ai_agent = AIAgent()
                ai_description = await ai_agent.generate_project_description(prompt, parsed_intent)
                
                # Create project
                project_doc = {
                    "name": project_name,
                    "description": description or ai_description,
                    "prompt": prompt,
                    "task_type": task_type,
                    "model_type": model_type,
                    "status": "pending",
                    "metadata": {
                        "parsed_intent": parsed_intent,
                        "conversation_session": session_id,
                        "ai_generated": True,
                        "confidence": extracted_info.get("confidence", "medium")
                    },
                    "created_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow()
                }
                
                result = await db.projects.insert_one(project_doc)
                project_id = str(result.inserted_id)
                current_project_id = project_id  # Store for later use
                extracted_info["project_id"] = project_id  # Also store in extracted_info
                
                # Prepare project for JSON (with _id added)
                project_for_response = {**project_doc, "_id": project_id}
                
                # Convert entire message including nested project dict (datetime objects will be converted)
                await safe_send_json(websocket, {
                    "type": "project_created",
                    "project_id": project_id,
                    "project": project_for_response,
                    "message": f"Project '{project_name}' created successfully! Now please upload your dataset.",
                    "next_step": "upload_dataset"
                })
    
    except WebSocketDisconnect:
        logger.info("Client disconnected from conversation WebSocket", extra={"session_id": session_id})
    except Exception as e:
        logger.error(
            "Conversation error",
            extra={"session_id": session_id, "error": str(e)},
            exc_info=True
        )
        try:
            await safe_send_json(websocket, {
                "type": "error",
                "error": f"I encountered an error. Please try again or rephrase your request."
            })
        except:
            pass

