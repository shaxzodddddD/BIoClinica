import os
import json
import uuid
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room
import google.generativeai as genai

app = Flask(__name__, static_folder='.', static_url_path='')
app.config['SECRET_KEY'] = 'bioempiria_secret_key_2024'
CORS(app, origins='*')
socketio = SocketIO(app, cors_allowed_origins='*', async_mode='threading')

# Gemini API kaliti - Render da Environment variable sifatida qo'shishingiz kerak
API_KEY = os.environ.get("GEMINI_API_KEY", "AIzaSyD2qIh_6F3s3cRz3wUy5xXv2l7n4mK1pQ9")
genai.configure(api_key=API_KEY)

generation_config = {
    "temperature": 0.9,
    "top_p": 0.95,
    "top_k": 40,
    "max_output_tokens": 8192,
}

safety_settings = [
    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
]

model = genai.GenerativeModel(
    model_name="gemini-2.0-flash-exp",
    generation_config=generation_config,
    safety_settings=safety_settings,
)

chat_sessions = {}

@app.route('/')
def serve_index():
    return send_from_directory('.', 'index.html')

@app.route('/api/v2/health', methods=['GET'])
def health_check():
    try:
        test_response = model.generate_content("Salom")
        if test_response and test_response.text:
            return jsonify({"status": "ok", "gemini": "online", "timestamp": datetime.now().isoformat()}), 200
        return jsonify({"status": "degraded", "gemini": "offline"}), 200
    except Exception as e:
        return jsonify({"status": "error", "gemini": "offline", "error": str(e)}), 500

@app.route('/api/v2/chat', methods=['POST'])
def chat():
    try:
        data = request.get_json()
        if not data or 'message' not in data:
            return jsonify({"error": "Xabar topilmadi"}), 400

        user_message = data['message']
        username = data.get('username', 'Anonim')
        session_id = data.get('session_id', str(uuid.uuid4()))

        if session_id not in chat_sessions:
            chat_sessions[session_id] = model.start_chat(history=[])

        chat = chat_sessions[session_id]

        medical_keywords = [
            'og\'riq', 'tish', 'bosh', 'qorin', 'yurak', 'allergiya', 'qon bosimi',
            'dori', 'dorixon', 'shifokor', 'konsultatsiya', 'sog\'lik', 'salomatlik',
            'temperatura', 'harorat', 'qusish', 'ko\'ngil aynishi', 'bosh aylanishi',
            'gripp', 'shamollash', 'yo\'tal', 'burun', 'tomoq', 'og\'riq qoldiruvchi',
            'antibiotik', 'vitamin', 'immunitet', 'kasallik', 'simptom', 'tashxis'
        ]
        is_medical = any(kw in user_message.lower() for kw in medical_keywords)

        if is_medical:
            system_prompt = f"""
            Siz BioEmpiriaV13 platformasining tibbiy yordamchi AIsiz, Dr. Limerence.
            Foydalanuvchi: {username}
            Xabar: {user_message}
            Iltimos, ilmiy asoslangan va tushunarli javob bering. O'zbek tilida.
            Agar jiddiy bo'lsa, shifokorga murojaat qilishni tavsiya eting.
            Javobingizni 5-6 jumla bilan cheklang.
            """
        else:
            system_prompt = f"""
            Siz BioEmpiriaV13 platformasining aqlli yordamchisisiz.
            Foydalanuvchi: {username}
            Xabar: {user_message}
            Xushmuomalalik bilan, qisqa va qiziqarli javob bering. O'zbek tilida.
            """

        response = chat.send_message(system_prompt)
        ai_response = response.text

        socketio.emit('new_message', {
            'username': username,
            'message': user_message,
            'response': ai_response,
            'timestamp': datetime.now().isoformat()
        }, room='chat_room')

        return jsonify({
            "response": ai_response,
            "username": username,
            "session_id": session_id,
            "timestamp": datetime.now().isoformat()
        }), 200

    except Exception as e:
        print(f"Xatolik: {e}")
        return jsonify({
            "error": "Serverda xatolik",
            "response": "Kechirasiz, hozircha javob bera olmayapman."
        }), 500

@app.route('/api/v2/tokens', methods=['GET'])
def get_tokens():
    tokens = [
        {"name": "🟢 Green", "price": 0.50, "change": "+12.5%"},
        {"name": "🔵 Blue", "price": 1.20, "change": "+8.3%"},
        {"name": "🟡 Gold", "price": 2.80, "change": "+15.2%"},
        {"name": "🔴 Red", "price": 0.90, "change": "-3.1%"},
        {"name": "🟣 Purple", "price": 3.40, "change": "+22.1%"},
        {"name": "🟠 Orange", "price": 1.80, "change": "+6.7%"},
        {"name": "⚪ Silver", "price": 0.70, "change": "-1.2%"},
        {"name": "💎 Diamond", "price": 5.20, "change": "+18.9%"},
        {"name": "🌟 Star", "price": 4.10, "change": "+25.4%"},
        {"name": "🌙 Moon", "price": 2.30, "change": "+9.8%"}
    ]
    return jsonify({"tokens": tokens}), 200

@app.route('/api/v2/tournaments', methods=['GET'])
def get_tournaments():
    tournaments = [
        {"id": 1, "name": "🏆 Bio Cup", "prize": "500 USD", "players": 128, "status": "Active"},
        {"id": 2, "name": "🥇 DNA Masters", "prize": "1000 EUR", "players": 256, "status": "Active"},
        {"id": 3, "name": "🏅 Genome War", "prize": "250 USD", "players": 64, "status": "Upcoming"},
        {"id": 4, "name": "🎯 Lab Challenge", "prize": "750 EUR", "players": 192, "status": "Active"}
    ]
    return jsonify({"tournaments": tournaments}), 200

@app.route('/api/v2/doctors', methods=['GET'])
def get_doctors():
    doctors = [
        {"id": 1, "name": "Dr. Alimov", "specialty": "Terapevt", "experience": "10 yil", "rating": 4.8, "price": 50, "currency": "USD", "avatar": "👨‍⚕️", "available": True},
        {"id": 2, "name": "Dr. Karimova", "specialty": "Kardiolog", "experience": "8 yil", "rating": 4.9, "price": 75, "currency": "USD", "avatar": "👩‍⚕️", "available": True},
        {"id": 3, "name": "Dr. Rahimov", "specialty": "Nevrolog", "experience": "12 yil", "rating": 4.7, "price": 60, "currency": "EUR", "avatar": "👨‍⚕️", "available": False},
        {"id": 4, "name": "Dr. Saidova", "specialty": "Pediatr", "experience": "6 yil", "rating": 4.6, "price": 45, "currency": "USD", "avatar": "👩‍⚕️", "available": True},
        {"id": 5, "name": "Dr. Tursunov", "specialty": "Oftalmolog", "experience": "9 yil", "rating": 4.8, "price": 55, "currency": "EUR", "avatar": "👨‍⚕️", "available": True}
    ]
    return jsonify({"doctors": doctors}), 200

@app.route('/api/v2/medicines', methods=['GET'])
def get_medicines():
    medicines = {
        "bosh_ogrigi": [
            {"name": "Paracetamol", "dosage": "500mg", "times": "3x kun", "price": 15, "currency": "USD", "icon": "💊"},
            {"name": "Ibuprofen", "dosage": "400mg", "times": "2x kun", "price": 25, "currency": "USD", "icon": "💊"}
        ],
        "tish_ogrigi": [
            {"name": "Ketorol", "dosage": "10mg", "times": "2x kun", "price": 20, "currency": "EUR", "icon": "💊"},
            {"name": "Nimesulid", "dosage": "100mg", "times": "2x kun", "price": 18, "currency": "USD", "icon": "💊"}
        ],
        "qorin_ogrigi": [
            {"name": "No-shpa", "dosage": "40mg", "times": "2x kun", "price": 22, "currency": "EUR", "icon": "💊"},
            {"name": "Omez", "dosage": "20mg", "times": "1x kun", "price": 28, "currency": "USD", "icon": "💊"}
        ],
        "yurak": [
            {"name": "Aspirin Cardio", "dosage": "100mg", "times": "1x kun", "price": 30, "currency": "USD", "icon": "💊"},
            {"name": "Captopril", "dosage": "25mg", "times": "2x kun", "price": 25, "currency": "USD", "icon": "💊"}
        ],
        "allergiya": [
            {"name": "Cetirizine", "dosage": "10mg", "times": "1x kun", "price": 15, "currency": "USD", "icon": "💊"},
            {"name": "Suprastin", "dosage": "25mg", "times": "2x kun", "price": 18, "currency": "USD", "icon": "💊"}
        ]
    }
    return jsonify({"medicines": medicines}), 200

@app.route('/api/v2/subscriptions', methods=['GET'])
def get_subscriptions():
    subs = [
        {"id": "basic", "name": "🌱 Basic", "price": 29, "currency": "USD", "features": ["Cheklangan konsultatsiya", "5 ta dori", "24/7 yordam"]},
        {"id": "pro", "name": "💪 Pro", "price": 59, "currency": "EUR", "features": ["Cheksiz konsultatsiya", "10 ta dori", "AI chat", "Shaxsiy shifokor"]},
        {"id": "premium", "name": "👑 Premium", "price": 99, "currency": "USD", "features": ["Cheksiz konsultatsiya", "Cheksiz dori", "AI chat", "Tez yetkazib berish"]}
    ]
    return jsonify({"subscriptions": subs}), 200

@app.route('/api/v2/achievements', methods=['GET'])
def get_achievements():
    achievements = [
        {"id": 1, "name": "Birinchi qadam", "desc": "Tizimga kirish", "icon": "👣", "points": 10},
        {"id": 2, "name": "AI chat", "desc": "AI bilan 10 ta suhbat", "icon": "💬", "points": 20},
        {"id": 3, "name": "Shifokor", "desc": "Shifokorga yozilish", "icon": "👨‍⚕️", "points": 15},
        {"id": 4, "name": "Sog'lik", "desc": "5 ta sog'lik yozuvi", "icon": "❤️", "points": 25},
        {"id": 5, "name": "Xaridor", "desc": "Dori sotib olish", "icon": "🛒", "points": 10},
        {"id": 6, "name": "Obunachi", "desc": "Obuna bo'lish", "icon": "👑", "points": 30},
        {"id": 7, "name": "Post yozuvchi", "desc": "3 ta post yozish", "icon": "📝", "points": 15},
        {"id": 8, "name": "Turnir", "desc": "Turnirda qatnashish", "icon": "🏆", "points": 20},
        {"id": 9, "name": "Token", "desc": "100 token yig'ish", "icon": "🪙", "points": 25},
        {"id": 10, "name": "CEO", "desc": "CEO paneliga kirish", "icon": "👑", "points": 50}
    ]
    return jsonify({"achievements": achievements}), 200

@app.route('/api/v2/analytics', methods=['GET'])
def get_analytics():
    return jsonify({
        "total_users": 156,
        "total_tokens": 12450,
        "total_posts": 342,
        "total_health_records": 892,
        "total_files": 67,
        "active_users": 42,
        "growth_rate": 15.7,
        "timestamp": datetime.now().isoformat()
    }), 200

@app.route('/api/v2/upload', methods=['POST'])
def upload_file():
    try:
        if 'file' not in request.files:
            return jsonify({"error": "Fayl topilmadi"}), 400
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "Fayl nomi bo'sh"}), 400
        filename = f"{uuid.uuid4()}_{file.filename}"
        os.makedirs('uploads', exist_ok=True)
        file.save(os.path.join('uploads', filename))
        return jsonify({"status": "success", "filename": filename}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@socketio.on('connect')
def handle_connect():
    print(f"🔌 Client connected: {request.sid}")
    emit('connected', {'message': 'BioEmpiriaV13 WebSocket ulandi'})

@socketio.on('disconnect')
def handle_disconnect():
    print(f"🔌 Client disconnected: {request.sid}")

@socketio.on('join_chat')
def handle_join_chat(data):
    username = data.get('username', 'Anonim')
    join_room('chat_room')
    emit('joined', {'username': username, 'message': f'{username} chatga qo\'shildi'}, room='chat_room')

@socketio.on('send_message')
def handle_send_message(data):
    username = data.get('username', 'Anonim')
    message = data.get('message', '')
    if not message:
        return
    try:
        prompt = f"Foydalanuvchi: {username}\nXabar: {message}\nIltimos, ushbu xabarga qisqa va foydali javob bering:"
        response = model.generate_content(prompt)
        ai_response = response.text if response else "Kechirasiz, javob bera olmayapman."
    except Exception as e:
        ai_response = "Xatolik yuz berdi. Iltimos, qayta urinib ko'ring."
    emit('new_message', {
        'username': username,
        'message': message,
        'response': ai_response,
        'timestamp': datetime.now().isoformat()
    }, room='chat_room')

if __name__ == '__main__':
    os.makedirs('uploads', exist_ok=True)
    port = int(os.environ.get('PORT', 5000))
    print("="*60)
    print("🧬 BioEmpiriaV13 ULTRA Backend Server")
    print("="*60)
    print(f"📍 Server: http://0.0.0.0:{port}")
    print(f"🔗 Health: http://0.0.0.0:{port}/api/v2/health")
    print(f"💬 Chat: http://0.0.0.0:{port}/api/v2/chat")
    print("="*60)
    print("👑 CEO Panel: CEO / 11223344")
    print("👤 Admin: CEO / 12345678")
    print("="*60)
    socketio.run(app, debug=False, host='0.0.0.0', port=port, allow_unsafe_werkzeug=True)
