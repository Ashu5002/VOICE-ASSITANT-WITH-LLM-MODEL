from flask import Flask, request, jsonify, render_template, redirect, url_for
from modules.qna import QnAModule
from modules.music import MusicModule
from modules.weather import WeatherModule
from modules.reminder import ReminderModule
from modules.speech import SpeechModule
from logger import CustomLogger
from prompts.main_prompt import main_prompt, main_bot_examples
from langchain_core.messages import SystemMessage, HumanMessage

# Initialize Flask app
app = Flask(__name__)
logger = CustomLogger().get_logger()

# Global states
current_functionality = None
conversation_context = {}
groq_api_key = None

# Module placeholders
qna_module = None
music_module = None
weather_module = None
reminder_module = ReminderModule()
speech_module = SpeechModule()

@app.route("/", methods=["GET", "POST"])
def api_key_page():
    global groq_api_key, qna_module, music_module, weather_module
    if request.method == "POST":
        groq_api_key = request.form.get("api_key")
        if groq_api_key:
            # Initialize modules with the provided API key
            qna_module = QnAModule(groq_api_key)
            music_module = MusicModule(groq_api_key)
            weather_module = WeatherModule(groq_api_key)
            logger.info("Modules initialized with user API key.")
            return redirect(url_for("assistant_page"))
        return render_template("api_key.html", error="Please provide a valid API key.")
    return render_template("api_key.html")

@app.route("/assistant", methods=["GET"])
def assistant_page():
    if not groq_api_key:
        return redirect(url_for("api_key_page"))
    return render_template("assistant.html")

@app.route("/process_input", methods=["POST"])
def process_input():
    global current_functionality, conversation_context

    data = request.get_json()
    user_input = data.get("user_input", "").strip() if data else ""
    
    if not user_input:
        return jsonify({"response": "I didn't hear anything. Could you repeat that?"})

    try:
        # 1. ALWAYS detect intent first on every turn
        # This allows the bot to "break out" of a mode if you change the topic
        detected_intent = detect_intent(user_input)
        logger.info(f"Input: {user_input} | Detected intent: {detected_intent}")

        # 2. AUTO-SWITCH Logic
        # If the user is in one mode but intent clearly points to another, switch immediately
        if current_functionality and detected_intent != current_functionality:
            # If we are switching away from music, stop the player first
            if current_functionality == "music" and music_module:
                music_module.stop_music()
            
            current_functionality = detected_intent
            logger.info(f"Mode auto-switched to: {detected_intent}")
        
        # Initial set if no mode is active
        if not current_functionality:
            current_functionality = detected_intent

        # 3. Global Emergency Stop / Manual Exit
        if user_input.lower() in ["stop", "be quiet", "hush", "exit", "quit"]:
            speech_module.stop_tts()
            if music_module: music_module.stop_music()
            current_functionality = None
            conversation_context.clear()
            return jsonify({"response": "Resetting assistant. How else can I help?"})

        # 4. Route to the Active Functionality
        response = ""
        
        # 
        
        if current_functionality == "music":
            response = music_module.handle_play_music(user_input)
            
        elif current_functionality == "weather":
            response = weather_module.handle_weather(user_input)
            # Reset functionality to None so the next question is fresh
            if "°C" in response or "weather" in response.lower():
                current_functionality = None
                
        elif current_functionality == "reminder":
            response = reminder_module.handle_reminder(user_input)
            # Reset functionality once the reminder flow is finished
            if "Reminder set" in response:
                current_functionality = None
        else:
            # Default to QnA
            current_functionality = "qna"
            response = qna_module.handle_qna(user_input)

        return jsonify({"response": response, "active_mode": current_functionality})

    except Exception as e:
        logger.error(f"Error in process_input: {e}")
        return jsonify({"response": f"Error: {str(e)}"})

@app.route("/interrupt", methods=["POST"])
def interrupt_response():
    """ Triggered by frontend interrupt button """
    try:
        if music_module:
            music_module.stop_music()
        speech_module.stop_tts()
        logger.info("Manual interrupt triggered.")
        return jsonify({"response": "Interrupted successfully."})
    except Exception as e:
        logger.error(f"Interrupt error: {e}")
        return jsonify({"response": "Failed to interrupt."})

@app.route("/stop", methods=["POST"])
def stop_assistant():
    global current_functionality, conversation_context, groq_api_key
    current_functionality = None
    conversation_context.clear()
    groq_api_key = None
    speech_module.stop_tts()
    if music_module: music_module.stop_music()
    return jsonify({"response": "Assistant stopped.", "redirect": "/"})

@app.route("/start", methods=["POST"])
def start_assistant():
    return jsonify({"response": "Hello! I'm your Voice Assistant. How can I help you?"})

def detect_intent(user_input):
    """Uses LLM to classify user intent into one of the four modules."""
    try:
        few_shot_text = "\n".join([f"Input: {ex['input']} Intent: {ex['intent']}" for ex in main_bot_examples])
        # Force a strict one-word output from the LLM
        prompt = f"Classify this input into one intent: music, weather, reminder, or qna.\n\nExamples:\n{few_shot_text}\n\nInput: {user_input}\nIntent:"
        
        messages = [
            SystemMessage(content="You are an intent detection assistant. You must respond with only ONE word: music, weather, reminder, or qna."),
            HumanMessage(content=prompt)
        ]
        # Use qna_module's llm instance
        response = qna_module.llm.invoke(messages)
        return response.content.strip().lower()
    except Exception as e:
        logger.error(f"Intent Error: {e}")
        return "qna" # Fallback

if __name__ == "__main__":
    app.run(debug=True, port=5000, threaded=True)