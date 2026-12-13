import os
import json
import subprocess
import requests
import webbrowser
from datetime import datetime
from flask import Flask, request, jsonify, render_template_string
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = "gpt-4o-mini"

NOTES_FILE = "notes.json"
HISTORY_FILE = "history.json"

def load_data(file):
    if os.path.exists(file):
        try:
            with open(file, "r") as f:
                return json.load(f)
        except:
            pass
    return []

def save_data(file, data):
    with open(file, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def speak(text):
    subprocess.Popen(
        ["termux-tts-speak", "-l", "hi-IN", str(text)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

def command(args):
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=20
        )
        return result.stdout or result.stderr
    except Exception as e:
        return str(e)

def ask_ai(question):
    if not API_KEY:
        return "OpenAI API key configure nahi hai."

    history = load_data(HISTORY_FILE)

    messages = [{
        "role": "system",
        "content": """
        Tum RITU AI ho, ek intelligent Hindi personal assistant.
        Tumhara jawab friendly, useful aur simple Hindi mein hona chahiye.
        Tumhara naam RITU hai.
        """
    }]

    messages += history[-10:]
    messages.append({
        "role": "user",
        "content": question
    })

    try:
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": "Bearer " + API_KEY,
                "Content-Type": "application/json"
            },
            json={
                "model": MODEL,
                "messages": messages,
                "temperature": 0.7
            },
            timeout=60
        )

        data = response.json()

        if response.status_code != 200:
            return "API Error: " + str(data.get("error", {}).get("message", "Unknown error"))

        answer = data["choices"][0]["message"]["content"]

        history.extend([
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer}
        ])

        save_data(HISTORY_FILE, history[-20:])

        return answer

    except Exception as e:
        return "Internet connection error: " + str(e)


def process(text):
    text = text.strip()
    low = text.lower()

    if not text:
        return "Mujhe kuch sunai nahi diya."

    if low.startswith("note "):
        notes = load_data(NOTES_FILE)
        notes.append({
            "text": text[5:],
            "date": datetime.now().isoformat()
        })
        save_data(NOTES_FILE, notes)
        return "Tumhara note save kar diya hai."

    if low in ["notes", "show notes"]:
        notes = load_data(NOTES_FILE)
        if not notes:
            return "Abhi koi note nahi hai."
        return "\n".join(n["text"] for n in notes)

    if low == "battery":
        return command(["termux-battery-status"])

    if low == "torch on":
        return command(["termux-torch", "on"])

    if low == "torch off":
        return command(["termux-torch", "off"])

    if low == "open youtube":
        command(["termux-open-url", "https://www.youtube.com"])
        return "YouTube khol rahi hoon."

    if low.startswith("google "):
        query = text[7:]
        command([
            "termux-open-url",
            "https://www.google.com/search?q=" + requests.utils.quote(query)
        ])
        return "Google par search khol rahi hoon."

    if low.startswith("youtube "):
        query = text[8:]
        command([
            "termux-open-url",
            "https://www.youtube.com/results?search_query=" +
            requests.utils.quote(query)
        ])
        return "YouTube search khol rahi hoon."

    if low in ["hello", "hi", "hello ritu", "hey ritu"]:
        return "Namaste! Main RITU AI hoon. Batao, main tumhari kya madad karun?"

    if low in ["stop", "exit", "band ho jao"]:
        return "Theek hai. Main ruk rahi hoon."

    return ask_ai(text)


HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RITU AI</title>

<style>
*{box-sizing:border-box}
body{
margin:0;
background:#07101f;
color:white;
font-family:Arial;
text-align:center;
}
header{
padding:25px;
background:#101d35;
}
h1{color:#00e5ff;font-size:34px}
#status{color:#00ffae}
.container{
padding:18px;
max-width:650px;
margin:auto;
}
textarea{
width:100%;
height:100px;
background:#14243d;
color:white;
border:1px solid #00e5ff;
border-radius:14px;
padding:14px;
font-size:16px;
}
button{
background:#00cfe8;
border:0;
border-radius:12px;
padding:13px 20px;
margin:6px;
font-weight:bold;
}
.card{
background:#12213a;
border-radius:15px;
padding:16px;
margin-top:15px;
}
#answer{
white-space:pre-wrap;
text-align:left;
line-height:1.6;
}
</style>
</head>

<body>

<header>
<h1>🤖 RITU AI</h1>
<p>Your Personal AI Assistant</p>
<div id="status">● RITU ONLINE</div>
</header>

<div class="container">

<div class="card">
<h3>💬 Talk With RITU</h3>

<textarea id="question"
placeholder="RITU se kuch bhi pucho..."></textarea>

<br>

<button onclick="ask()">SEND</button>
<button onclick="listen()">🎤 SPEAK</button>
<button onclick="stopVoice()">STOP VOICE</button>
</div>

<div class="card">
<h3>🧠 RITU RESPONSE</h3>
<div id="answer">Namaste! Main RITU hoon.</div>
</div>

<div class="card">
<h3>📱 Quick Controls</h3>
<button onclick="quick('battery')">Battery</button>
<button onclick="quick('torch on')">Torch ON</button>
<button onclick="quick('torch off')">Torch OFF</button>
<button onclick="quick('open youtube')">YouTube</button>
</div>

<div class="card">
<h3>📝 Notes</h3>
<button onclick="quick('notes')">Show Notes</button>
</div>

</div>

<script>

let recognition;
let speechEnabled = true;

function speak(text){
    if(!speechEnabled) return;

    if (window.RITU && typeof RITU.speak === "function") {
        RITU.speak(String(text));
        return;
    }

    if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
        let msg = new SpeechSynthesisUtterance(String(text));
        msg.lang = "hi-IN";
        msg.rate = 1;
        window.speechSynthesis.speak(msg);
    }
}

async function ask(){

    let q = document.getElementById("question").value.trim();

    if(!q) return;

    let box = document.getElementById("answer");
    box.innerText = "RITU soch rahi hai...";

    try{

        let response = await fetch("/ask",{
            method:"POST",
            headers:{"Content-Type":"application/json"},
            body:JSON.stringify({question:q})
        });

        let data = await response.json();

        box.innerText = data.answer;
        speak(data.answer);

    }catch(e){
        box.innerText = "Connection error";
    }
}

function listen(){

    let SR = window.SpeechRecognition ||
             window.webkitSpeechRecognition;

    if(!SR){
        alert("Chrome mein Speech Recognition available nahi hai.");
        return;
    }

    recognition = new SR();
    recognition.lang = "hi-IN";
    recognition.continuous = false;
    recognition.interimResults = false;

    recognition.onresult = function(event){

        let text = event.results[0][0].transcript;

        document.getElementById("question").value = text;

        ask();
    };

    recognition.onerror = function(){
        document.getElementById("status").innerText =
        "Microphone error";
    };

    recognition.start();

    document.getElementById("status").innerText =
    "🎤 RITU SUN RAHI HAI";
}

function stopVoice(){
    speechEnabled = false;
    window.speechSynthesis.cancel();
    if (window.RITU) RITU.stop();

    if(recognition) recognition.stop();

    document.getElementById("status").innerText =
    "VOICE STOPPED";
}

async function quick(text){
    document.getElementById("question").value = text;
    await ask();
}

</script>

</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML)

@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()

    if len(question) > 2000:
        return jsonify({"answer": "Question bahut lamba hai."}), 400

    answer = process(question)

    return jsonify({"answer": answer})

if __name__ == "__main__":
    print("RITU AI STARTING...")
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
