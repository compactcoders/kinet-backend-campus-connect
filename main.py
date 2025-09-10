# main.py
from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from model.question_generator import extract_text_from_pdf, generate_question_answer, generate_distractors
from model.schedule_extractor import extract_schedule_from_pdf
from model.leaderboard_manager import LeaderboardManager
from auth_routes import router as auth_router
from model.ImageGen import generate_image
import nltk, random, os, datetime
from typing import List, Dict
from pymongo import MongoClient
from bson import ObjectId

nltk.download('punkt')

# ------------------- APP SETUP -------------------
app = FastAPI()
app.include_router(auth_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)

# ------------------- MONGO SETUP -------------------
client = MongoClient("mongodb+srv://kinet:kinet_123@cluster0.kionevp.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0")
db = client["groupchat"]
groups_col = db["groups"]
messages_col = db["messages"]

# ------------------- QUIZ GENERATOR -------------------
@app.post("/generate-quiz/")
async def generate_quiz(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        temp_path = f"temp_{file.filename}"
        with open(temp_path, "wb") as f:
            f.write(contents)

        full_text = extract_text_from_pdf(temp_path)
        if not full_text:
            raise HTTPException(status_code=400, detail="Could not extract text from PDF.")

        sentences = [s.strip() for s in full_text.split('.') if len(s.strip()) > 20]

        quiz = []
        for sent in sentences[:5]:
            question, answer = generate_question_answer(sent)
            options = generate_distractors(answer)
            options.append(answer)
            random.shuffle(options)
            quiz.append({
                "question": question,
                "answer": answer,
                "options": options
            })

        return {"quiz": quiz}
    
    except Exception as e:
        print("Quiz generation error:", e)
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")


# ------------------- SCHEDULE EXTRACTOR -------------------
@app.post("/generate-schedule/")
async def generate_schedule(file: UploadFile = File(...)):
    contents = await file.read()
    temp_path = f"temp_schedule_{file.filename}"
    with open(temp_path, "wb") as f:
        f.write(contents)

    schedule_items = extract_schedule_from_pdf(temp_path)
    return {"schedule": schedule_items}


# ------------------- GROUP CHAT -------------------
class ConnectionManager:
    def __init__(self):
        self.active: Dict[str, List[WebSocket]] = {}

    async def connect(self, group_id: str, ws: WebSocket):
        await ws.accept()
        self.active.setdefault(group_id, []).append(ws)

    def disconnect(self, group_id: str, ws: WebSocket):
        if group_id in self.active:
            self.active[group_id].remove(ws)

    async def broadcast(self, group_id: str, msg: dict):
        for ws in self.active.get(group_id, []):
            await ws.send_json(msg)

manager = ConnectionManager()

@app.post("/create-group/")
async def create_group(name: str, admin_email: str):
    if groups_col.find_one({"name": name}):
        raise HTTPException(status_code=400, detail="Group exists")
    gid = groups_col.insert_one({
        "name": name,
        "admin": admin_email,
        "members": [admin_email],
        "pending": []
    }).inserted_id
    return {"group_id": str(gid)}

@app.post("/request-to-join/")
async def request_to_join(group_id: str, user_email: str):
    group = groups_col.find_one({"_id": ObjectId(group_id)})
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    if user_email in group["members"] or user_email in group["pending"]:
        raise HTTPException(status_code=400, detail="Already member / requested")
    groups_col.update_one({"_id": ObjectId(group_id)}, {"$push": {"pending": user_email}})
    return {"message": "Requested"}

@app.post("/approve-request/")
async def approve_request(group_id: str, user_email: str, admin_email: str):
    group = groups_col.find_one({"_id": ObjectId(group_id)})
    if not group or group["admin"] != admin_email:
        raise HTTPException(status_code=403, detail="Not authorized")
    groups_col.update_one(
        {"_id": ObjectId(group_id)},
        {"$pull": {"pending": user_email}, "$push": {"members": user_email}}
    )
    return {"message": "Approved"}

@app.get("/my-groups/")
async def my_groups(user_email: str):
    ret = groups_col.find({"members": user_email})
    return [{"id": str(g["_id"]), "name": g["name"]} for g in ret]

@app.websocket("/ws/{group_id}/{user_email}")
async def ws_chat(websocket: WebSocket, group_id: str, user_email: str):
    await manager.connect(group_id, websocket)
    for msg in messages_col.find({"group_id": group_id}):
        await websocket.send_json(msg)
    try:
        while True:
            data = await websocket.receive_json()
            data.update({
                "group_id": group_id,
                "sender": user_email,
                "timestamp": datetime.datetime.utcnow().isoformat()
            })
            messages_col.insert_one(data)
            await manager.broadcast(group_id, data)
    except WebSocketDisconnect:
        manager.disconnect(group_id, websocket)


# ------------------- LEADERBOARD -------------------
leaderboard = LeaderboardManager()

@app.post("/submit-score/")
async def submit_score(user: str, score: int):
    leaderboard.update_score(user, score)
    return {"message": "Score submitted"}

@app.get("/leaderboard/")
def get_leaderboard():
    top = leaderboard.get_top_n()
    return {"leaderboard": [{"user": u, "score": s} for u, s in top]}

@app.get("/entries/")
def get_entries():
    ent = leaderboard.get_all_entries()
    return {"entries": [{"user": u, "score": s} for u, s in ent]}


# ------------------- IMAGE GENERATION -------------------
@app.post("/generate-image/")
async def generate_image_api(data: dict = Body(...)):
    try:
        prompt = data.get("prompt", "")
        if not prompt:
            raise HTTPException(status_code=400, detail="Prompt is required")

        image_url = generate_image(prompt)  # Returns path like /generated_images/xyz.png
        return {"image_url": image_url}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image generation failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn, os
    port = int(os.environ.get("PORT", 8080))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
