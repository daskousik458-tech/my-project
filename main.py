from flask import Flask, render_template, request
from flask_socketio import SocketIO, join_room, leave_room, emit

app = Flask(__name__)
app.config['SECRET_KEY'] = 'super-secret-random-chat-key'
socketio = SocketIO(app, cors_allowed_origins="*")

MAX_USERS_PER_ROOM = 5

# Dictionary to track rooms: { "Room 1": { sid1: "UserA", sid2: "UserB" } }
rooms = {}
# Map socket ID to room name for quick lookup on disconnect
user_room = {}

def get_available_room():
    """Finds the first room with fewer than 5 users, or creates a new one."""
    room_num = 1
    while True:
        room_name = f"Room {room_num}"
        if room_name not in rooms:
            rooms[room_name] = {}
            return room_name
        if len(rooms[room_name]) < MAX_USERS_PER_ROOM:
            return room_name
        room_num += 1

def remove_user_from_room(sid):
    if sid not in user_room:
        return
    room_name = user_room.pop(sid)
    username = rooms.get(room_name, {}).pop(sid, 'Someone')
    leave_room(room_name)

    if room_name in rooms:
        if len(rooms[room_name]) == 0:
            del rooms[room_name]
        else:
            emit('system_message', {
                'msg': f"{username} left the room.",
                'user_count': len(rooms[room_name])
            }, to=room_name)

@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('join_chat')
def handle_join(data):
    username = data.get('username', '').strip()
    if not username:
        return

    sid = request.sid
    remove_user_from_room(sid)

    room_name = get_available_room()
    rooms[room_name][sid] = username
    user_room[sid] = room_name
    join_room(room_name)

    emit('joined_room', {
        'room': room_name,
        'user_count': len(rooms[room_name]),
        'max_users': MAX_USERS_PER_ROOM
    })

    emit('system_message', {
        'msg': f"{username} joined the room.",
        'user_count': len(rooms[room_name])
    }, to=room_name)

@socketio.on('leave_chat')
def handle_leave():
    sid = request.sid
    remove_user_from_room(sid)
    emit('left_room')

@socketio.on('send_message')
def handle_message(data):
    sid = request.sid
    msg = data.get('message', '').strip()
    if sid not in user_room or not msg:
        return

    room_name = user_room[sid]
    username = rooms[room_name].get(sid, 'Anonymous')

    emit('receive_message', {
        'username': username,
        'message': msg,
        'sid': sid
    }, to=room_name)

@socketio.on('disconnect')
def handle_disconnect():
    remove_user_from_room(request.sid)

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)
