from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
import yt_dlp, os
import vlc
from logger import CustomLogger 
from prompts.music_prompt import music_few_shot_examples, music_prompt_template

class MusicModule:
    def __init__(self, api_key):
        self.llm_music = ChatGroq(
            api_key=api_key,
            model="llama-3.1-8b-instant",
            temperature=0.4
        )
        self.music_few_shot_examples = music_few_shot_examples
        
        # Use a single VLC Instance to manage the player
        self.vlc_instance = vlc.Instance()
        self.music_player = self.vlc_instance.media_player_new()
        
        self.logger = CustomLogger().get_logger()
        self.logger.info("MusicModule initialized.")

    def refine_music_query(self, user_input):
        self.logger.info(f"Refining music query for input: {user_input}")
        few_shot_text = "\n".join(
            [f"Input: {ex['input']} Query: {ex['query']}" for ex in self.music_few_shot_examples]
        )
        prompt = music_prompt_template(user_input, few_shot_text)
        messages = [
            SystemMessage(content="You are a music query refinement assistant, specializing in accurate song identification."),
            HumanMessage(content=prompt)
        ]
        try:
            response = self.llm_music.invoke(messages)
            return response.content.strip()
        except Exception as e:
            self.logger.error(f"Error during query refinement: {e}")
            return None

    def fetch_and_play_music(self, query):
        self.logger.info(f"Fetching and attempting to play music for query: {query}")
        try:
            ydl_opts = {
                'format': 'bestaudio/best',
                'noplaylist': True,
                'quiet': True,
                'no_warnings': True,
                'extract_flat': False,
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                results = ydl.extract_info(f"ytsearch:{query}", download=False)
                if not results.get('entries'):
                    return "No results found for your query."

                result = results['entries'][0]
                video_title = result['title']
                video_url = result['url']

                # Stop any active playback before starting new
                self.stop_music()

                # Create media and set it to the existing player
                media = self.vlc_instance.media_new(video_url)
                
                # Optimized VLC options for streaming
                media.add_options(
                    ":http-user-agent=Mozilla/5.0",
                    ":network-caching=1500",
                    ":no-video" 
                )

                self.music_player.set_media(media)
                self.music_player.play()

                self.logger.info(f"Now playing: {video_title}")
                return f"Playing: {video_title}."
        except Exception as e:
            self.logger.error(f"Error during music playback: {e}")
            return f"Error: {e}"

    def stop_music(self):
        """
        Stops the music. Crucial: Checks if the player actually exists 
        and is currently playing to avoid empty log triggers.
        """
        if self.music_player and self.music_player.is_playing():
            self.logger.info("Stopping the currently playing music.")
            self.music_player.stop()
            return True
        else:
            self.logger.info("No music is currently playing to stop.")
            return False

    def handle_play_music(self, user_input):
        cmd = user_input.lower().strip()
        
        # Immediate check for interrupt commands
        if cmd in ["interrupt", "stop", "exit", "quit"]:
            stopped = self.stop_music()
            if cmd == "interrupt":
                return "Interrupted." if stopped else "Nothing to interrupt."
            return f"Exited: {cmd}"

        refined_query = self.refine_music_query(user_input)
        if not refined_query:
            return "I couldn't understand the song name."

        return self.fetch_and_play_music(refined_query)