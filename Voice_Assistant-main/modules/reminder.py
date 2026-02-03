from datetime import datetime, timedelta
import threading
import time
import re
from modules.speech import SpeechModule
from logger import CustomLogger

class ReminderModule:
    def __init__(self):
        self.reminders = []
        self.conversation_context = {}
        self.speech_module = SpeechModule()
        self.logger = CustomLogger().get_logger()

    def set_reminder(self, reminder_time_str, message):
        """
        Calculates the delay and sleeps instead of constant polling.
        """
        def reminder_thread():
            try:
                # Convert "05:30 PM" to a datetime object for today or tomorrow
                now = datetime.now()
                target_time = datetime.strptime(reminder_time_str, "%I:%M %p")
                target_datetime = now.replace(hour=target_time.hour, minute=target_time.minute, second=0, microsecond=0)

                # If the time has already passed today, set it for tomorrow
                if target_datetime < now:
                    target_datetime += timedelta(days=1)

                delay = (target_datetime - now).total_seconds()
                self.logger.info(f"Thread sleeping for {delay} seconds until {reminder_time_str}")
                
                time.sleep(delay)

                # Trigger
                self.speech_module.stop_tts()
                self.speech_module.speak(f"Reminder: {message}")
                self.logger.info(f"Reminder triggered: {message}")
            except Exception as e:
                self.logger.error(f"Error in reminder thread: {e}")

        threading.Thread(target=reminder_thread, daemon=True).start()

    def handle_reminder(self, user_input):
        self.logger.info(f"Handling reminder input: {user_input}")

        if user_input.lower() == "exit":
            self.conversation_context.clear()
            return "Exited reminders."

        # IMPROVEMENT: Try to extract time and message immediately using Regex 
        # (Or you can pass this to your Groq LLM to parse)
        time_match = re.search(r'(\d{1,2}:\d{2}\s?(?:AM|PM|am|pm))', user_input)
        
        # If the user provided everything at once: "Remind me to call Mom at 05:00 PM"
        if time_match and "remind me to" in user_input.lower():
            r_time = time_match.group(1).upper()
            # Clean "remind me to" and the time out of the message
            r_msg = user_input.lower().replace("remind me to", "").replace(time_match.group(0).lower(), "").strip()
            self.set_reminder(r_time, r_msg)
            return f"Done! I'll remind you to '{r_msg}' at {r_time}."

        # Multi-turn logic (fallback)
        if "pending_action" in self.conversation_context:
            action = self.conversation_context.pop("pending_action")
            if action == "set_reminder_time":
                # Use your existing normalize_time util here
                self.conversation_context["reminder_time"] = user_input.upper() 
                self.conversation_context["pending_action"] = "set_reminder_message"
                return "What is the reminder message?"
            
            elif action == "set_reminder_message":
                r_time = self.conversation_context.pop("reminder_time")
                self.set_reminder(r_time, user_input)
                return f"Reminder set for {r_time}."

        # Start flow if nothing was extracted
        self.conversation_context["pending_action"] = "set_reminder_time"
        return "What time should I set the reminder for? (e.g., 02:30 PM)"