"""
Conversational AI Service for Interactive Project Creation
Uses Groq (Llama 3.1 8B) for intelligent conversation and automatic project setup
"""
import json
import pandas as pd
from typing import Dict, List, Optional, Tuple
from app.core.config import settings
from app.services.data_processor import DataProcessor

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False


class ConversationalAI:
    """
    Conversational AI agent that asks clarifying questions and automatically creates projects
    Uses Groq Llama 3.1 8B for intelligent conversation
    """
    
    def __init__(self):
        self.groq_client = None
        if GROQ_AVAILABLE and settings.GROQ_API_KEY:
            try:
                self.groq_client = Groq(api_key=settings.GROQ_API_KEY)
            except Exception as e:
                print(f"Warning: Failed to initialize Groq client for Conversational AI: {e}")
    
    async def start_conversation(self, initial_prompt: str, conversation_history: List[Dict] = None) -> Dict:
        """
        Start or continue a conversation with the AI
        
        Returns:
        {
            "message": "AI response text",
            "questions": [{"id": "q1", "question": "...", "options": [...]}],
            "next_action": "ask_question|create_project|wait_dataset",
            "extracted_info": {...},
            "confidence": "high|medium|low"
        }
        """
        if not self.groq_client:
            return self._fallback_response(initial_prompt)
        
        conversation_history = conversation_history or []
        
        # Build conversation context
        system_prompt = """You are an intelligent AI assistant for ModelForge AI, an ML platform.
Your job is to guide users through creating complete machine learning projects through natural conversation.

WORKFLOW STAGES (MUST FOLLOW IN ORDER):
1. UNDERSTAND TASK: Ask about what they want to predict/classify
2. CLARIFY DETAILS: Ask specific questions about task type, model preference
3. CREATE PROJECT: Once you have task_type, model_type, and project_name - CREATE THE PROJECT
4. WAIT FOR DATASET: After project is created, ask user to upload their dataset. DO NOT ask about target columns or dataset details until dataset is uploaded.
5. ANALYZE DATASET: Only after dataset is uploaded, analyze it and ask about target column
6. START TRAINING: After target column is selected, automatically proceed to training

IMPORTANT RULES:
- NEVER ask about target columns or dataset details BEFORE dataset is uploaded
- After project creation, ONLY ask user to upload dataset
- Only analyze dataset and ask target column questions AFTER dataset upload is confirmed
- After target column is selected, automatically proceed to training with next_action: "start_training"

AVAILABLE TASK TYPES: classification, regression
AVAILABLE MODELS: random_forest, logistic_regression, xgboost, gradient_boosting, decision_tree, linear_regression

CONVERSATION GUIDELINES:
- Be friendly, helpful, and conversational
- Ask ONE question at a time with clear multiple choice options
- Progressively gather information through natural dialogue
- If user mentions something vague, ask clarifying questions
- Extract information from context and user responses
- When you have task_type + model_type + project_name, create the project with next_action: "create_project"
- After project creation, ask user to upload dataset with next_action: "wait_dataset"

EXTRACTION PRIORITY:
1. task_type (classification/regression) - MOST IMPORTANT
2. What they want to predict (helps understand task)
3. model_type (suggest based on task if not specified)
4. project_name (generate from their description)

Format your response as JSON:
{
    "message": "Your conversational response - be natural and helpful",
    "questions": [
        {
            "id": "q1",
            "question": "Clear, specific question",
            "options": ["Option 1", "Option 2", "Option 3"],
            "field": "task_type|model_type|target_column|dataset"
        }
    ],
    "next_action": "ask_question|create_project|wait_dataset|continue",
    "extracted_info": {
        "task_type": "classification|regression|null",
        "model_type": "random_forest|logistic_regression|xgboost|gradient_boosting|decision_tree|linear_regression|null",
        "project_name": "descriptive name|null",
        "description": "what they want to build|null",
        "target_column": "column name|null",
        "confidence": "high|medium|low"
    },
    "conversation_stage": "understanding_task|clarifying_details|ready_to_create|project_created"
}"""
        
        # Build conversation context
        conversation_context = "Conversation History:\n"
        for msg in conversation_history[-5:]:  # Last 5 messages
            role = msg.get("role", "user")
            content = msg.get("content", "")
            conversation_context += f"{role.capitalize()}: {content}\n"
        
        user_prompt = f"""{conversation_context}

User's latest message: "{initial_prompt}"

TASK ANALYSIS:
1. Analyze what the user wants to build
2. Identify missing information (task_type, model_type, project_name)
3. Ask targeted questions to fill gaps
4. Be conversational and guide them naturally

EXTRACTION STRATEGY:
- Look for keywords: "predict", "classify", "forecast", "price", "category", "spam", "sentiment"
- Classification indicators: "category", "class", "type", "label", "spam", "fraud", "sentiment"
- Regression indicators: "price", "amount", "value", "forecast", "prediction of numbers"
- Model hints: "xgboost", "random forest", "neural network", "tree-based", "linear"

RESPOND APPROPRIATELY:
- FIRST: Check extracted_info to see what's already been collected
- If task_type is already extracted → DON'T ask about it again
- If model_type is already extracted → DON'T ask about it again  
- If task_type is clear → ask about model preference or generate name
- If task is vague → ask "What do you want to predict/classify?"
- If enough info (task_type + model_type + project_name) → create project with next_action: "create_project"
- After project creation → ask user to upload dataset with next_action: "wait_dataset"
- NEVER ask about dataset details or target columns before dataset is uploaded
- NEVER repeat questions that have already been answered
- Always check extracted_info before asking new questions
- Always be helpful and guide the conversation forward"""
        
        try:
            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.groq_client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.7,
                    max_tokens=1200,
                    response_format={"type": "json_object"}
                )
            )
            
            result = json.loads(response.choices[0].message.content)
            
            # Validate and normalize response
            result = self._validate_response(result)
            
            return result
        
        except Exception as e:
            print(f"Conversational AI error: {e}")
            import traceback
            traceback.print_exc()
            return self._fallback_response(initial_prompt)
    
    def _validate_response(self, response: Dict) -> Dict:
        """Validate and normalize AI response"""
        # Ensure required fields
        if "message" not in response:
            response["message"] = "I understand. Let me help you create your ML project."
        
        if "questions" not in response:
            response["questions"] = []
        
        if "extracted_info" not in response:
            response["extracted_info"] = {}
        
        extracted = response["extracted_info"]
        
        # Validate and normalize task_type
        if "task_type" in extracted and extracted["task_type"]:
            task = extracted["task_type"].lower()
            if "classif" in task:
                extracted["task_type"] = "classification"
            elif "regress" in task or "numer" in task:
                extracted["task_type"] = "regression"
            elif task not in ["classification", "regression"]:
                extracted["task_type"] = None
        
        # Validate model_type
        if "model_type" in extracted and extracted["model_type"]:
            model = extracted["model_type"].lower()
            valid_models = ["random_forest", "logistic_regression", "xgboost", "gradient_boosting", "decision_tree", "linear_regression"]
            if model not in valid_models:
                # Try to match
                if "xgb" in model:
                    extracted["model_type"] = "xgboost"
                elif "logistic" in model:
                    extracted["model_type"] = "logistic_regression"
                elif "random" in model or "forest" in model:
                    extracted["model_type"] = "random_forest"
                elif "gradient" in model:
                    extracted["model_type"] = "gradient_boosting"
                elif "decision" in model or "tree" in model:
                    extracted["model_type"] = "decision_tree"
                elif "linear" in model:
                    extracted["model_type"] = "linear_regression"
                else:
                    # Default based on task
                    if extracted.get("task_type") == "regression":
                        extracted["model_type"] = "random_forest"
                    else:
                        extracted["model_type"] = "random_forest"
        
        # Generate project_name if missing
        if not extracted.get("project_name") and extracted.get("description"):
            desc = extracted["description"][:50]
            extracted["project_name"] = f"{desc.title()} ML Project"
        
        # Remove questions about already-extracted information
        if "questions" in response and response["questions"]:
            filtered_questions = []
            for q in response["questions"]:
                field = q.get("field", "")
                # Don't ask about fields we already have
                if field == "task_type" and extracted.get("task_type"):
                    continue
                if field == "model_type" and extracted.get("model_type"):
                    continue
                if field == "target_column" and extracted.get("target_column"):
                    continue
                if field == "project_name" and extracted.get("project_name"):
                    continue
                filtered_questions.append(q)
            response["questions"] = filtered_questions
        
        # Determine next_action
        if "next_action" not in response:
            # If we have target column, task type, and model type - ready to train
            if extracted.get("target_column") and extracted.get("task_type") and extracted.get("model_type"):
                response["next_action"] = "start_training"
            # If we have task type and model type - ready to create project
            elif extracted.get("task_type") and extracted.get("model_type"):
                response["next_action"] = "create_project"
            # If we have questions to ask - ask them
            elif response.get("questions"):
                response["next_action"] = "ask_question"
            # Otherwise continue
            else:
                response["next_action"] = "continue"
        
        if "confidence" not in extracted:
            # Set confidence based on completeness
            if extracted.get("task_type") and extracted.get("model_type"):
                extracted["confidence"] = "high"
            elif extracted.get("task_type"):
                extracted["confidence"] = "medium"
            else:
                extracted["confidence"] = "low"
        
        return response
    
    def _fallback_response(self, initial_prompt: str) -> Dict:
        """Fallback response when AI is unavailable"""
        prompt_lower = initial_prompt.lower()
        
        # Simple extraction
        task_type = "classification"
        if any(word in prompt_lower for word in ["regression", "predict value", "price", "amount", "forecast"]):
            task_type = "regression"
        
        model_type = "random_forest"
        if "xgboost" in prompt_lower or "xgb" in prompt_lower:
            model_type = "xgboost"
        elif "logistic" in prompt_lower:
            model_type = "logistic_regression"
        
        # Generate project name
        words = initial_prompt.split()[:5]
        project_name = " ".join(words).title() + " Model"
        
        questions = []
        if not task_type or task_type not in ["classification", "regression"]:
            questions.append({
                "id": "q1",
                "question": "What type of machine learning task is this?",
                "options": [
                    "Classification (predicting categories/classes)",
                    "Regression (predicting numerical values)"
                ],
                "field": "task_type"
            })
        
        return {
            "message": f"I understand you want to create a {task_type} model. Let me help you set this up.",
            "questions": questions,
            "next_action": "ask_question" if questions else "create_project",
            "extracted_info": {
                "task_type": task_type,
                "model_type": model_type,
                "project_name": project_name,
                "description": initial_prompt[:200],
                "confidence": "medium"
            },
            "needs_clarification": len(questions) > 0
        }
    
    async def process_answer(
        self, 
        question_id: str, 
        answer: str, 
        conversation_history: List[Dict],
        extracted_info: Dict = None
    ) -> Dict:
        """
        Process user's answer to a clarifying question
        
        Returns updated conversation state
        """
        if not self.groq_client:
            return self._fallback_process_answer(question_id, answer, conversation_history)
        
        extracted_info = extracted_info or {}
        
        # Check if this is a target column answer - if so, prepare for training
        if question_id and ("target" in question_id.lower() or "column" in question_id.lower()):
            import re
            # Extract just the column name (remove any extra text)
            target_column = answer.strip()
            
            # If answer contains parentheses, extract just the part before it
            if "(" in target_column:
                target_column = target_column.split("(")[0].strip()
            
            # Clean up: remove trailing punctuation but keep underscores and alphanumeric
            target_column = re.sub(r'[^\w_]+$', '', target_column).strip()
            
            # If still empty or looks wrong, try extracting from words
            if not target_column or len(target_column) < 2:
                # Try to find column name in answer (split by space and take first word)
                words = answer.strip().split()
                if words:
                    target_column = words[0].strip()
                    # Remove any trailing punctuation
                    target_column = re.sub(r'[^\w_]+$', '', target_column).strip()
            
            # Store the cleaned target column
            extracted_info["target_column"] = target_column
            
            print(f"🔵 [DEBUG ConversationalAI] Target column question answered")
            print(f"  - Original answer: '{answer}'")
            print(f"  - Extracted target_column: '{target_column}'")
            print(f"  - Has task_type: {bool(extracted_info.get('task_type'))}")
            print(f"  - Has model_type: {bool(extracted_info.get('model_type'))}")
            print(f"  - Has target_column: {bool(extracted_info.get('target_column'))}")
            print(f"  - Current extracted_info keys: {list(extracted_info.keys())}")
            
            # If we have all required info, prepare for training
            if extracted_info.get("target_column") and extracted_info.get("task_type") and extracted_info.get("model_type"):
                print(f"🟢 [DEBUG ConversationalAI] ✅ ALL INFO COLLECTED! Returning start_training response")
                return {
                    "message": f"✅ Perfect! I've selected '{target_column}' as your target column.\n\n🎯 **Configuration Complete:**\n- Target Column: {target_column}\n- Model Type: {extracted_info.get('model_type', 'model')}\n- Task Type: {extracted_info.get('task_type', 'classification')}\n\n🚀 **Starting training now!** I'll preprocess your data and train the model. This may take a few moments...",
                    "questions": [],
                    "next_action": "start_training",
                    "extracted_info": extracted_info,
                    "conversation_stage": "ready_to_train",
                    "confidence": "high"
                }
            else:
                print(f"🟡 [DEBUG ConversationalAI] ⚠️ Missing info - cannot start training yet")
                print(f"  - Missing: task_type={not extracted_info.get('task_type')}, model_type={not extracted_info.get('model_type')}, target_column={not extracted_info.get('target_column')}")
        
        # Build enhanced history with clear question-answer format
        enhanced_history = conversation_history.copy()
        # Add the question that was asked (if available in history)
        question_text = f"Question about {question_id}"  # Default
        # Try to find the actual question from recent history
        for msg in reversed(conversation_history[-10:]):
            if msg.get("role") == "assistant" and "?" in msg.get("content", ""):
                question_text = f"Q: {msg.get('content', '')[:100]}"
                break
        
        # Add clear question-answer format
        enhanced_history.append({
            "role": "assistant", 
            "content": question_text
        })
        enhanced_history.append({
            "role": "user", 
            "content": f"A: {answer}"
        })
        
        # Extract information from the answer based on question_id
        answer_lower = answer.lower()
        
        # Map question IDs to fields and extract accordingly
        if "task_type" in question_id.lower():
            if "classification" in answer_lower or "categor" in answer_lower:
                extracted_info["task_type"] = "classification"
            elif "regression" in answer_lower or "predict" in answer_lower and ("value" in answer_lower or "number" in answer_lower):
                extracted_info["task_type"] = "regression"
        
        elif "model" in question_id.lower():
            if "xgboost" in answer_lower or "xgb" in answer_lower:
                extracted_info["model_type"] = "xgboost"
            elif "random" in answer_lower or "forest" in answer_lower:
                extracted_info["model_type"] = "random_forest"
            elif "logistic" in answer_lower:
                extracted_info["model_type"] = "logistic_regression"
            elif "linear" in answer_lower:
                extracted_info["model_type"] = "linear_regression"
            elif "gradient" in answer_lower:
                extracted_info["model_type"] = "gradient_boosting"
            elif "decision" in answer_lower or "tree" in answer_lower:
                extracted_info["model_type"] = "decision_tree"
        
        # Determine next action based on what we have
        has_task_type = bool(extracted_info.get("task_type"))
        has_model_type = bool(extracted_info.get("model_type"))
        has_target_column = bool(extracted_info.get("target_column"))
        has_project_name = bool(extracted_info.get("project_name"))
        dataset_analyzed = extracted_info.get("dataset_analyzed", False)
        
        # Check what's missing and proceed accordingly
        questions = []
        next_action = "continue"
        message = ""
        
        # If we have target column, task type, and model type - ready to train
        if has_target_column and has_task_type and has_model_type:
            next_action = "start_training"
            message = f"✅ Perfect! All information collected!\n\n🎯 Configuration:\n- Target: {extracted_info.get('target_column')}\n- Model: {extracted_info.get('model_type')}\n- Task: {extracted_info.get('task_type')}\n\n🚀 Starting training now..."
            return {
                "message": message,
                "questions": [],
                "next_action": "start_training",
                "extracted_info": extracted_info,
                "conversation_stage": "ready_to_train",
                "confidence": "high"
            }
        
        # If we have task and model but no project name - create project
        if has_task_type and has_model_type and not has_project_name:
            # Generate project name from description
            if extracted_info.get("description"):
                desc = extracted_info["description"][:50]
                extracted_info["project_name"] = f"{desc.title()} ML Project"
            else:
                extracted_info["project_name"] = f"{extracted_info.get('task_type', 'ML').title()} Project"
        
        # If we have task and model - ready to create project (if not already created)
        if has_task_type and has_model_type and not extracted_info.get("project_created"):
            next_action = "create_project"
            message = f"Great! I have everything I need to create your project.\n\n📋 Summary:\n- Task Type: {extracted_info.get('task_type')}\n- Model: {extracted_info.get('model_type')}\n- Project: {extracted_info.get('project_name', 'New ML Project')}\n\nCreating your project now..."
            return {
                "message": message,
                "questions": [],
                "next_action": "create_project",
                "extracted_info": extracted_info,
                "conversation_stage": "ready_to_create",
                "confidence": "high"
            }
        
        # If project is created but dataset not uploaded - wait for dataset
        if extracted_info.get("project_created") and not dataset_analyzed:
            next_action = "wait_dataset"
            message = "✅ Project created! Please upload your dataset so I can analyze it and ask about the target column."
            return {
                "message": message,
                "questions": [],
                "next_action": "wait_dataset",
                "extracted_info": extracted_info,
                "conversation_stage": "wait_dataset",
                "confidence": "high"
            }
        
        # If dataset is analyzed but no target column - ask about target
        if dataset_analyzed and not has_target_column:
            # This should have been handled in analyze_dataset_and_ask_questions
            # But if we're here, ask again
            next_action = "ask_question"
            message = "I've analyzed your dataset. Which column would you like to predict?"
            return {
                "message": message,
                "questions": [{
                    "id": "q_target_column",
                    "question": "Which column is your target variable?",
                    "options": extracted_info.get("available_columns", []),
                    "field": "target_column"
                }],
                "next_action": "ask_question",
                "extracted_info": extracted_info,
                "conversation_stage": "selecting_target"
            }
        
        # Otherwise, ask about missing information
        if not has_task_type:
            questions.append({
                "id": "q_task_type",
                "question": "Is your project focused on predicting a continuous value or classifying something?",
                "options": [
                    "Predicting a continuous value (regression)",
                    "Classifying something into categories (classification)"
                ],
                "field": "task_type"
            })
            next_action = "ask_question"
            message = "Let me ask you a question to better understand your project."
        
        elif not has_model_type:
            # Ask about model type based on task type
            if extracted_info.get("task_type") == "regression":
                questions.append({
                    "id": "q_model_type",
                    "question": "Which model would you like to use for regression?",
                    "options": [
                        "XGBoost (high accuracy, handles complex patterns)",
                        "Random Forest (good general purpose)",
                        "Linear Regression (simple, interpretable)"
                    ],
                    "field": "model_type"
                })
            else:
                questions.append({
                    "id": "q_model_type",
                    "question": "Which model would you like to use for classification?",
                    "options": [
                        "XGBoost (high accuracy, handles complex patterns)",
                        "Random Forest (good general purpose)",
                        "Logistic Regression (simple, interpretable)"
                    ],
                    "field": "model_type"
                })
            next_action = "ask_question"
            message = "Which model would you prefer?"
        
        return {
            "message": message or f"Got it! Your answer: {answer}",
            "questions": questions,
            "next_action": next_action,
            "extracted_info": extracted_info,
            "conversation_stage": "clarifying_details" if questions else "ready_to_create",
            "confidence": "high" if not questions else "medium"
        }
    
    def _fallback_process_answer(self, question_id: str, answer: str, conversation_history: List[Dict]) -> Dict:
        """Fallback answer processing without LLM"""
        answer_lower = answer.lower()
        
        # Extract information from answer
        extracted_info = {}
        
        # Check for task_type indicators
        if "classification" in answer_lower or "categor" in answer_lower or "class" in answer_lower:
            extracted_info["task_type"] = "classification"
        elif "regression" in answer_lower or "number" in answer_lower or "value" in answer_lower or "price" in answer_lower:
            extracted_info["task_type"] = "regression"
        
        # Check for model_type indicators
        if "xgboost" in answer_lower or "xgb" in answer_lower:
            extracted_info["model_type"] = "xgboost"
        elif "logistic" in answer_lower:
            extracted_info["model_type"] = "logistic_regression"
        elif "random forest" in answer_lower:
            extracted_info["model_type"] = "random_forest"
        elif "gradient" in answer_lower:
            extracted_info["model_type"] = "gradient_boosting"
        elif "decision tree" in answer_lower:
            extracted_info["model_type"] = "decision_tree"
        elif "linear" in answer_lower:
            extracted_info["model_type"] = "linear_regression"
        
        # Determine next question or action
        questions = []
        next_action = "continue"
        
        if not extracted_info.get("task_type"):
            questions.append({
                "id": "q_task_type",
                "question": "What type of machine learning task are you working on?",
                "options": [
                    "Classification (predicting categories/classes like spam/not spam)",
                    "Regression (predicting numerical values like price or amount)"
                ],
                "field": "task_type"
            })
        
        if extracted_info.get("task_type") and not extracted_info.get("model_type"):
            # Suggest model based on task
            if extracted_info["task_type"] == "classification":
                questions.append({
                    "id": "q_model_type",
                    "question": "Which model would you like to use?",
                    "options": [
                        "Random Forest (good general purpose)",
                        "XGBoost (high accuracy, handles complex patterns)",
                        "Logistic Regression (simple, interpretable)"
                    ],
                    "field": "model_type"
                })
            else:  # regression
                questions.append({
                    "id": "q_model_type",
                    "question": "Which model would you like to use?",
                    "options": [
                        "Random Forest (good general purpose)",
                        "XGBoost (high accuracy, handles complex patterns)",
                        "Linear Regression (simple, interpretable)"
                    ],
                    "field": "model_type"
                })
        
        if not questions and extracted_info.get("task_type") and extracted_info.get("model_type"):
            next_action = "create_project"
        
        message = "Got it! " if extracted_info else "I understand. "
        if next_action == "create_project":
            message += "I have enough information to create your project. Should I proceed?"
        elif questions:
            message += "Let me ask you a few more questions to set everything up correctly."
        
        return {
            "message": message,
            "questions": questions,
            "next_action": next_action,
            "extracted_info": extracted_info,
            "confidence": "medium" if extracted_info else "low"
        }
    
    async def analyze_dataset_and_ask_questions(
        self, 
        dataset_id: str = None,
        dataset_doc: Dict = None,
        dataset_path: str = None,  # Kept for backward compatibility
        dataset_metadata: Dict = None,
        conversation_history: List[Dict] = None,
        extracted_info: Dict = None
    ) -> Dict:
        """
        Analyze uploaded dataset and ask intelligent questions based on actual data structure
        
        Args:
            dataset_id: Dataset ID (for GridFS access if needed)
            dataset_doc: Full dataset document from database
            dataset_path: Path to the dataset file (legacy, for backward compatibility)
            dataset_metadata: Dataset metadata from database (columns, types, quality report)
            conversation_history: Previous conversation messages
            extracted_info: Already extracted project information
        
        Returns:
            Dict with AI response, questions, and updated extracted_info
        """
        # Ensure we have required parameters
        if not dataset_metadata:
            dataset_metadata = {}
        if not conversation_history:
            conversation_history = []
        if not extracted_info:
            extracted_info = {}
        
        if not self.groq_client:
            return self._fallback_dataset_analysis(dataset_metadata, extracted_info)
        
        # Try to read dataset for detailed analysis (optional - metadata may be sufficient)
        df = None
        try:
            # Try to load dataset if we have dataset_id and dataset_doc
            if dataset_id and dataset_doc:
                from app.utils.dataset_loader import load_dataset_from_storage
                df = await load_dataset_from_storage(dataset_doc)
                df = df.head(1000)  # Read first 1000 rows for analysis
            elif dataset_path:
                # Fallback to file path (backward compatibility)
                import os
                if not os.path.isabs(dataset_path):
                    backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
                    dataset_path = os.path.join(backend_dir, dataset_path.lstrip('./'))
                
                if dataset_path.endswith('.csv'):
                    df = pd.read_csv(dataset_path, nrows=1000)
                else:
                    df = pd.read_excel(dataset_path, nrows=1000)
        except Exception as e:
            # Using metadata only - this is fine, metadata should have all needed info
            print(f"Could not load dataset file for detailed analysis: {e}. Using metadata only.")
            df = None  # Continue with metadata only
        
        # Analyze dataset structure
        # Use actual DataFrame if available, otherwise use metadata
        if df is not None:
            processor = DataProcessor()
            quality_report = processor.generate_data_quality_report(df)
            column_names = df.columns.tolist()
            numeric_columns = df.select_dtypes(include=['int64', 'float64']).columns.tolist()
            categorical_columns = df.select_dtypes(include=['object', 'category']).columns.tolist()
        else:
            # Use metadata instead
            quality_report = dataset_metadata.get("data_quality_report", {})
            column_names = dataset_metadata.get("column_names", [])
            column_types = dataset_metadata.get("column_types", {})
            # Determine numeric and categorical from column types
            numeric_columns = [col for col, dtype in column_types.items() 
                             if 'int' in str(dtype) or 'float' in str(dtype)]
            categorical_columns = [col for col, dtype in column_types.items() 
                                 if 'object' in str(dtype) or 'category' in str(dtype) or col not in numeric_columns]
        
        # Detect potential target columns (common patterns)
        potential_targets = []
        for col in column_names:
            col_lower = col.lower()
            if any(keyword in col_lower for keyword in ['price', 'target', 'label', 'class', 'output', 'y', 'dependent']):
                potential_targets.append(col)
        
        # Build dataset context for AI
        total_rows = len(df) if df is not None else dataset_metadata.get("rows", 0)
        dataset_summary = f"""
DATASET ANALYSIS:
- Total Rows: {total_rows:,}
- Total Columns: {len(column_names)}
- Numeric Columns: {len(numeric_columns)} ({', '.join(numeric_columns[:5])}{'...' if len(numeric_columns) > 5 else ''})
- Categorical Columns: {len(categorical_columns)} ({', '.join(categorical_columns[:3])}{'...' if len(categorical_columns) > 3 else ''})
- All Column Names: {', '.join(column_names)}
- Potential Target Columns: {', '.join(potential_targets) if potential_targets else 'None detected'}
- Missing Values: {len(quality_report.get('missing_values', {}))} columns have missing data
"""
        
        # Build system prompt for dataset-informed questions
        system_prompt = """You are an intelligent AI assistant for ModelForge AI, an ML platform.
Your job is to analyze the uploaded dataset and ask intelligent, data-informed questions to complete project setup.

WORKFLOW AFTER DATASET UPLOAD:
1. ANALYZE DATASET: Understand columns, types, structure
2. ASK TARGET COLUMN: Ask which column is the target (prediction goal)
3. VALIDATE TASK TYPE: Confirm task type matches target column data type
4. SUGGEST PREPROCESSING: Mention any data quality issues found
5. READY TO TRAIN: Once target column is selected, prepare for training

AVAILABLE TASK TYPES: classification, regression
AVAILABLE MODELS: random_forest, logistic_regression, xgboost, gradient_boosting, decision_tree, linear_regression

CONVERSATION GUIDELINES:
- Be friendly, helpful, and conversational
- Use ACTUAL column names from the dataset in your questions
- Ask ONE question at a time with clear multiple choice options
- If you detect a likely target column (like "price", "target", "label"), suggest it
- Validate that the selected target column matches the task type (regression for numeric, classification for categorical)
- Mention data quality issues if found (missing values, outliers, etc.)
- Progress naturally toward training

Format your response as JSON:
{
    "message": "Your conversational response referencing actual column names and dataset insights",
    "questions": [
        {
            "id": "q_target_column",
            "question": "Clear question using actual column names from dataset",
            "options": ["Option 1 (actual column name)", "Option 2", "Option 3"],
            "field": "target_column"
        }
    ],
    "next_action": "ask_question|ready_to_train|start_training|wait_dataset",
    "extracted_info": {
        "task_type": "classification|regression|null",
        "model_type": "random_forest|logistic_regression|xgboost|gradient_boosting|decision_tree|linear_regression|null",
        "project_name": "descriptive name|null",
        "target_column": "column name|null",
        "dataset_analyzed": true,
        "confidence": "high|medium|low"
    },
    "conversation_stage": "analyzing_dataset|selecting_target|validating_task|ready_to_train",
    "dataset_insights": {
        "potential_targets": ["col1", "col2"],
        "data_quality_issues": ["missing values in col X"],
        "recommendations": ["suggest model based on data"]
    }
}"""
        
        # Build user prompt with dataset context
        user_prompt = f"""{dataset_summary}

CURRENT PROJECT INFO:
- Task Type: {extracted_info.get('task_type', 'Not determined yet')}
- Model Type: {extracted_info.get('model_type', 'Not determined yet')}
- Project Name: {extracted_info.get('project_name', 'Not determined yet')}

CONVERSATION HISTORY:
{self._format_conversation_history(conversation_history[-5:])}

TASK:
1. Analyze the dataset structure (columns, types, potential targets)
2. Ask the user which column they want to predict (TARGET COLUMN)
3. Use ACTUAL column names in your question options
4. Validate that the target column data type matches the task type
5. If task_type is regression, suggest numeric target columns
6. If task_type is classification, suggest categorical target columns
7. Mention any data quality issues found (missing values, outliers)
8. Be conversational and helpful - reference specific columns by name

EXTRACTION PRIORITY:
1. target_column (MOST IMPORTANT NOW - use actual column names from dataset)
2. Validate task_type matches target column type
3. Confirm model_type is appropriate for the task and data size

IMPORTANT: Once target_column is selected and we have task_type + model_type, set next_action to "start_training" to automatically begin training.

Ask your question NOW using the actual column names from the dataset."""
        
        try:
            import asyncio
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.groq_client.chat.completions.create(
                    model=settings.GROQ_MODEL,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.7,
                    max_tokens=1500,
                    response_format={"type": "json_object"}
                )
            )
            
            result = json.loads(response.choices[0].message.content)
            
            # Merge extracted info
            if "extracted_info" in result:
                result["extracted_info"].update(extracted_info)
                result["extracted_info"]["dataset_analyzed"] = True
            else:
                result["extracted_info"] = {**extracted_info, "dataset_analyzed": True}
            
            # Ensure questions have properly formatted options (as array, not concatenated string)
            if "questions" in result and result["questions"]:
                for q in result["questions"]:
                    if "options" in q:
                        # If options is a string, try to split it
                        if isinstance(q["options"], str):
                            # Try to split by common separators or split every N characters
                            options_str = q["options"]
                            # If it looks like concatenated column names, try to split them
                            if len(options_str) > 20 and not ' ' in options_str:
                                # Might be concatenated - try to split at common patterns
                                import re
                                # Look for camelCase or snake_case boundaries
                                options = re.findall(r'[a-z_]+', options_str, re.I)
                                if not options:
                                    # Fallback: use column names from dataset
                                    options = column_names[:5]
                                q["options"] = options
                            else:
                                q["options"] = [options_str]
                        # Ensure all options are strings and not empty
                        elif isinstance(q["options"], list):
                            q["options"] = [str(opt).strip() for opt in q["options"] if opt and str(opt).strip()]
            
            # Validate response
            result = self._validate_response(result)
            
            # Add dataset insights
            result["dataset_insights"] = {
                "total_rows": total_rows,
                "total_columns": len(column_names),
                "numeric_columns": numeric_columns,
                "categorical_columns": categorical_columns,
                "potential_targets": potential_targets,
                "available_columns": column_names,  # Add all columns for reference
                "data_quality": {
                    "missing_values": quality_report.get('missing_values', {}),
                    "outliers": quality_report.get('outliers', {})
                }
            }
            
            # Store available columns in extracted_info for later use
            result["extracted_info"]["available_columns"] = column_names
            
            print(f"🔵 [DEBUG ConversationalAI] Dataset analysis complete. Returning {len(result.get('questions', []))} questions")
            
            return result
        
        except Exception as e:
            print(f"Dataset analysis error: {e}")
            import traceback
            traceback.print_exc()
            return self._fallback_dataset_analysis(dataset_metadata, extracted_info)
    
    def _fallback_dataset_analysis(self, dataset_metadata: Dict, extracted_info: Dict) -> Dict:
        """Fallback dataset analysis without LLM"""
        column_names = dataset_metadata.get('column_names', [])
        numeric_columns = [col for col, dtype in dataset_metadata.get('column_types', {}).items() 
                          if 'int' in dtype or 'float' in dtype]
        
        # Find potential target columns
        potential_targets = [col for col in column_names 
                           if any(kw in col.lower() for kw in ['price', 'target', 'label', 'class'])]
        
        task_type = extracted_info.get('task_type', 'regression')
        
        # Ask about target column
        if task_type == 'regression':
            target_options = numeric_columns[:5] if numeric_columns else column_names[:5]
            question_text = f"Which column contains the values you want to predict? (I see {len(column_names)} columns in your dataset)"
        else:
            target_options = column_names[:5]
            question_text = f"Which column contains the categories you want to classify? (I see {len(column_names)} columns in your dataset)"
        
        questions = [{
            "id": "q_target_column",
            "question": question_text,
            "options": target_options,
            "field": "target_column"
        }]
        
        return {
            "message": f"Great! I've analyzed your dataset with {len(column_names)} columns and {dataset_metadata.get('rows', 0):,} rows. Now I need to know which column you want to predict.",
            "questions": questions,
            "next_action": "ask_question",
            "extracted_info": {**extracted_info, "dataset_analyzed": True},
            "conversation_stage": "selecting_target",
            "dataset_insights": {
                "total_rows": dataset_metadata.get('rows', 0),
                "total_columns": len(column_names),
                "potential_targets": potential_targets
            }
        }
    
    def _format_conversation_history(self, history: List[Dict]) -> str:
        """Format conversation history for AI context"""
        formatted = ""
        for msg in history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            formatted += f"{role.capitalize()}: {content}\n"
        return formatted

