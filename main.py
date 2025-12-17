import time
import json
import os
from fastapi import FastAPI, Depends, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session
from google import genai 
from database import engine, Base, get_db
from models import ModerationTask

# Create DB Tables
Base.metadata.create_all(bind=engine)

# Initialize Gemini Client
try:
    ai_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
except Exception as e:
    print(f"Warning: AI Client failed to initialize. Check API Key. {e}")
    ai_client = None
ai_model = os.getenv("GEMINI_MODEL", "models/gemini-flash-latest")

app = FastAPI(title="Sentinel Lite")

# Background Task to run AI Analysis
def run_ai_analysis(task_id: int):
    db = next(get_db())
    task = db.query(ModerationTask).filter(ModerationTask.id == task_id).first()
    
    if not task:
        return

    try:
        prompt = f"""
        Act as a Content Safety API. Analyze the text below.
        Return ONLY a JSON object with these keys: 
        - "safe" (boolean)
        - "category" (string: "harassment", "hate_speech", "sexual", or "clean")
        - "confidence" (float 0.0 to 1.0)
        
        Text: "{task.text_content}"
        """
        
        if ai_client:
            response = ai_client.models.generate_content(
                model=ai_model,
                contents=prompt
            )
            
            # Clean and Parse JSON
            clean_json = response.text.replace("```json", "").replace("```", "").strip()
            data = json.loads(clean_json)
            
            task.ai_response = data
            task.status = "COMPLETED"
        else:
            task.status = "FAILED"
            task.ai_response = {"error": "AI Client not initialized"}
        
    except Exception as e:
        task.status = "FAILED"
        task.ai_response = {"error": str(e)}
        
    finally:
        db.commit()
        db.close()

# API Endpoints

@app.post("/analyze")
def analyze_text(
    text: str, 
    background_tasks: BackgroundTasks, 
    db: Session = Depends(get_db)
):
    # Create Task
    new_task = ModerationTask(text_content=text)
    db.add(new_task)
    db.commit()
    db.refresh(new_task)

    # Trigger Background Task
    background_tasks.add_task(run_ai_analysis, new_task.id)

    return {
        "task_id": new_task.id, 
        "status": "queued", 
        "message": "Analysis started in background."
    }

@app.get("/status/{task_id}")
def check_status(task_id: int, db: Session = Depends(get_db)):
    task = db.query(ModerationTask).filter(ModerationTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return {
        "id": task.id,
        "text": task.text_content,
        "status": task.status,
        "result": task.ai_response
    }