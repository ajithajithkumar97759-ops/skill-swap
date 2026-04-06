from flask import Flask, render_template, request, redirect, session
import sqlite3
from openai import OpenAI

app = Flask(__name__)
app.secret_key = "secret123"

# 🔥 PUT YOUR NEW API KEY HERE (WITH QUOTES)
client = OpenAI(api_key="sk-NEW-xxxxxxxx")


# ---------- DB ----------
def init_db():
    conn = sqlite3.connect("skills.db")
    cur = conn.cursor()

    cur.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        skill TEXT,
        learn TEXT)""")

    cur.execute("""CREATE TABLE IF NOT EXISTS requests(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        from_user TEXT,
        to_user TEXT,
        status TEXT)""")

    cur.execute("""CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender TEXT,
        receiver TEXT,
        message TEXT)""")

    cur.execute("""CREATE TABLE IF NOT EXISTS ai_chat(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user TEXT,
        msg TEXT,
        reply TEXT)""")
    
    cur.execute("""CREATE TABLE IF NOT EXISTS ai_chat(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user TEXT,
    msg TEXT,
    reply TEXT
               )""")

    conn.commit()
    conn.close()

init_db()


# ---------- LOGIN CHECK ----------
def check():
    return "user_id" in session


# ---------- SIGNUP ----------
@app.route("/signup", methods=["GET","POST"])
def signup():
    if request.method == "POST":
        u = request.form["username"]
        p = request.form["password"]
        s = request.form["skill"]
        l = request.form["learn"]

        conn = sqlite3.connect("skills.db")
        cur = conn.cursor()

        try:
            cur.execute("INSERT INTO users VALUES (NULL,?,?,?,?)",(u,p,s,l))
            conn.commit()
        except:
            return "Username exists ❌"

        conn.close()
        return redirect("/login")

    return render_template("signup.html")


# ---------- LOGIN ----------
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        u = request.form["username"]
        p = request.form["password"]

        conn = sqlite3.connect("skills.db")
        cur = conn.cursor()

        cur.execute("SELECT id FROM users WHERE username=? AND password=?",(u,p))
        data = cur.fetchone()

        conn.close()

        if data:
            session["user_id"] = data[0]
            return redirect("/")
        else:
            return "Login Failed ❌"

    return render_template("login.html")


# ---------- LOGOUT ----------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ---------- HOME ----------
@app.route("/")
def home():
    if not check():
        return redirect("/login")

    conn = sqlite3.connect("skills.db")
    cur = conn.cursor()

    cur.execute("SELECT * FROM users")
    users = cur.fetchall()

    cur.execute("SELECT username FROM users WHERE id=?", (session["user_id"],))
    data = cur.fetchone()

    if data is None:
        session.clear()
        return redirect("/login")

    me = data[0]

    # MATCH LOGIC
    matches = []
    for u1 in users:
        for u2 in users:
            if u1[0] != u2[0]:
                if u1[3].lower() == u2[4].lower() and u1[4].lower() == u2[3].lower():
                    pair = tuple(sorted([u1[1], u2[1]]))
                    if pair not in matches:
                        matches.append(pair)

    conn.close()

    return render_template("index.html", users=users, matches=matches, me=me)


# ---------- SEND REQUEST ----------
@app.route("/send/<user>")
def send(user):
    if not check():
        return redirect("/login")

    conn = sqlite3.connect("skills.db")
    cur = conn.cursor()

    cur.execute("SELECT username FROM users WHERE id=?", (session["user_id"],))
    me = cur.fetchone()[0]

    cur.execute("INSERT INTO requests VALUES (NULL,?,?,?)",(me,user,"Pending"))

    conn.commit()
    conn.close()

    return redirect("/requests")


# ---------- REQUEST ----------
@app.route("/requests")
def req():
    if not check():
        return redirect("/login")

    conn = sqlite3.connect("skills.db")
    cur = conn.cursor()

    cur.execute("SELECT * FROM requests")
    data = cur.fetchall()

    conn.close()

    return render_template("requests.html", data=data)


@app.route("/update/<int:id>/<status>")
def update(id,status):
    if not check():
        return redirect("/login")
    
    conn = sqlite3.connect("skills.db")
    cur = conn.cursor()

    cur.execute("UPDATE requests SET status=? WHERE id=?",(status,id))
    conn.commit()
    conn.close()

    return redirect("/requests")


# ---------- USER CHAT ----------
@app.route("/chat/<user>")
def chat(user):
    if not check():
        return redirect("/login")

    conn = sqlite3.connect("skills.db")
    cur = conn.cursor()

    cur.execute("SELECT username FROM users WHERE id=?", (session["user_id"],))
    me = cur.fetchone()[0]

    cur.execute("""
    SELECT sender,message FROM messages
    WHERE (sender=? AND receiver=?)
    OR (sender=? AND receiver=?)
    """,(me,user,user,me))

    msgs = cur.fetchall()

    conn.close()

    return render_template("chat.html", msgs=msgs, user=user)


@app.route("/send_msg/<user>", methods=["POST"])
def send_msg(user):
    if not check():
        return redirect("/login")

    msg = request.form["msg"]

    conn = sqlite3.connect("skills.db")
    cur = conn.cursor()

    cur.execute("SELECT username FROM users WHERE id=?", (session["user_id"],))
    me = cur.fetchone()[0]

    cur.execute("INSERT INTO messages VALUES (NULL,?,?,?)",(me,user,msg))

    conn.commit()
    conn.close()

    return redirect(f"/chat/{user}")


# ---------- AI CHAT ----------
@app.route("/ai", methods=["GET","POST"])
def ai():
    if not check():
        return redirect("/login")

    conn = sqlite3.connect("skills.db")
    cur = conn.cursor()

    cur.execute("SELECT username FROM users WHERE id=?", (session["user_id"],))
    me = cur.fetchone()[0]

    reply = ""

    if request.method == "POST":
        msg = request.form["msg"]

        # 🔥 LOAD OLD CHAT (LAST 3)
        cur.execute("SELECT msg, reply FROM ai_chat WHERE user=? ORDER BY id DESC LIMIT 3", (me,))
        history = cur.fetchall()

        # 🧠 BASIC MEMORY
        if "my name is" in msg.lower():
            name = msg.split("my name is")[-1].strip()
            reply = f"Nice to meet you {name} 😊"

        elif "hello" in msg.lower():
            reply = f"Hi {me} 👋 How can I help you?"

        elif "python" in msg.lower():
            reply = f"{me}, Python learn panna practice panna romba mukkiyam 🔥"

        elif history:
            # 🔥 USE HISTORY
            last_msg, last_reply = history[0]
            reply = f"You asked before: '{last_msg}' 😎 Now you asked: '{msg}' 👍"

        else:
            reply = "I'm learning bro 🤖 ask more..."

        # SAVE CHAT
        cur.execute("INSERT INTO ai_chat VALUES (NULL,?,?,?)",(me,msg,reply))
        conn.commit()

    # LOAD FULL CHAT
    cur.execute("SELECT msg,reply FROM ai_chat WHERE user=?", (me,))
    chats = cur.fetchall()

    conn.close()

    return render_template("ai.html", chats=chats)

@app.route("/profile")
def profile():
    if not check():
        return redirect("/login")

    conn = sqlite3.connect("skills.db")
    cur = conn.cursor()

    cur.execute("SELECT * FROM users WHERE id=?", (session["user_id"],))
    user = cur.fetchone()

    conn.close()

    return render_template("profile.html", user=user)


# ---------- RUN ----------
if __name__ == "__main__":
    app.run(debug=True)