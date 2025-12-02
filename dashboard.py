from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_socketio import SocketIO, emit
import database
import asyncio
from datetime import datetime
import json

app = Flask(__name__)
app.secret_key = "your_secret_key_here"
socketio = SocketIO(app)

# مسارات لوحة التحكم
@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect('/login')
    return render_template('dashboard.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user_id = request.form.get('user_id')
        
        # التحقق من المستخدم
        db_session = database.SessionLocal()
        user = db_session.query(database.User).filter_by(telegram_id=user_id).first()
        
        if user:
            session['user_id'] = user_id
            session['username'] = user.username
            return redirect('/')
        else:
            return render_template('login.html', error="المستخدم غير موجود")
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

@app.route('/api/stats')
def get_stats():
    if 'user_id' not in session:
        return jsonify({"error": "غير مصرح"})
    
    db_session = database.SessionLocal()
    user = db_session.query(database.User).filter_by(telegram_id=session['user_id']).first()
    
    accounts = db_session.query(database.Account).filter_by(user_id=user.id).all()
    transfers = db_session.query(database.Transfer).filter_by(user_id=user.id).all()
    
    stats = {
        "accounts_total": len(accounts),
        "accounts_online": len([a for a in accounts if a.status == "online"]),
        "transfers_total": len(transfers),
        "transfers_completed": len([t for t in transfers if t.status == "completed"]),
        "members_transferred": sum(t.transferred for t in transfers),
        "success_rate": (len([t for t in transfers if t.status == "completed"]) / len(transfers) * 100) if transfers else 0
    }
    
    return jsonify(stats)

@app.route('/api/accounts')
def get_accounts():
    if 'user_id' not in session:
        return jsonify({"error": "غير مصرح"})
    
    db_session = database.SessionLocal()
    user = db_session.query(database.User).filter_by(telegram_id=session['user_id']).first()
    
    accounts = db_session.query(database.Account).filter_by(user_id=user.id).all()
    
    accounts_data = []
    for acc in accounts:
        accounts_data.append({
            "id": acc.id,
            "phone": acc.phone,
            "status": acc.status,
            "last_used": acc.last_used.strftime("%Y-%m-%d %H:%M") if acc.last_used else None,
            "transferred": acc.transferred
        })
    
    return jsonify(accounts_data)

@app.route('/api/transfers')
def get_transfers():
    if 'user_id' not in session:
        return jsonify({"error": "غير مصرح"})
    
    db_session = database.SessionLocal()
    user = db_session.query(database.User).filter_by(telegram_id=session['user_id']).first()
    
    transfers = db_session.query(database.Transfer).filter_by(user_id=user.id).order_by(database.Transfer.created_at.desc()).limit(20).all()
    
    transfers_data = []
    for t in transfers:
        transfers_data.append({
            "id": t.id,
            "source": t.source_link,
            "target": t.target_link,
            "status": t.status,
            "total": t.total_members,
            "transferred": t.transferred,
            "created_at": t.created_at.strftime("%Y-%m-%d %H:%M"),
            "success_rate": t.success_rate
        })
    
    return jsonify(transfers_data)

@socketio.on('start_transfer')
def handle_start_transfer(data):
    """بدء عملية نقل من خلال WebSocket"""
    user_id = session.get('user_id')
    
    if not user_id:
        emit('error', {'message': 'غير مصرح'})
        return
    
    emit('transfer_update', {
        'status': 'starting',
        'message': 'جاري بدء عملية النقل...'
    })
    
    # هنا يمكنك استدعاء نظام النقل
    # سيتم تحديث العميل من خلال WebSocket
    
    emit('transfer_update', {
        'status': 'scraping',
        'message': 'جاري سحب الأعضاء...'
    })

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)