import os
import json
import uuid
import logging
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room
from groq import Groq  # <-- GROQ KUTUBXONASI

# ============================================
# KONFIGURATSIYA
# ============================================
app = Flask(__name__, static_folder='.', static_url_path='')
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'bioempiria_secret_key_2024')
CORS(app, origins='*')
socketio = SocketIO(app, cors_allowed_origins='*', async_mode='threading')

# Loglarni sozlash
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ============================================
# GROQ AI API - TO'LIQ ULASH (SIZNING KALITINGIZ)
# ============================================
# Muhit o'zgaruvchisida bo'lmasa, quyidagi kalit ishlatiladi (siz berdingiz)
API_KEY = os.environ.get("GROQ_API_KEY", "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")
client = Groq(api_key=API_KEY)

# Qaysi modelni ishlatamiz (Llama 3 O'zbek tilida juda yaxshi ishlaydi)
MODEL_NAME = "llama3-70b-8192"  # yoki "mixtral-8x7b-32768" yoki "gemma2-9b-it"

# ============================================
# XOTIRA (IN-MEMORY) MA'LUMOTLAR
# ============================================
chat_histories = {}  # session_id -> [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]

# ============================================
# YORDAMCHI FUNKSIYALAR
# ============================================
def is_medical_query(text: str) -> bool:
    """Matn tibbiy so'rov ekanligini tekshiradi"""
    medical_keywords = [
        'og\'riq', 'tish', 'bosh', 'qorin', 'yurak', 'allergiya', 'qon bosimi',
        'dori', 'dorixon', 'shifokor', 'konsultatsiya', 'sog\'lik', 'salomatlik',
        'temperatura', 'harorat', 'qusish', 'ko\'ngil aynishi', 'bosh aylanishi',
        'gripp', 'shamollash', 'yo\'tal', 'burun', 'tomoq', 'og\'riq qoldiruvchi',
        'antibiotik', 'vitamin', 'immunitet', 'kasallik', 'simptom', 'tashxis',
        'bemor', 'davolash', 'operatsiya', 'shifoxona', 'klinika',
        'laboratoriya', 'tahlil', 'qon', 'siydik', 'rentgen', 'ultratovush',
        'ekg', 'kardiogramma', 'nevrolog', 'terapevt', 'pediatr', 'oftalmolog'
    ]
    return any(kw in text.lower() for kw in medical_keywords)

def get_ai_response(session_id: str, username: str, user_message: str) -> str:
    """Groq orqali AI javob olish (suhbat tarixini saqlab)"""
    
    # Agar sessiya yangi bo'lsa, tarixni yaratamiz
    if session_id not in chat_histories:
        chat_histories[session_id] = []
    
    # Tibbiy yoki oddiy ekanligini aniqlaymiz
    medical = is_medical_query(user_message)
    
    if medical:
        system_prompt = (
            "Siz BioEmpiriaV13 platformasining tibbiy yordamchi AIsiz, Dr. Limerence. "
            "Iltimos, ilmiy asoslangan va tushunarli javob bering. O'zbek tilida. "
            "Agar jiddiy bo'lsa, shifokorga murojaat qilishni tavsiya eting. "
            "Javobingizni 5-6 jumla bilan cheklang. "
            "Faqat tibbiy maslahat emas, balki umumiy ma'lumot bering."
        )
    else:
        system_prompt = (
            "Siz BioEmpiriaV13 platformasining aqlli yordamchisisiz. "
            "Xushmuomalalik bilan, qisqa va qiziqarli javob bering. O'zbek tilida. "
            "Agar so'ralsa, platforma xizmatlari haqida ma'lumot bering."
        )
    
    # Xabarlar ro'yxatini tayyorlaymiz (tizim + tarix + yangi xabar)
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(chat_histories[session_id])  # Oldingi suhbat tarixi
    messages.append({"role": "user", "content": user_message})
    
    try:
        # Groq API ga so'rov yuborish
        completion = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            temperature=0.9,
            max_tokens=8192,
            top_p=0.95
        )
        
        ai_response = completion.choices[0].message.content
        
        # Tarixni yangilaymiz (keyingi so'rovlar uchun)
        chat_histories[session_id].append({"role": "user", "content": user_message})
        chat_histories[session_id].append({"role": "assistant", "content": ai_response})
        
        # Tarix juda uzun bo'lib ketmasligi uchun (oxirgi 10 ta juftlikni saqlaymiz)
        if len(chat_histories[session_id]) > 20:
            chat_histories[session_id] = chat_histories[session_id][-20:]
        
        return ai_response
        
    except Exception as e:
        logger.error(f"Groq API xatosi: {e}")
        return "Kechirasiz, hozircha javob bera olmayapman. Iltimos, qayta urinib ko'ring."

# ============================================
# FLASK RUTLARI
# ============================================
@app.route('/')
def serve_index():
    return send_from_directory('.', 'index.html')

@app.route('/api/v2/health', methods=['GET'])
def health_check():
    """Tizim holatini tekshirish (Groq orqali)"""
    try:
        test_completion = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[{"role": "user", "content": "Salom, ishlayapsizmi?"}],
            max_tokens=10
        )
        if test_completion.choices[0].message.content:
            return jsonify({
                "status": "ok",
                "groq": "online",
                "model": MODEL_NAME,
                "timestamp": datetime.now().isoformat()
            }), 200
        else:
            return jsonify({
                "status": "degraded",
                "groq": "offline",
                "timestamp": datetime.now().isoformat()
            }), 200
    except Exception as e:
        logger.error(f"Health check xatosi: {e}")
        return jsonify({
            "status": "error",
            "groq": "offline",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }), 500

@app.route('/api/v2/chat', methods=['POST'])
def chat():
    """AI bilan suhbatlashish (Groq)"""
    try:
        data = request.get_json()
        if not data or 'message' not in data:
            return jsonify({"error": "Xabar topilmadi"}), 400

        user_message = data['message'].strip()
        if not user_message:
            return jsonify({"error": "Xabar bo'sh bo'lishi mumkin emas"}), 400

        username = data.get('username', 'Anonim')
        session_id = data.get('session_id', str(uuid.uuid4()))

        # AI javobini olish
        ai_response = get_ai_response(session_id, username, user_message)

        # WebSocket orqali xabarni jonli uzatish
        socketio.emit('new_message', {
            'username': username,
            'message': user_message,
            'response': ai_response,
            'timestamp': datetime.now().isoformat(),
            'session_id': session_id
        }, room='chat_room')

        logger.info(f"💬 Chat: {username} -> {user_message[:30]}... | Javob: {ai_response[:30]}...")

        return jsonify({
            "response": ai_response,
            "username": username,
            "session_id": session_id,
            "timestamp": datetime.now().isoformat()
        }), 200

    except Exception as e:
        logger.error(f"Chat xatosi: {e}")
        return jsonify({
            "error": "Serverda xatolik yuz berdi",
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
        ext = os.path.splitext(file.filename)[1]
        filename = f"{uuid.uuid4()}{ext}"
        os.makedirs('uploads', exist_ok=True)
        file.save(os.path.join('uploads', filename))
        logger.info(f"📁 Fayl yuklandi: {filename}")
        return jsonify({"status": "success", "filename": filename}), 200
    except Exception as e:
        logger.error(f"Fayl yuklash xatosi: {e}")
        return jsonify({"error": str(e)}), 500

# ============================================
# WEBSOCKET EVENTLARI
# ============================================
@socketio.on('connect')
def handle_connect():
    logger.info(f"🔌 Client connected: {request.sid}")
    emit('connected', {
        'message': '🧬 BioEmpiriaV13 WebSocket ulandi',
        'timestamp': datetime.now().isoformat()
    })

@socketio.on('disconnect')
def handle_disconnect():
    logger.info(f"🔌 Client disconnected: {request.sid}")

@socketio.on('join_chat')
def handle_join_chat(data):
    username = data.get('username', 'Anonim')
    join_room('chat_room')
    emit('joined', {
        'username': username,
        'message': f'{username} chatga qo\'shildi',
        'timestamp': datetime.now().isoformat()
    }, room='chat_room')
    logger.info(f"👤 {username} chatga qo'shildi")

@socketio.on('send_message')
def handle_send_message(data):
    """WebSocket orqali xabar yuborish va Groq AI javob olish"""
    username = data.get('username', 'Anonim')
    message = data.get('message', '').strip()
    session_id = data.get('session_id', str(uuid.uuid4()))

    if not message:
        emit('error', {'message': 'Xabar bo\'sh bo\'lishi mumkin emas'})
        return

    try:
        # AI javobini olish (yuqoridagi funksiya)
        ai_response = get_ai_response(session_id, username, message)

        # Xabarni jonli uzatish
        emit('new_message', {
            'username': username,
            'message': message,
            'response': ai_response,
            'timestamp': datetime.now().isoformat(),
            'session_id': session_id
        }, room='chat_room')

        logger.info(f"💬 WS: {username} -> {message[:30]}...")

    except Exception as e:
        logger.error(f"WebSocket xatosi: {e}")
        emit('error', {'message': 'Xatolik yuz berdi. Qayta urinib ko\'ring.'})

# ============================================
# SERVERNI ISHGA TUSHIRISH
# ============================================
if __name__ == '__main__':
    os.makedirs('uploads', exist_ok=True)
    port = int(os.environ.get('PORT', 5000))
    debug_mode = os.environ.get('DEBUG', 'False').lower() == 'true'

    print("=" * 70)
    print("🧬 BioEmpiriaV13 ULTRA Backend Server (GROQ AI)")
    print("=" * 70)
    print(f"📍 Server: http://0.0.0.0:{port}")
    print(f"🔗 Health: http://0.0.0.0:{port}/api/v2/health")
    print(f"💬 Chat:   http://0.0.0.0:{port}/api/v2/chat")
    print(f"🤖 AI Model: {MODEL_NAME}")
    print("=" * 70)
    print("👑 CEO Panel: CEO / 11223344")
    print("👤 Admin:     CEO / 12345678")
    print("=" * 70)
    print(f"🔑 Groq API: {'✅ Sozlangan' if API_KEY else '❌ Kalit topilmadi!'}")
    print("=" * 70)

    socketio.run(
        app,
        debug=debug_mode,
        host='0.0.0.0',
        port=port,
        allow_unsafe_werkzeug=True
    )
